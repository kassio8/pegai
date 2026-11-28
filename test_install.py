import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import install


class ManifestTests(unittest.TestCase):
    def test_chrome_manifest_uses_stable_origin_and_stdio(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(install, "chrome_extension_id", return_value="abc123"):
                path = install.manifest_file(temp, "chrome", "/tmp/pegai_host.sh")
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "br.pegai.host")
        self.assertEqual(data["type"], "stdio")
        self.assertEqual(data["allowed_origins"], ["chrome-extension://abc123/"])
        self.assertNotIn("allowed_extensions", data)

    def test_firefox_manifest_uses_extension_id(self):
        data = install.host_manifest("firefox", "/tmp/pegai_host.sh")
        self.assertEqual(data["allowed_extensions"], ["pegai@kassio8.local"])
        self.assertNotIn("allowed_origins", data)

    def test_manifest_directories_match_linux_and_macos(self):
        home = Path("/tmp/test-home")
        linux = install.manifest_directories("linux", home)
        mac = install.manifest_directories("darwin", home)
        self.assertEqual(linux["chrome"], home / ".config/google-chrome/NativeMessagingHosts")
        self.assertEqual(linux["firefox"], home / ".mozilla/native-messaging-hosts")
        self.assertEqual(mac["chrome"], home / "Library/Application Support/Google/Chrome/NativeMessagingHosts")
        self.assertEqual(mac["firefox"], home / "Library/Application Support/Mozilla/NativeMessagingHosts")

    def test_wrapper_uses_absolute_venv_python(self):
        with tempfile.TemporaryDirectory() as temp:
            wrapper = Path(temp) / "pegai_host.sh"
            with patch.object(install, "wrapper_path", return_value=wrapper):
                install.write_wrapper(Path(temp) / ".venv" / "bin" / "python")
            text = wrapper.read_text(encoding="utf-8")
        self.assertIn(f'exec "{Path(temp).resolve() / ".venv/bin/python"}"', text)
        self.assertNotIn('exec "python"', text)

    def test_wrapper_does_not_resolve_venv_python_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            venv_python = Path(temp) / ".venv" / "bin" / "python"
            venv_python.parent.mkdir(parents=True)
            target = Path(temp) / "system-python"
            target.touch()
            venv_python.symlink_to(target)
            wrapper = Path(temp) / "pegai_host.sh"
            with patch.object(install, "wrapper_path", return_value=wrapper):
                install.write_wrapper(venv_python)
            text = wrapper.read_text(encoding="utf-8")
        self.assertIn(str(venv_python), text)
        self.assertNotIn(str(target), text)

    def test_missing_yt_dlp_aborts_before_registering_manifest(self):
        args = SimpleNamespace(chrome=True, firefox=False)
        with tempfile.TemporaryDirectory() as temp:
            venv = Path(temp) / ".venv"
            python = venv / "bin" / "python"
            python.parent.mkdir(parents=True)
            python.touch()
            with (
                patch.object(install, "venv_dir", return_value=venv),
                patch.object(install, "venv_python", return_value=python),
                patch.object(install.sys, "version_info", (3, 12, 0)),
                patch.object(install, "_python_is_supported", return_value=True),
                patch.object(install, "_dependencies_installed", return_value=True),
                patch.object(install, "verify_venv_dependencies", return_value=False),
                patch.object(install, "write_wrapper") as write_wrapper,
                patch.object(install, "register_browser") as register_browser,
            ):
                with self.assertRaisesRegex(RuntimeError, "yt-dlp"):
                    install.install(args)
                write_wrapper.assert_not_called()
                register_browser.assert_not_called()


class WindowsRegistrationTests(unittest.TestCase):
    def test_register_and_remove_use_hkcu_path(self):
        registry = MagicMock()
        registry.HKEY_CURRENT_USER = object()
        registry.KEY_WRITE = 1
        registry.REG_SZ = 1
        key = registry.CreateKeyEx.return_value.__enter__.return_value
        install.register_windows("chrome", "/tmp/manifest.json", registry)
        path = registry.CreateKeyEx.call_args.args[1]
        self.assertEqual(path, r"Software\Google\Chrome\NativeMessagingHosts\br.pegai.host")
        key_set = key.SetValueEx if hasattr(key, "SetValueEx") else registry.SetValueEx
        self.assertTrue(registry.SetValueEx.called or key_set.called)
        install.unregister_windows("firefox", registry)
        self.assertEqual(registry.DeleteKey.call_args.args[1], r"Software\Mozilla\NativeMessagingHosts\br.pegai.host")


if __name__ == "__main__":
    unittest.main()
