#Script feito por Kássio Lima (ks) e ajuda do Copilot
import contextlib
import errno
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch


SCRIPT_PATH = Path(__file__).with_name("pegai.py")
SPEC = importlib.util.spec_from_file_location("pegai", SCRIPT_PATH)
downloader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(downloader)


class InstallYtDlpTests(unittest.TestCase):
    def test_rejects_python_older_than_311(self):
        with (
            patch.object(sys, "version_info", (3, 10, 0)),
            patch("subprocess.check_call") as check_call,
        ):
            with self.assertRaisesRegex(RuntimeError, "Python 3.11"):
                downloader.instalar_ytdlp()

        check_call.assert_not_called()

    def test_installs_dependencies_into_active_venv_without_restarting(self):
        with (
            patch.object(sys, "version_info", (3, 12, 0)),
            patch.object(sys, "prefix", "/project/.venv"),
            patch.object(sys, "base_prefix", "/usr"),
            patch.object(downloader, "_dependencies_installed", return_value=False),
            patch("subprocess.check_call") as check_call,
            patch("os.execv") as execv,
        ):
            downloader.instalar_ytdlp()

        check_call.assert_called_once_with(
            [sys.executable, "-m", "pip", "install", *downloader.INSTALL_PACKAGES]
        )
        execv.assert_not_called()

    def test_creates_venv_installs_dependencies_and_restarts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            venv_dir = Path(temp_dir) / ".venv"
            venv_python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            script_path = str(SCRIPT_PATH.resolve())
            arguments = [script_path, "--dry-run"]

            with (
                patch.object(sys, "version_info", (3, 12, 0)),
                patch.object(sys, "prefix", "/usr"),
                patch.object(sys, "base_prefix", "/usr"),
                patch.object(sys, "argv", arguments),
                patch.object(downloader, "_venv_dir", return_value=venv_dir),
                patch.object(downloader, "_dependencies_installed", return_value=False),
                patch("subprocess.check_call") as check_call,
                patch("os.execv") as execv,
            ):
                downloader.instalar_ytdlp()

        self.assertEqual(
            check_call.call_args_list,
            [
                call([sys.executable, "-m", "venv", str(venv_dir)]),
                call([str(venv_python), "-m", "pip", "install", *downloader.INSTALL_PACKAGES]),
            ],
        )
        execv.assert_called_once_with(
            str(venv_python),
            [str(venv_python), script_path, "--dry-run"],
        )

    def test_reuses_project_venv_even_if_system_python_has_packages(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            venv_dir = Path(temp_dir) / ".venv"
            venv_python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            venv_python.parent.mkdir(parents=True)
            venv_python.touch()
            script_path = str(SCRIPT_PATH.resolve())

            with (
                patch.object(sys, "version_info", (3, 12, 0)),
                patch.object(sys, "prefix", "/usr"),
                patch.object(sys, "base_prefix", "/usr"),
                patch.object(sys, "argv", [script_path]),
                patch.object(downloader, "_venv_dir", return_value=venv_dir),
                patch.object(downloader, "_python_is_supported", return_value=True),
                patch.object(downloader, "_dependencies_installed", return_value=True) as installed,
                patch("subprocess.check_call") as check_call,
                patch("os.execv") as execv,
            ):
                downloader.instalar_ytdlp()

        installed.assert_called_once_with(venv_python)
        check_call.assert_not_called()
        execv.assert_called_once_with(str(venv_python), [str(venv_python), script_path])

    def test_preserves_existing_directory_with_missing_or_unsupported_python(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            venv_dir = Path(temp_dir) / ".venv"
            venv_python = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            venv_python.parent.mkdir(parents=True)
            arquivo = venv_dir / "pessoal.txt"
            arquivo.write_text("preservar", encoding="utf-8")

            with (
                patch.object(sys, "version_info", (3, 12, 0)),
                patch.object(sys, "prefix", "/usr"),
                patch.object(sys, "base_prefix", "/usr"),
                patch.object(downloader, "_venv_dir", return_value=venv_dir),
                patch.object(downloader, "_python_is_supported", return_value=False),
                patch("subprocess.check_call") as check_call,
                patch("os.execv") as execv,
            ):
                for has_python in (False, True):
                    with self.subTest(has_python=has_python):
                        if has_python:
                            venv_python.touch()
                        with self.assertRaisesRegex(RuntimeError, r"\.venv\.backup"):
                            downloader.instalar_ytdlp()
                        check_call.assert_not_called()
                        execv.assert_not_called()
                        self.assertEqual(arquivo.read_text(encoding="utf-8"), "preservar")


class QualitySelectionTests(unittest.TestCase):
    def test_listar_qualidades_normalizes_fps_and_keeps_best_format(self):
        casos = [
            ("maior bitrate", {"fps": 24, "tbr": 1000, "filesize": 9000},
             {"fps": 24.0, "tbr": 2000, "filesize": 1000}, "segundo"),
            ("maior bitrate primeiro", {"fps": 24.0, "tbr": 2000},
             {"fps": 24, "tbr": 1000}, "primeiro"),
            ("fps arredondado", {"fps": 23.976, "tbr": 1000},
             {"fps": 24, "tbr": 2000}, "segundo"),
            ("sem bitrate", {"fps": 24, "tbr": None, "filesize": 1000},
             {"fps": 24.0, "filesize": 2000}, "segundo"),
            ("maior arquivo primeiro", {"fps": 24.0, "filesize": 2000},
             {"fps": 24, "filesize": 1000}, "primeiro"),
            ("empate de bitrate", {"fps": 24, "tbr": 1000, "filesize": 1000},
             {"fps": 24.0, "tbr": 1000, "filesize": 2000}, "segundo"),
            ("sem metadados", {"fps": 24}, {"fps": 24.0}, "primeiro"),
            ("empate completo", {"fps": 24, "tbr": 1000, "filesize": 2000},
             {"fps": 24.0, "tbr": 1000, "filesize": 2000}, "primeiro"),
        ]
        for nome, primeiro, segundo, escolhido in casos:
            with self.subTest(nome=nome):
                formatos = [
                    {"format_id": identificador, "ext": "mp4", "resolution": "1920×788",
                     "vcodec": "avc1.640028", "acodec": "none", **dados}
                    for identificador, dados in (("primeiro", primeiro), ("segundo", segundo))
                ]
                ydl = MagicMock()
                ydl.return_value.__enter__.return_value.extract_info.return_value = {"formats": formatos}
                with patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=ydl)}):
                    resultado = downloader.core.listar_qualidades("https://example.invalid/video")

                self.assertEqual(resultado["qualities"], [{
                    "description": "1920×788 24fps H.264 (só vídeo)",
                    "format_id": escolhido,
                    "selector": f"{escolhido}+bestaudio/best",
                    "compativel": True,
                }])

    def test_listar_qualidades_prefers_h264_over_vp9_and_av1(self):
        class FakeYoutubeDL:
            def __init__(self, options):
                self.options = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download):
                return {
                    "title": "Teste",
                    "duration": 10,
                    "uploader": "Canal",
                    "formats": [
                        {"format_id": "399", "ext": "mp4", "resolution": "1080p", "vcodec": "av01", "acodec": "none", "fps": 24.0, "tbr": 3000},
                        {"format_id": "398", "ext": "mp4", "resolution": "1080p", "vcodec": "vp09", "acodec": "none", "fps": 24, "tbr": 2000},
                        {"format_id": "137", "ext": "mp4", "resolution": "1080p", "vcodec": "avc1", "acodec": "none", "fps": 24, "tbr": 1000},
                    ],
                }

        with patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}):
            dados = downloader.core.listar_qualidades("https://example.invalid/video")

        self.assertEqual(len(dados["qualities"]), 1)
        self.assertEqual(dados["qualities"][0]["format_id"], "137")
        self.assertEqual(dados["qualities"][0]["selector"], "137+bestaudio/best")
        self.assertTrue(dados["qualities"][0]["compativel"])

    def test_compativel_profile_prioritizes_h264_in_format_sort(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured.update(options)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def download(self, urls):
                return 0

        with (
            patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}),
            patch.object(downloader.core, "obter_caminho_ffmpeg", return_value=None),
            patch("os.makedirs"),
        ):
            downloader.core.baixar_video("https://example.invalid/video", perfil="compativel")

        self.assertEqual(captured["format_sort"], ["vcodec:h264", "res", "acodec:m4a"])

    def test_quality_selectors_keep_audio_formats_correct(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured.update(options)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download):
                return {
                    "title": "Teste",
                    "duration": None,
                    "uploader": "Canal",
                    "formats": [
                        {
                            "format_id": "18",
                            "ext": "mp4",
                            "resolution": "360p",
                            "vcodec": "avc1",
                            "acodec": "aac",
                        },
                        {
                            "format_id": "399",
                            "ext": "mp4",
                            "resolution": "1080p",
                            "vcodec": "av01",
                            "acodec": "none",
                            "fps": 30,
                        },
                        {
                            "format_id": "137",
                            "ext": "mp4",
                            "resolution": "1080p",
                            "vcodec": "avc1",
                            "acodec": "none",
                            "fps": 30,
                        },
                    ],
                }

        with (
            patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            qualities, _ = downloader.listar_qualidades("https://example.invalid/watch?v=1&list=2")
            dados = downloader.core.listar_qualidades("https://example.invalid/video")

        self.assertTrue(captured["noplaylist"])
        self.assertIn("Duração indisponível", output.getvalue())
        self.assertEqual(qualities["360p H.264 (com áudio)"], "18")
        self.assertEqual(qualities["1080p 30fps H.264 (só vídeo)"], "137+bestaudio/best")

        qualidade = next(item for item in dados["qualities"] if item["format_id"] == "137")
        self.assertTrue(qualidade["compativel"])
        self.assertEqual(qualidade["selector"], "137+bestaudio/best")
        self.assertNotIn("399", [item["format_id"] for item in dados["qualities"]])

    def test_menu_passes_selected_selector_without_duplicating_audio(self):
        selector = "137+bestaudio/best"
        with (
            patch("builtins.input", side_effect=["https://example.invalid/video", "2", "", "", "0", "-1", "2", "x", "1"]),
            patch.object(downloader, "pasta_downloads_padrao", return_value="/tmp/downloads"),
            patch.object(downloader, "listar_qualidades", return_value=({"1080p": selector}, "Teste")),
            patch.object(downloader, "baixar_video") as download,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            downloader.menu()

        download.assert_called_once_with(
            "https://example.invalid/video", qualidade=selector, pasta="/tmp/downloads", perfil="compativel"
        )

    def test_download_error_does_not_retry_with_another_quality(self):
        with (
            patch("builtins.input", side_effect=["url", "2", "destino", "1", "1"]),
            patch.object(downloader, "listar_qualidades", return_value=({"360p": "18"}, "Teste")),
            patch.object(downloader, "baixar_video", side_effect=ValueError("falha no download")) as download,
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            downloader.menu()

        download.assert_called_once_with("url", qualidade="18", pasta="destino", perfil="compativel")
        self.assertIn("falha no download", output.getvalue())


class PlaylistTests(unittest.TestCase):
    url = "https://www.youtube.com/playlist?list=PLteste"
    info = {"title": "Meu álbum", "entries": [{"title": t} for t in ("Um", "Dois", "Três", "Quatro")]}

    def test_mixed_links_ask_scope_but_direct_playlist_does_not(self):
        with patch("builtins.input", side_effect=AssertionError):
            self.assertEqual(downloader._url_playlist(self.url), self.url)
            self.assertIsNone(downloader._url_playlist("https://youtube.com/watch?v=abc"))
        for url in ("https://youtu.be/abc?list=PLteste", "https://music.youtube.com/watch?v=abc&list=PLteste"):
            with self.subTest(url=url), patch("builtins.input", side_effect=["x", "2"]):
                self.assertEqual(downloader._url_playlist(url), self.url)
            with patch("builtins.input", return_value=""):
                self.assertIsNone(downloader._url_playlist(url))

    def test_mix_keeps_initial_video_and_common_playlist_stays_canonical(self):
        mix = "https://www.youtube.com/watch?v=abc123_-&list=RDabc"
        self.assertEqual(
            downloader.core.url_playlist_canonica(mix),
            "https://www.youtube.com/watch?v=abc123_-&list=RDabc",
        )
        common = "https://www.youtube.com/watch?v=abc&list=PLteste"
        self.assertEqual(
            downloader.core.url_playlist_canonica(common),
            "https://www.youtube.com/playlist?list=PLteste",
        )

    def test_mix_playlist_applies_configured_item_limit(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured.update(options)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download):
                return {"title": "Mix", "entries": [{"id": "abc"}]}

        with patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}):
            playlist = downloader.core._ler_playlist("https://www.youtube.com/watch?v=abc&list=RDabc")

        self.assertEqual(captured["playlistend"], downloader.core.MIX_PLAYLIST_LIMIT)
        self.assertTrue(playlist["_pegai_mix"])
        self.assertEqual(
            playlist["_pegai_notice"],
            "Mix do YouTube: só a primeira faixa é garantida; o restante é regerado pelo YouTube "
            f"e pode diferir da fila que você vê. Baixa até {downloader.core.MIX_PLAYLIST_LIMIT} itens. "
            "Para a lista exata, use uma playlist comum.",
        )

    def test_playlist_destination_is_suggested_but_can_be_replaced(self):
        for resposta in ("", "Minha pasta"):
            with (
                self.subTest(resposta=resposta),
                patch("builtins.input", side_effect=[self.url, "3", resposta]) as prompt,
                patch.object(downloader, "_ler_playlist", return_value=self.info),
                patch.object(downloader, "pasta_downloads_padrao", return_value="Downloads"),
                patch.object(downloader, "_nome_pasta_playlist", return_value="Meu álbum"),
                patch.object(downloader, "ffmpeg_instalado", return_value=True),
                patch.object(downloader, "baixar_audio") as baixar,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                downloader.menu()
            sugestao = str(Path("Downloads") / "Meu álbum")
            self.assertIn(sugestao, prompt.call_args.args[0])
            baixar.assert_called_once_with(self.url, pasta=resposta or sugestao, playlist=self.info)

    def test_failed_track_keeps_order_and_later_tracks_download(self):
        ydl_factory = MagicMock()
        ydl = ydl_factory.return_value.__enter__.return_value
        utils = SimpleNamespace(YoutubeDLError=RuntimeError)
        modulo = SimpleNamespace(YoutubeDL=ydl_factory, utils=utils)
        ydl.process_ie_result.side_effect = [{"id": "1"}, RuntimeError("privada"), None, {"id": "4"}]
        with (
            tempfile.TemporaryDirectory() as pasta,
            patch.dict(sys.modules, {"yt_dlp": modulo, "yt_dlp.utils": utils}),
            patch.object(downloader, "obter_caminho_ffmpeg", return_value=None),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            downloader.baixar_audio(self.url, pasta=pasta, playlist=self.info)
        self.assertIn("%(playlist_index)02d", ydl_factory.call_args.args[0]["outtmpl"])
        self.assertEqual([c.kwargs["extra_info"]["playlist_index"] for c in ydl.process_ie_result.call_args_list],
                         [1, 2, 3, 4])
        resumo = output.getvalue().split("Playlist:")[-1]
        for trecho in ("2 de 4", "Falhas: 2", "02 - Dois", "03 - Três"):
            self.assertIn(trecho, resumo)

    def test_permission_error_guides_user_to_another_folder(self):
        with (
            patch("builtins.input", side_effect=["https://youtu.be/abc", "1", "destino", ""]),
            patch.object(downloader, "baixar_video", side_effect=PermissionError(errno.EACCES, "negado")),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            downloader.menu()
        self.assertIn("pasta com acesso de escrita", output.getvalue())
        self.assertNotIn("Arquivo salvo", output.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("yt_dlp"), "Requer o yt-dlp da venv do projeto")
    def test_yt_dlp_keeps_real_playlist_numbers_in_filenames(self):
        from yt_dlp import YoutubeDL

        options = {"outtmpl": "%(playlist_index)02d - " + downloader.NOME_ARQUIVO,
                   "quiet": True, "simulate": True}
        entrada = {"id": "abc", "title": "Música", "url": "https://example.invalid/musica.mp4",
                   "extractor": "teste", "extractor_key": "Teste"}
        with YoutubeDL(options) as ydl, contextlib.redirect_stdout(io.StringIO()) as output:
            downloader._baixar_faixas(ydl, {"title": "Álbum", "entries": [None, entrada]}, "destino")
            self.assertIn("1 de 2", output.getvalue())
            self.assertEqual(ydl.prepare_filename(entrada), "02 - Música [abc].mp4")

    def test_playlist_quality_cap_applies_to_every_video(self):
        with (
            patch("builtins.input", side_effect=[self.url, "2", "destino", "1", "zero", "720"]),
            patch.object(downloader, "_ler_playlist", return_value=self.info),
            patch.object(downloader, "_nome_pasta_playlist", return_value="Meu álbum"),
            patch.object(downloader, "baixar_video") as baixar,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            downloader.menu()
        baixar.assert_called_once_with(self.url, qualidade="bestvideo*[height<=720]+bestaudio/best[height<=720]",
                                       pasta="destino", playlist=self.info, perfil="compativel")


class FfmpegTests(unittest.TestCase):
    def test_finds_portable_ffmpeg_from_imageio_package(self):
        imageio_ffmpeg = SimpleNamespace(get_ffmpeg_exe=lambda: "/venv/ffmpeg")
        with (
            patch("shutil.which", return_value=None),
            patch("os.path.isdir", return_value=False),
            patch.dict(sys.modules, {"imageio_ffmpeg": imageio_ffmpeg}),
        ):
            self.assertEqual(downloader.obter_caminho_ffmpeg(), "/venv/ffmpeg")

    def test_video_download_uses_best_merged_format_and_portable_ffmpeg(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def download(self, urls):
                self.urls = urls

        fake_yt_dlp = SimpleNamespace(YoutubeDL=FakeYoutubeDL)
        with (
            patch.dict(sys.modules, {"yt_dlp": fake_yt_dlp}),
            patch.object(downloader, "obter_caminho_ffmpeg", return_value="/venv/ffmpeg"),
            patch("os.makedirs"),
        ):
            downloader.baixar_video("https://example.invalid/video")

        self.assertEqual(captured["options"]["format"], "bestvideo*+bestaudio/best")
        self.assertEqual(captured["options"]["format_sort"], ["vcodec:h264", "res", "acodec:m4a"])
        self.assertEqual(captured["options"]["merge_output_format"], "mp4")
        self.assertEqual(Path(captured["options"]["outtmpl"]).name, "%(title)s [%(id)s].%(ext)s")
        self.assertEqual(captured["options"]["ffmpeg_location"], "/venv/ffmpeg")

    def test_audio_download_uses_portable_ffmpeg(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured["options"] = options

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def download(self, urls):
                captured["urls"] = urls

        with (
            patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}),
            patch.object(downloader, "obter_caminho_ffmpeg", return_value="/venv/ffmpeg"),
            patch("os.makedirs"),
        ):
            downloader.baixar_audio("https://example.invalid/video")

        self.assertEqual(captured["options"]["ffmpeg_location"], "/venv/ffmpeg")
        self.assertEqual(captured["options"]["postprocessors"][0]["preferredcodec"], "mp3")
        self.assertEqual(Path(captured["options"]["outtmpl"]).name, "%(title)s [%(id)s].%(ext)s")

    def test_video_maxima_profile_keeps_current_selector(self):
        captured = {}

        class FakeYoutubeDL:
            def __init__(self, options):
                captured.update(options)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def download(self, urls):
                return 0

        with (
            patch.dict(sys.modules, {"yt_dlp": SimpleNamespace(YoutubeDL=FakeYoutubeDL)}),
            patch.object(downloader.core, "obter_caminho_ffmpeg", return_value=None),
            patch("os.makedirs"),
        ):
            downloader.core.baixar_video("https://example.invalid/video", perfil="maxima")

        self.assertNotIn("format_sort", captured)
        self.assertNotIn("merge_output_format", captured)

    def test_video_profile_must_be_known(self):
        with self.assertRaisesRegex(ValueError, "perfil"):
            downloader.core.baixar_video("https://example.invalid/video", perfil="webm")


if __name__ == "__main__":
    unittest.main()
