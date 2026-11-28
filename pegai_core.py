"""Núcleo reutilizável do Pegaí, sem interação com terminal."""

import errno
import ntpath
import os
import shutil
import re
from pathlib import Path, PureWindowsPath
from urllib.parse import parse_qs, urlencode, urlsplit

NOME_ARQUIVO = "%(title)s [%(id)s].%(ext)s"
MIX_PLAYLIST_LIMIT = 50
YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def pasta_downloads_padrao():
    home = Path.home()
    for nome in ("Downloads", "Download"):
        caminho = home / nome
        if caminho.exists() and caminho.is_dir():
            return str(caminho)
    return str(home)


def obter_caminho_ffmpeg():
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    caminho = shutil.which(exe_name)
    if caminho:
        return caminho

    local_root = os.path.join(os.path.dirname(__file__), "ffmpeg")
    if os.path.isdir(local_root):
        for root, _, files in os.walk(local_root):
            if exe_name in files:
                return os.path.join(root, exe_name)

    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, OSError, RuntimeError):
        return None


def ffmpeg_instalado():
    return obter_caminho_ffmpeg() is not None


def listar_qualidades(url, *, ydl_options=None):
    import yt_dlp

    opcoes = {"quiet": True, "no_warnings": True, "noplaylist": True, **(ydl_options or {})}
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(url, download=False)

    qualidades = {}
    prioridades = {}
    grupos_compativeis = set()
    for formato in info.get("formats", []):
        if formato.get("vcodec") == "none":
            continue
        altura = formato.get("height")
        largura = formato.get("width")
        resolucao = formato.get("resolution")
        if not resolucao and altura:
            resolucao = f"{largura}x{altura}" if largura else f"{altura}p"
        if not resolucao:
            resolucao = formato.get("format_note", "")

        extensao = formato.get("ext", "")
        format_id = formato.get("format_id", "")
        if not resolucao or not format_id or extensao not in ("mp4", "webm"):
            continue

        fps = round(formato.get("fps") or 0)
        descricao = resolucao
        if fps:
            descricao += f" {fps}fps"
        somente_video = formato.get("acodec") == "none"
        grupo = (resolucao, fps, somente_video)
        vcodec = str(formato.get("vcodec", "")).lower()
        compativel = vcodec.startswith("avc1")
        if vcodec.startswith("avc1"):
            codec = "H.264"
        elif vcodec.startswith("av01"):
            codec = "AV1"
        elif vcodec.startswith("vp09"):
            codec = "VP9"
        elif vcodec.startswith("vp08"):
            codec = "VP8"
        else:
            codec = formato.get("vcodec") or "vídeo"
        item = {
            "description": f"{descricao} {codec}" + (" (só vídeo)" if somente_video else " (com áudio)"),
            "format_id": format_id,
            "selector": f"{format_id}+bestaudio/best" if somente_video else format_id,
            "compativel": compativel,
        }
        chave = (*grupo, codec)
        prioridade = (formato.get("tbr") or 0, formato.get("filesize") or 0)
        if chave not in qualidades or prioridade > prioridades[chave]:
            qualidades[chave] = item
            prioridades[chave] = prioridade
        if compativel:
            grupos_compativeis.add(grupo)

    return {
        "title": info.get("title", "Desconhecido"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader", "Desconhecido"),
        "qualities": [
            item for chave, item in qualidades.items()
            if item["compativel"] or chave[:3] not in grupos_compativeis
        ],
    }


def detectar_tipo_url(url):
    partes = urlsplit(url if "://" in url else "//" + url)
    host = partes.hostname or ""
    if host != "youtu.be" and host != "youtube.com" and not host.endswith(".youtube.com"):
        return "video"
    consulta = parse_qs(partes.query)
    if partes.path.rstrip("/") == "/playlist" and consulta.get("list"):
        return "playlist"
    if consulta.get("list") and (
        consulta.get("v") or host == "youtu.be" or partes.path.startswith(("/shorts/", "/live/", "/embed/"))
    ):
        return "video_playlist"
    return "video"


def url_playlist_canonica(url):
    partes = urlsplit(url if "://" in url else "//" + url)
    host = (partes.hostname or "").lower().rstrip(".")
    consulta = parse_qs(partes.query)
    lista = consulta.get("list")
    if detectar_tipo_url(url) not in ("playlist", "video_playlist") or not lista:
        return None
    if host != "youtu.be" and host != "youtube.com" and not host.endswith(".youtube.com"):
        raise ValueError("Host da playlist não é permitido.")
    lista_id = lista[0]
    video_id = (consulta.get("v") or [""])[0]
    if lista_id.upper().startswith("RD") and video_id:
        if not YOUTUBE_VIDEO_ID_RE.fullmatch(video_id):
            raise ValueError("Vídeo inicial do Mix é inválido.")
        return "https://www.youtube.com/watch?" + urlencode({"v": video_id, "list": lista_id})
    return "https://www.youtube.com/playlist?" + urlencode({"list": lista_id})


def _url_playlist(url):
    return url_playlist_canonica(url)


def _ler_playlist(url, *, ydl_options=None):
    import yt_dlp

    opcoes = {"extract_flat": "in_playlist", "quiet": True, **(ydl_options or {})}
    partes = urlsplit(url if "://" in url else "//" + url)
    lista = parse_qs(partes.query).get("list", [""])[0]
    eh_mix = lista.upper().startswith("RD")
    if eh_mix:
        opcoes.setdefault("playlistend", MIX_PLAYLIST_LIMIT)
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        playlist = ydl.extract_info(url, download=False)
    if not playlist or not playlist.get("entries"):
        raise ValueError("A playlist está vazia ou não tem itens visíveis.")
    if eh_mix:
        playlist["_pegai_mix"] = True
        playlist["_pegai_playlist_limit"] = opcoes["playlistend"]
        playlist["_pegai_notice"] = (
            "Mix do YouTube: só a primeira faixa é garantida; o restante é regerado pelo YouTube "
            f"e pode diferir da fila que você vê. Baixa até {opcoes['playlistend']} itens. "
            "Para a lista exata, use uma playlist comum."
        )
    return playlist


def _titulo_video(url, *, ydl_options=None):
    import yt_dlp

    opcoes = {"quiet": True, "no_warnings": True, "noplaylist": True, **(ydl_options or {})}
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(url, download=False)
    return info or {}


def _nome_pasta_playlist(playlist):
    from yt_dlp.utils import sanitize_filename

    nome = sanitize_filename(playlist.get("title") or "Playlist", is_id=False)
    nome = nome.encode("utf-8")[:180].decode("utf-8", "ignore").strip(" .") or "Playlist"
    reservado = ntpath.isreserved(nome) if hasattr(ntpath, "isreserved") else PureWindowsPath(nome).is_reserved()
    return "_" + nome if reservado else nome


def _orientacao_destino(erro):
    while erro is not None:
        if isinstance(erro, OSError):
            if erro.errno == errno.ENOSPC:
                return "Espaço insuficiente. Libere espaço ou escolha outra pasta."
            if isinstance(erro, PermissionError) or erro.errno == errno.EROFS:
                return "Sem permissão para gravar. Escolha uma pasta com acesso de escrita."
            if isinstance(erro, (NotADirectoryError, FileExistsError, IsADirectoryError)):
                return "O caminho de destino conflita com um arquivo ou pasta. Escolha outra pasta."
        erro = erro.__cause__ or erro.__context__
    return None


def _categoria_falha(erro):
    texto = str(erro).lower()
    indisponivel = ("private video", "video unavailable", "video is unavailable",
                    "vídeo privado", "vídeo indisponível", "video removed",
                    "video has been removed", "removed by the uploader")
    return "private_or_unavailable" if any(item in texto for item in indisponivel) else "other"


def _baixar(url, pasta, opcoes_formato, playlist=None, *, on_progress=None, on_item=None,
            on_done=None, on_item_error=None, cancel_event=None, ydl_options=None):
    import yt_dlp

    os.makedirs(pasta, exist_ok=True)
    cancel_event = cancel_event or __import__("threading").Event()

    def progresso(dados):
        if cancel_event.is_set():
            raise yt_dlp.utils.DownloadCancelled("Download cancelado.")
        if on_progress:
            on_progress(dados)

    ydl_opts = {
        **opcoes_formato,
        "paths": {"home": os.path.abspath(pasta)},
        "outtmpl": NOME_ARQUIVO,
        "progress_hooks": [progresso],
        "noplaylist": True,
        **(ydl_options or {}),
    }
    ffmpeg_path = obter_caminho_ffmpeg()
    if ffmpeg_path:
        ydl_opts["ffmpeg_location"] = ffmpeg_path
    if playlist is not None:
        largura = max(2, len(str(len(playlist["entries"]))))
        ydl_opts["outtmpl"] = f"%(playlist_index)0{largura}d - {NOME_ARQUIVO}"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        if playlist is None:
            if ydl.download([url]):
                raise RuntimeError("O yt-dlp não conseguiu concluir o download.")
            resumo = {"saved": 1, "total": 1, "failures": []}
        else:
            resumo = _baixar_faixas(ydl, playlist, pasta, on_progress=on_progress,
                                    on_item=on_item, on_item_error=on_item_error,
                                    cancel_event=cancel_event)
    if on_done:
        on_done(resumo)
    return resumo


def _baixar_faixas(ydl, playlist, pasta, *, on_progress=None, on_item=None,
                   on_item_error=None, cancel_event=None):
    from yt_dlp.utils import YoutubeDLError

    cancel_event = cancel_event or __import__("threading").Event()
    total = len(playlist["entries"])
    falhas = []
    detalhes = []
    salvos = 0
    for numero, faixa in enumerate(playlist["entries"], 1):
        if cancel_event.is_set():
            break
        titulo = (faixa or {}).get("title") or (faixa or {}).get("id") or "Faixa indisponível"
        if on_item:
            on_item({"index": numero, "total": total, "title": titulo})
        contexto = {"playlist": playlist.get("title") or "Playlist", "playlist_index": numero}
        try:
            if not faixa or not ydl.process_ie_result(faixa, extra_info=contexto):
                raise ValueError("Faixa indisponível")
        except (YoutubeDLError, OSError, ValueError) as erro:
            falhas.append(f"{numero:02d} - {titulo} ({erro})")
            detalhes.append({"index": numero, "title": titulo, "error": str(erro), "category": _categoria_falha(erro)})
            if on_item_error:
                on_item_error({"index": numero, "total": total, "title": titulo, "error": str(erro), "category": detalhes[-1]["category"]})
            if _orientacao_destino(erro):
                break
        else:
            salvos += 1
    resumo = {"saved": salvos, "total": total, "failures": falhas,
              "failure_details": detalhes, "pending": total - salvos - len(falhas)}
    if on_progress:
        on_progress({"status": "playlist", **resumo})
    return resumo


def baixar_video(url, qualidade="bestvideo*+bestaudio/best", pasta="downloads", *, playlist=None,
                 perfil="compativel",
                 on_progress=None, on_item=None, on_done=None, on_item_error=None,
                 cancel_event=None, ydl_options=None):
    if perfil not in ("compativel", "maxima"):
        raise ValueError("perfil deve ser 'compativel' ou 'maxima'.")
    opcoes = {"format": qualidade}
    if perfil == "compativel":
        opcoes.update({
            "format_sort": ["vcodec:h264", "res", "acodec:m4a"],
            "merge_output_format": "mp4",
        })
    return _baixar(url, pasta, opcoes, playlist, on_progress=on_progress,
                   on_item=on_item, on_done=on_done, on_item_error=on_item_error,
                   cancel_event=cancel_event,
                   ydl_options=ydl_options)


def baixar_audio(url, pasta="downloads", *, playlist=None, on_progress=None, on_item=None,
                 on_done=None, on_item_error=None, cancel_event=None, ydl_options=None):
    opcoes_mp3 = {
        "format": "bestaudio/best",
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
    }
    return _baixar(url, pasta, opcoes_mp3, playlist, on_progress=on_progress,
                   on_item=on_item, on_done=on_done, on_item_error=on_item_error,
                   cancel_event=cancel_event,
                   ydl_options=ydl_options)
