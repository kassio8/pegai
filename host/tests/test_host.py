import io
import json
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from host import pegai_host


class ProtocolTests(unittest.TestCase):
    def test_round_trip(self):
        stream = io.BytesIO()
        mensagem = {"id": "1", "ação": "ping", "ok": True}
        pegai_host.write_message(stream, mensagem)
        stream.seek(0)
        self.assertEqual(pegai_host.read_message(stream), mensagem)

    def test_invalid_json_is_rejected_without_decoding_partial_payload(self):
        stream = io.BytesIO(struct.pack("=I", 1) + b"{")
        with self.assertRaisesRegex(ValueError, "JSON inválido"):
            pegai_host.read_message(stream)

    def test_oversized_message_is_rejected_before_payload_read(self):
        stream = io.BytesIO(struct.pack("=I", pegai_host.MAX_MESSAGE_SIZE + 1))
        with self.assertRaisesRegex(pegai_host.ProtocolError, "tamanho máximo"):
            pegai_host.read_message(stream)

    def test_incomplete_frame_is_protocol_error(self):
        stream = io.BytesIO(struct.pack("=I", 3) + b"{}")
        with self.assertRaises(pegai_host.ProtocolError):
            pegai_host.read_message(stream)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.host = pegai_host.NativeHost(output=io.BytesIO(), config_path=self._config())

    def _config(self):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / "config.json"
        path.write_text(json.dumps({"download_dir": self.temp.name}), encoding="utf-8")
        self.addCleanup(self.temp.cleanup)
        return path

    def test_rejects_url_outside_allowlist(self):
        with self.assertRaisesRegex(ValueError, "Host"):
            self.host.handle({"id": "1", "action": "info", "url": "https://example.com/video"})

    def test_rejects_malformed_url(self):
        with self.assertRaisesRegex(ValueError, "URL inválida"):
            self.host.handle({"id": "1", "action": "info", "url": "https://[::1"})

    def test_rejects_invalid_format_id(self):
        with self.assertRaisesRegex(ValueError, "format_id"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "format_id": "18;rm -rf"})

    def test_rejects_format_expression_as_format_id(self):
        with self.assertRaisesRegex(ValueError, "format_id"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "format_id": "bestvideo+bestaudio"})

    def test_rejects_selector_sent_as_format_id(self):
        with self.assertRaisesRegex(ValueError, "format_id"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "format_id": "137+bestaudio/best"})

    def test_rejects_format_id_outside_last_info(self):
        self.host.last_formats["https://youtu.be/abc"] = {"137": "137+bestaudio/best"}
        with self.assertRaisesRegex(ValueError, "último info"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "format_id": "18"})

    def test_info_hides_selector_and_download_uses_mapped_selector(self):
        data = {"title": "Vídeo", "duration": 1, "uploader": "Canal", "qualities": [
            {"format_id": "137", "selector": "137+bestaudio/best", "description": "1080p H.264", "compativel": True},
        ]}
        with patch.object(pegai_host.core, "listar_qualidades", return_value=data), patch.object(self.host, "_start_download") as start:
            response = self.host.handle({"id": "i", "action": "info", "url": "https://youtu.be/abc"})
            self.host.handle({"id": "d", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "format_id": "137"})
        self.assertNotIn("selector", response["qualities"][0])
        self.assertEqual(start.call_args.args[3], "137+bestaudio/best")

    def test_rejects_invalid_video_profile(self):
        with self.assertRaisesRegex(ValueError, "perfil"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "perfil": "webm"})

    def test_ids_generate_youtube_urls_in_order(self):
        ids = ["AAAAAAAAAAA", "BBBBBBBBBBB", "CCCCCCCCCCC"]
        entries = pegai_host._entradas_dos_ids(ids)
        self.assertEqual([entry["url"] for entry in entries], [
            "https://www.youtube.com/watch?v=AAAAAAAAAAA",
            "https://www.youtube.com/watch?v=BBBBBBBBBBB",
            "https://www.youtube.com/watch?v=CCCCCCCCCCC",
        ])
        self.assertEqual([entry["id"] for entry in entries], ids)

    def test_ids_reject_invalid_duplicate_and_too_many_values(self):
        for ids in (["short"], ["AAAAAAAAAAA", "AAAAAAAAAAA"], ["AAAAAAAAAAA"] * 101):
            with self.subTest(ids=len(ids)), self.assertRaises(ValueError):
                self.host.handle({"id": "1", "action": "download", "ids": ids, "mode": "audio"})

    def test_ids_reject_url_or_path_fields(self):
        for extra in ({"url": "https://youtu.be/abc"}, {"path": "/tmp/out"}):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "URL nem caminho"):
                self.host.handle({"id": "1", "action": "download", "ids": ["AAAAAAAAAAA"], "mode": "audio", **extra})

    def test_ids_folder_uses_first_title_and_host_config(self):
        playlist = {}
        with (
            patch.object(pegai_host.core, "_titulo_video", return_value={"title": "Primeira música"}),
            patch.object(pegai_host.core, "_nome_pasta_playlist", side_effect=lambda value: playlist.update(value) or "Mix - Primeira música"),
            patch.object(self.host, "_start_download") as start,
        ):
            self.host.handle({"id": "1", "action": "download", "ids": ["AAAAAAAAAAA", "BBBBBBBBBBB"], "mode": "audio"})
        self.assertEqual(playlist["title"], "Mix - Primeira música")
        self.assertIn("Mix - Primeira música", start.call_args.args[5])
        self.assertEqual([entry["id"] for entry in start.call_args.args[6]["entries"]], ["AAAAAAAAAAA", "BBBBBBBBBBB"])

    def test_rejects_output_path_from_extension(self):
        with self.assertRaisesRegex(ValueError, "pasta de saída"):
            self.host.handle({"id": "1", "action": "download", "url": "https://youtu.be/abc", "mode": "video", "path": "/tmp/fora-do-config"})

    def test_keeps_playlist_destination_inside_configured_directory(self):
        with patch.object(pegai_host.core, "_nome_pasta_playlist", return_value="../../fora"):
            with patch.object(pegai_host.core, "_ler_playlist", return_value={"title": "x", "entries": [{"id": "1"}]}):
                with self.assertRaisesRegex(ValueError, "Nome de playlist"):
                    self.host.handle({"id": "1", "action": "download", "url": "https://youtube.com/playlist?list=abc", "mode": "video", "playlist": True})

    def test_ping_is_diagnostic_when_yt_dlp_is_missing(self):
        with patch.dict(__import__("sys").modules, {"yt_dlp": None}):
            response = self.host.handle({"id": "1", "action": "ping"})
        self.assertTrue(response["ok"])
        self.assertIsNone(response["yt_dlp_version"])
        self.assertIn("yt-dlp indisponível", response["warning"])


class DownloadTests(unittest.TestCase):
    def test_failure_summary_groups_private_items_and_shortens_other_errors(self):
        details = [
            {"index": index, "title": f"Privado {index}", "error": "Private video", "category": "private_or_unavailable"}
            for index in range(2, 11)
        ]
        details.append({"index": 12, "title": "Outro", "error": "Falha curta\nUse cookies from browser for help", "category": "other"})
        linhas = pegai_host._resumo_falhas(details)
        self.assertEqual(linhas[0], "9 vídeos privados ou indisponíveis (faixas 02 a 10)")
        self.assertEqual(linhas[1], "12 - Outro: Falha curta")

    def test_mocked_download_emits_progress_and_done(self):
        output = io.BytesIO()
        finished = threading.Event()
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "config.json"
            config.write_text(json.dumps({"download_dir": temp}), encoding="utf-8")
            host = pegai_host.NativeHost(output=output, config_path=config)

            def fake_download(*args, **kwargs):
                kwargs["on_progress"]({"status": "downloading", "_percent_str": "50%", "_speed_str": "1MiB/s", "_eta_str": "2"})
                kwargs["on_done"]({"saved": 1, "total": 1, "failures": [], "pending": 0})
                finished.set()

            with patch.object(pegai_host.core, "baixar_video", side_effect=fake_download):
                host.handle({"id": "d1", "action": "download", "url": "https://youtu.be/abc", "mode": "video"})
                self.assertTrue(finished.wait(2))

            output.seek(0)
            mensagens = []
            while output.tell() < len(output.getvalue()):
                mensagens.append(pegai_host.read_message(output))
            eventos = [item.get("event") for item in mensagens]
            self.assertEqual(eventos, ["started", "progress", "done"])
            self.assertEqual(mensagens[1]["percent"], "50%")
            self.assertEqual(mensagens[2]["summary"]["saved"], 1)
            self.assertEqual(mensagens[2]["summary"]["folders"], [Path(temp).name])


if __name__ == "__main__":
    unittest.main()
