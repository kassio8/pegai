#!/usr/bin/env python3
"""Native Messaging host do Pegaí."""

import json
import logging
import os
import re
import struct
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
import pegai_core as core

MAX_MESSAGE_SIZE = 64 * 1024
FORMAT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
ALLOWED_HOSTS = {"youtube.com", "youtu.be", "music.youtube.com"}
PROTECTED_PATH_KEYS = {"path", "pasta", "destination", "output", "output_dir", "download_dir"}
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class ProtocolError(ValueError):
    """Erro estrutural: continuar lendo poderia dessincronizar o protocolo."""


def read_message(stream, max_size=MAX_MESSAGE_SIZE):
    header = stream.read(4)
    if not header:
        return None
    if len(header) != 4:
        raise ProtocolError("Cabeçalho Native Messaging incompleto.")
    size = struct.unpack("=I", header)[0]
    if size > max_size:
        raise ProtocolError("Mensagem excede o tamanho máximo permitido.")
    payload = stream.read(size)
    if len(payload) != size:
        raise ProtocolError("Mensagem Native Messaging incompleta.")
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("JSON inválido.") from error


def write_message(stream, message, lock=None):
    payload = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Resposta excede o tamanho máximo permitido.")
    data = struct.pack("=I", len(payload)) + payload
    if lock is None:
        stream.write(data)
        stream.flush()
        return
    with lock:
        stream.write(data)
        stream.flush()


class HostLogger:
    def __init__(self):
        self._logger = logging.getLogger("pegai.host")
        if not self._logger.handlers:
            handler = logging.StreamHandler(sys.stderr)
            handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
            self._logger.addHandler(handler)
        self._logger.setLevel(logging.INFO)

    def debug(self, message, *args):
        self._logger.debug(message, *args)

    def info(self, message, *args):
        self._logger.info(message, *args)

    def warning(self, message, *args):
        self._logger.warning(message, *args)

    def error(self, message, *args):
        self._logger.error(message, *args)

    def __getattr__(self, name):
        return getattr(self._logger, name)


def _validar_url(url):
    if not isinstance(url, str) or len(url) > 4096:
        raise ValueError("URL inválida.")
    try:
        partes = urlsplit(url)
        host = (partes.hostname or "").lower().rstrip(".")
        username = partes.username
        password = partes.password
    except ValueError as error:
        raise ValueError("URL inválida.") from error
    if partes.scheme not in ("http", "https") or not host:
        raise ValueError("URL deve usar HTTP(S) e um host permitido.")
    if host not in ALLOWED_HOSTS and not host.endswith(".youtube.com"):
        raise ValueError("Host da URL não é permitido.")
    if username or password:
        raise ValueError("URL com credenciais não é permitida.")
    return url


def _validar_format_id(value, allowed=None):
    if value is None:
        return
    if not isinstance(value, str) or not FORMAT_ID_RE.fullmatch(value):
        raise ValueError("format_id inválido.")
    if not isinstance(allowed, dict) or value not in allowed:
        raise ValueError("format_id não foi devolvido pelo último info.")


def _validar_ids(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 100:
        raise ValueError("ids deve ser uma lista de 1 a 100 vídeos.")
    if any(not isinstance(video_id, str) or not VIDEO_ID_RE.fullmatch(video_id) for video_id in value):
        raise ValueError("ids contém ID de vídeo inválido.")
    if len(set(value)) != len(value):
        raise ValueError("ids não pode conter duplicatas.")
    return value


def _entradas_dos_ids(ids):
    return [{"_type": "url", "ie_key": "Youtube", "id": video_id,
             "url": f"https://www.youtube.com/watch?v={video_id}"} for video_id in ids]


def _faixas_compactas(indices):
    indices = sorted(indices)
    grupos = []
    inicio = anterior = indices[0]
    for numero in indices[1:]:
        if numero != anterior + 1:
            grupos.append((inicio, anterior))
            inicio = numero
        anterior = numero
    grupos.append((inicio, anterior))
    return ", ".join(f"{inicio:02d}" if inicio == fim else f"{inicio:02d} a {fim:02d}" for inicio, fim in grupos)


def _erro_curto(texto):
    linhas = [" ".join(linha.split()) for linha in str(texto).splitlines()]
    linhas = [linha for linha in linhas if "cookie" not in linha.lower() and "sign in to confirm" not in linha.lower()]
    curto = next((linha for linha in linhas if linha), "Falha no download.")
    return curto[:117] + "..." if len(curto) > 120 else curto


def _resumo_falhas(detalhes, falhas=None):
    privados = [item for item in detalhes if item.get("category") == "private_or_unavailable"]
    outros = [item for item in detalhes if item.get("category") != "private_or_unavailable"]
    linhas = []
    if privados:
        linhas.append(f"{len(privados)} vídeos privados ou indisponíveis (faixas {_faixas_compactas([item['index'] for item in privados])})")
    for item in outros:
        linhas.append(f"{item['index']:02d} - {item.get('title') or 'Faixa'}: {_erro_curto(item.get('error', 'Falha no download.'))}"[:120])
    return linhas or list(falhas or [])


def _config_path():
    return Path(__file__).resolve().with_name("config.json")


def _ler_config(path=None):
    config_path = Path(path or _config_path())
    if not config_path.is_file():
        return {"download_dir": core.pasta_downloads_padrao()}
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("config.json inválido.") from error
    if not isinstance(config, dict):
        raise ValueError("config.json deve conter um objeto JSON.")
    destino = config.get("download_dir")
    if not isinstance(destino, str) or not destino.strip():
        destino = core.pasta_downloads_padrao()
    return {"download_dir": os.path.abspath(os.path.expanduser(destino))}


class NativeHost:
    def __init__(self, output=None, config_path=None, logger=None):
        self.output = output
        self.write_lock = threading.Lock()
        self.logger = logger or HostLogger()
        self.config = _ler_config(config_path)
        self.active_lock = threading.Lock()
        self.active_download = None
        self.last_formats = {}

    def _send(self, message):
        if self.output is not None:
            write_message(self.output, message, self.write_lock)

    def _response(self, request_id, **data):
        return {"id": request_id, **data}

    def _reject_extension_path(self, request):
        if PROTECTED_PATH_KEYS.intersection(request):
            raise ValueError("A extensão não pode definir a pasta de saída.")

    def _playlist_destination(self, playlist):
        base = Path(self.config["download_dir"]).resolve()
        candidate = (base / core._nome_pasta_playlist(playlist)).resolve()
        try:
            inside = os.path.commonpath((str(base), str(candidate))) == str(base)
        except ValueError:
            inside = False
        if not inside:
            raise ValueError("Nome de playlist inválido para a pasta de saída.")
        return str(candidate)

    def _info(self, request_id, url):
        kind = core.detectar_tipo_url(url)
        options = {"quiet": True, "no_warnings": True, "logger": self.logger}
        if kind == "playlist":
            playlist = core._ler_playlist(url, ydl_options=options)
            response = self._response(request_id, ok=True, action="info", type=kind,
                                  title=playlist.get("title", "Playlist"), duration=None,
                                  uploader=None, count=len(playlist.get("entries", [])), qualities=[])
            if playlist.get("_pegai_mix"):
                response.update(mix=True, playlist_limit=playlist["_pegai_playlist_limit"], warning=playlist["_pegai_notice"])
            return response
        data = core.listar_qualidades(url, ydl_options=options)
        self.last_formats[url] = {item["format_id"]: item["selector"] for item in data["qualities"]}
        qualities = [
            {key: item[key] for key in ("format_id", "description", "compativel")}
            for item in data["qualities"]
        ]
        return self._response(request_id, ok=True, action="info", type=kind,
                              title=data["title"], duration=data["duration"],
                              uploader=data["uploader"], qualities=qualities)

    def _download(self, request_id, request):
        if "ids" in request:
            return self._download_ids(request_id, request)
        url = _validar_url(request.get("url"))
        self._reject_extension_path(request)
        modo = request.get("mode")
        if modo not in ("video", "audio"):
            raise ValueError("mode deve ser 'video' ou 'audio'.")
        perfil = request.get("perfil", "compativel")
        if perfil not in ("compativel", "maxima"):
            raise ValueError("perfil deve ser 'compativel' ou 'maxima'.")
        playlist_requested = request.get("playlist", False)
        if not isinstance(playlist_requested, bool):
            raise ValueError("playlist deve ser booleano.")
        max_height = request.get("max_height")
        if max_height is not None and (isinstance(max_height, bool) or not isinstance(max_height, int) or not 144 <= max_height <= 4320):
            raise ValueError("max_height deve ser inteiro entre 144 e 4320.")
        allowed = self.last_formats.get(url)
        _validar_format_id(request.get("format_id"), allowed)
        if playlist_requested:
            playlist_url = core.url_playlist_canonica(url)
            if not playlist_url:
                raise ValueError("URL não contém uma playlist válida.")
            playlist = core._ler_playlist(playlist_url, ydl_options={"quiet": True, "logger": self.logger})
            destino = self._playlist_destination(playlist)
        else:
            playlist = None
            destino = self.config["download_dir"]

        if request.get("format_id"):
            qualidade = allowed[request["format_id"]]
        elif max_height is not None:
            qualidade = f"bestvideo*[height<={max_height}]+bestaudio/best[height<={max_height}]"
        else:
            qualidade = "bestvideo*+bestaudio/best"
        return self._start_download(request_id, url, modo, qualidade, perfil, destino, playlist)

    def _download_ids(self, request_id, request):
        if any(key in request for key in ("url", *PROTECTED_PATH_KEYS)):
            raise ValueError("Modo ids não aceita URL nem caminho de saída.")
        ids = _validar_ids(request["ids"])
        modo = request.get("mode")
        if modo not in ("video", "audio"):
            raise ValueError("mode deve ser 'video' ou 'audio'.")
        perfil = request.get("perfil", "compativel")
        if perfil not in ("compativel", "maxima"):
            raise ValueError("perfil deve ser 'compativel' ou 'maxima'.")
        max_height = request.get("max_height")
        if max_height is not None and (isinstance(max_height, bool) or not isinstance(max_height, int) or not 144 <= max_height <= 4320):
            raise ValueError("max_height deve ser inteiro entre 144 e 4320.")
        entries = _entradas_dos_ids(ids)
        options = {"quiet": True, "no_warnings": True, "logger": self.logger}
        first_info = core._titulo_video(entries[0]["url"], ydl_options=options)
        first_title = first_info.get("title") or ids[0]
        playlist = {"title": f"Mix - {first_title}", "entries": entries,
                    "_pegai_queue": True, "_pegai_queue_count": len(entries)}
        destino = os.path.join(self.config["download_dir"], core._nome_pasta_playlist(playlist))
        if max_height is not None:
            qualidade = f"bestvideo*[height<={max_height}]+bestaudio/best[height<={max_height}]"
        else:
            qualidade = "bestvideo*+bestaudio/best"
        return self._start_download(request_id, entries[0]["url"], modo, qualidade, perfil, destino, playlist)

    def _start_download(self, request_id, url, modo, qualidade, perfil, destino, playlist):
        cancel_event = threading.Event()
        with self.active_lock:
            if self.active_download is not None:
                raise RuntimeError("Já existe um download em andamento.")
            self.active_download = {"id": request_id, "event": cancel_event}

        self._send(self._response(request_id, ok=True, action="download", event="started"))
        thread = threading.Thread(target=self._run_download, args=(request_id, url, modo, qualidade, perfil, destino, playlist, cancel_event), daemon=True)
        thread.start()
        return None

    def _run_download(self, request_id, url, modo, qualidade, perfil, destino, playlist, cancel_event):
        atual = {"index": 1 if playlist else None, "total": len(playlist["entries"]) if playlist else 1, "title": None}

        def on_item(item):
            atual.update(item)

        def on_progress(data):
            if data.get("status") != "downloading":
                return
            self._send(self._response(request_id, event="progress", percent=data.get("_percent_str", "").strip(), speed=data.get("_speed_str", "").strip(), eta=data.get("_eta_str", "").strip(), item=atual["index"], total=atual["total"], title=atual["title"]))

        def on_done(summary):
            resultado = {**summary, "folders": [Path(destino).name]}
            resultado["failures"] = _resumo_falhas(summary.get("failure_details", []), summary.get("failures"))
            if playlist and playlist.get("_pegai_mix"):
                resultado.update(mix=True, playlist_limit=playlist["_pegai_playlist_limit"], notice=playlist["_pegai_notice"])
            self._send(self._response(request_id, event="done", summary=resultado))

        def on_item_error(item):
            self._send(self._response(request_id, event="item_error", **item))

        try:
            options = {"quiet": True, "no_warnings": True, "logger": self.logger}
            if modo == "audio":
                core.baixar_audio(url, pasta=destino, playlist=playlist, on_progress=on_progress, on_item=on_item, on_item_error=on_item_error, on_done=on_done, cancel_event=cancel_event, ydl_options=options)
            else:
                core.baixar_video(url, qualidade=qualidade, pasta=destino, playlist=playlist, perfil=perfil, on_progress=on_progress, on_item=on_item, on_item_error=on_item_error, on_done=on_done, cancel_event=cancel_event, ydl_options=options)
        except Exception as error:
            self.logger.error("Download %s falhou: %s", request_id, error)
            self._send(self._response(request_id, event="error", error=str(error)))
        finally:
            with self.active_lock:
                self.active_download = None

    def handle(self, request):
        if not isinstance(request, dict):
            raise ValueError("Mensagem deve ser um objeto JSON.")
        request_id = request.get("id")
        if (not isinstance(request_id, (str, int)) or isinstance(request_id, bool)
                or len(str(request_id)) > 128):
            raise ValueError("Toda requisição precisa de id válido.")
        action = request.get("action")
        if action == "ping":
            try:
                import yt_dlp
            except ImportError as error:
                return self._response(
                    request_id,
                    ok=True,
                    action="ping",
                    host_version="1.0",
                    yt_dlp_version=None,
                    ffmpeg=bool(core.obter_caminho_ffmpeg()),
                    warning=f"yt-dlp indisponível: {error}",
                )
            version = getattr(getattr(yt_dlp, "version", None), "__version__", getattr(yt_dlp, "__version__", None))
            return self._response(request_id, ok=True, action="ping", host_version="1.0", yt_dlp_version=version, ffmpeg=bool(core.obter_caminho_ffmpeg()))
        if action == "info":
            return self._info(request_id, _validar_url(request.get("url")))
        if action == "download":
            return self._download(request_id, request)
        if action == "cancel":
            with self.active_lock:
                ativo = self.active_download
                if ativo is None:
                    return self._response(request_id, ok=False, error="Nenhum download em andamento.")
                ativo["event"].set()
            return self._response(request_id, ok=True, action="cancel", event="cancelling", download_id=ativo["id"])
        raise ValueError("Ação desconhecida.")


def configure_stdio():
    if os.name == "nt":
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    return sys.stdin.buffer, sys.stdout.buffer


def main():
    protocol_stdin, protocol_stdout = configure_stdio()
    sys.stdout = sys.stderr
    host = NativeHost(output=protocol_stdout)
    while True:
        try:
            request = read_message(protocol_stdin)
            if request is None:
                return
            try:
                response = host.handle(request)
            except Exception as error:
                response = {"id": request.get("id") if isinstance(request, dict) else None, "ok": False, "error": str(error)}
            if response is not None:
                host._send(response)
        except ProtocolError as error:
            host._send({"id": None, "ok": False, "error": str(error)})
            return
        except ValueError as error:
            host._send({"id": None, "ok": False, "error": str(error)})


if __name__ == "__main__":
    main()
