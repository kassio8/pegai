import io
import json
import tempfile
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import install


class MockWindowsRegistry:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_WRITE = 2
    REG_SZ = 1

    def __init__(self, browsers):
        self.keys = {
            install.WINDOWS_REGISTRY[browser] + "\\" + install.HOST_NAME
            for browser in browsers
        }
        self.values = {}

    def CreateKeyEx(self, root, key_path, reserved=0, access=0):
        self.keys.add(key_path)
        return nullcontext(key_path)

    def SetValueEx(self, key_path, value_name, reserved, value_type, value):
        self.values[key_path] = value

    def DeleteKey(self, root, key_path):
        if key_path not in self.keys:
            raise FileNotFoundError(key_path)
        self.keys.remove(key_path)

    def OpenKey(self, root, key_path, reserved=0, access=0):
        if key_path not in self.keys:
            raise FileNotFoundError(key_path)
        return nullcontext()


class ManifestTests(unittest.TestCase):
    def test_print_instructions_use_extracted_zip_paths_without_dist(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "ROOT", Path(temp)):
            output = io.StringIO()
            with patch.object(install, "ensure_extension_dist") as ensure_dist:
                with redirect_stdout(output):
                    install.print_instructions(["chrome", "firefox", "brave"])
            ensure_dist.assert_not_called()
        text = output.getvalue()
        self.assertIn("Carregar sem compactação → a pasta extraída do zip do Chrome", text)
        self.assertEqual(text.count("Modo do desenvolvedor"), 2)
        self.assertNotIn("Modo desenvolvedor", text)
        self.assertIn("Carregar extensão temporária → o manifest.json da pasta extraída do zip do Firefox", text)
        self.assertNotIn("dist/chrome", text)
        self.assertNotIn("dist/firefox/manifest.json", text)

    def test_print_instructions_keep_dist_paths_when_dist_exists(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "ROOT", Path(temp)):
            (Path(temp) / "dist").mkdir()
            output = io.StringIO()
            with redirect_stdout(output):
                install.print_instructions(["chrome", "firefox", "brave"])
        text = output.getvalue()
        self.assertEqual(text.count("dist/chrome"), 2)
        self.assertIn("dist/firefox/manifest.json", text)
        self.assertNotIn("pasta extraída do zip", text)

    def test_print_instructions_build_dist_for_repository_clone_if_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "extension").mkdir()
            (root / "build.py").write_text(
                "from pathlib import Path\n"
                "def build_extension_dirs():\n"
                "    (Path(__file__).parent / 'build-called').touch()\n"
                "    for name in ('chrome', 'firefox'):\n"
                "        (Path(__file__).parent / 'dist' / name).mkdir(parents=True, exist_ok=True)\n"
                "    (Path(__file__).parent / 'dist' / 'firefox' / 'manifest.json').touch()\n",
                encoding="utf-8",
            )
            with patch.object(install, "ROOT", root):
                install.ensure_extension_dist()
                output = io.StringIO()
                with redirect_stdout(output):
                    install.print_instructions(["chrome", "firefox"])
            self.assertTrue((root / "build-called").exists())
            self.assertIn(str((root / "dist/chrome").resolve()), output.getvalue())
            self.assertIn(str((root / "dist/firefox/manifest.json").resolve()), output.getvalue())

    def test_existing_dist_skips_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "dist/chrome").mkdir(parents=True)
            (root / "extension").mkdir()
            (root / "build.py").write_text("raise AssertionError('build should not run')\n", encoding="utf-8")
            with patch.object(install, "ROOT", root):
                install.ensure_extension_dist()
            self.assertFalse((root / "build-called").exists())

    def test_missing_build_script_or_extension_keeps_zip_fallback(self):
        for create_build, create_extension in ((False, True), (True, False)):
            with self.subTest(create_build=create_build, create_extension=create_extension), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                if create_build:
                    (root / "build.py").write_text("raise AssertionError('build should not run')\n", encoding="utf-8")
                if create_extension:
                    (root / "extension").mkdir()
                with patch.object(install, "ROOT", root):
                    install.ensure_extension_dist()
                self.assertFalse((root / "dist").exists())

    def test_dist_failure_reports_registered_host_and_returns_exit_code_1(self):
        events = []

        def register(*_args, **_kwargs):
            events.append("register")
            return "/tmp/br.pegai.host.json"

        def fail_build():
            events.append("dist")
            raise OSError("permissão negada")

        with (
            patch.object(install, "ensure_venv", return_value=Path("/tmp/python")),
            patch.object(install, "write_wrapper", return_value=Path("/tmp/host")),
            patch.object(install, "create_config"),
            patch.object(install, "selected_browsers", return_value=["chrome"]),
            patch.object(install, "smoke_test"),
            patch.object(install, "register_browser", side_effect=register),
            patch.object(install, "ensure_extension_dist", side_effect=fail_build),
            patch.object(install, "print_instructions") as print_instructions,
        ):
            output = io.StringIO()
            with redirect_stdout(output):
                exit_code = install.main(["--chrome"])

        self.assertEqual(exit_code, 1)
        self.assertEqual(events, ["register", "dist"])
        self.assertIn("O host foi registrado, mas o dist não foi gerado", output.getvalue())
        self.assertIn("python build.py", output.getvalue())
        self.assertNotIn("Traceback", output.getvalue())
        print_instructions.assert_not_called()

    def test_uninstall_without_browser_flags_always_selects_all_browsers(self):
        browsers = ["chrome", "chromium", "edge", "brave", "firefox"]
        with (
            patch.object(install, "detected_browsers", return_value=["chrome"]) as detected_browsers,
            patch.object(install, "uninstall") as uninstall,
        ):
            install.main(["--uninstall"])
        uninstall.assert_called_once_with(browsers)
        detected_browsers.assert_not_called()

    def test_uninstall_with_brave_flag_selects_only_brave(self):
        with (
            patch.object(install, "detected_browsers", return_value=["chrome"]) as detected_browsers,
            patch.object(install, "uninstall") as uninstall,
        ):
            install.main(["--uninstall", "--brave"])
        uninstall.assert_called_once_with(["brave"])
        detected_browsers.assert_not_called()

    def test_browser_flags_select_brave_chromium_and_edge(self):
        selected = install.selected_browsers(force_brave=True, force_chromium=True, force_edge=True)
        self.assertEqual(selected, ["chromium", "edge", "brave"])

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
        self.assertEqual(linux["brave"], home / ".config/BraveSoftware/Brave-Browser/NativeMessagingHosts")
        self.assertEqual(mac["brave"], home / "Library/Application Support/BraveSoftware/Brave-Browser/NativeMessagingHosts")

    def test_register_and_remove_brave_manifest_on_linux_and_macos(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "chrome_extension_id", return_value="abc123"):
            home = Path(temp)
            for system, directory in (
                ("linux", home / ".config/BraveSoftware/Brave-Browser/NativeMessagingHosts"),
                ("darwin", home / "Library/Application Support/BraveSoftware/Brave-Browser/NativeMessagingHosts"),
            ):
                target = install.register_browser("brave", "/tmp/pegai_host.sh", system, home)
                self.assertEqual(target, directory / "br.pegai.host.json")
                self.assertTrue(target.is_file())
                self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["allowed_origins"], ["chrome-extension://abc123/"])
                install.unregister_browser("brave", system, home)
                self.assertFalse(target.exists())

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
    def test_windows_detection_checks_app_paths_in_both_registry_hives(self):
        registry = MagicMock()
        registry.HKEY_CURRENT_USER = object()
        registry.HKEY_LOCAL_MACHINE = object()
        def open_key(root, key_path):
            if root is registry.HKEY_LOCAL_MACHINE and key_path.endswith("\\chrome.exe"):
                return nullcontext("chrome-app-path")
            raise FileNotFoundError(key_path)

        registry.OpenKey.side_effect = open_key
        registry.QueryValueEx.return_value = (r"C:\Program Files\Google\Chrome\Application\chrome.exe", 1)

        def exists(path):
            return str(path) == r"C:\Program Files\Google\Chrome\Application\chrome.exe"

        with (
            patch.object(install.shutil, "which", return_value=None),
            patch.object(Path, "exists", exists),
        ):
            browsers = install.detected_browsers(
                "win32", winreg_module=registry, environ={}
            )
        self.assertIn("chrome", browsers)
        self.assertEqual(registry.OpenKey.call_args_list[0].args[0], registry.HKEY_CURRENT_USER)
        self.assertEqual(registry.OpenKey.call_args_list[1].args[0], registry.HKEY_LOCAL_MACHINE)

    def test_windows_detection_checks_program_files_localappdata_paths(self):
        registry = MagicMock()
        registry.HKEY_CURRENT_USER = object()
        registry.HKEY_LOCAL_MACHINE = object()
        registry.OpenKey.side_effect = FileNotFoundError()
        expected = Path(r"C:\Users\User\AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe")

        def exists(path):
            normalize = lambda value: str(value).replace("\\", "/")
            return normalize(path) == normalize(expected)

        env = {
            "ProgramFiles": r"C:\Program Files",
            "ProgramFiles(x86)": r"C:\Program Files (x86)",
            "LOCALAPPDATA": r"C:\Users\User\AppData\Local",
        }
        with (
            patch.object(install.shutil, "which", return_value=None),
            patch.object(Path, "exists", exists),
        ):
            browsers = install.detected_browsers("win32", winreg_module=registry, environ=env)
        self.assertIn("brave", browsers)

    def test_windows_chrome_and_firefox_use_distinct_manifests(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "chrome_extension_id", return_value="abc123"):
            home = Path(temp)
            registry = MockWindowsRegistry([])
            install.register_browser("chrome", "/tmp/pegai_host.bat", "win32", home, registry)
            install.register_browser("firefox", "/tmp/pegai_host.bat", "win32", home, registry)
            chrome_manifest = install.windows_manifest_directory(home) / "chrome" / f"{install.HOST_NAME}.json"
            firefox_manifest = install.windows_manifest_directory(home) / "firefox" / f"{install.HOST_NAME}.json"
            self.assertNotEqual(chrome_manifest, firefox_manifest)
            self.assertEqual(json.loads(chrome_manifest.read_text(encoding="utf-8"))["allowed_origins"], ["chrome-extension://abc123/"])
            self.assertEqual(json.loads(firefox_manifest.read_text(encoding="utf-8"))["allowed_extensions"], [install.FIREFOX_ID])
            self.assertEqual(
                registry.values[install.WINDOWS_REGISTRY["chrome"] + "\\" + install.HOST_NAME],
                str(chrome_manifest.resolve()),
            )
            self.assertEqual(
                registry.values[install.WINDOWS_REGISTRY["firefox"] + "\\" + install.HOST_NAME],
                str(firefox_manifest.resolve()),
            )

    def test_uninstall_brave_preserves_chrome_manifest(self):
        browsers = ["chrome", "brave"]
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "chrome_extension_id", return_value="abc123"):
            home = Path(temp)
            registry = MockWindowsRegistry([])
            for browser in browsers:
                install.register_browser(browser, "/tmp/pegai_host.bat", "win32", home, registry)
            chrome_manifest = install.windows_manifest_directory(home) / "chrome" / f"{install.HOST_NAME}.json"
            brave_manifest = install.windows_manifest_directory(home) / "brave" / f"{install.HOST_NAME}.json"
            with patch.object(install, "_registry_module", return_value=registry):
                install.uninstall(["brave"], "win32", home)
            self.assertTrue(chrome_manifest.is_file())
            self.assertFalse(brave_manifest.exists())
            self.assertIn(install.WINDOWS_REGISTRY["chrome"] + "\\" + install.HOST_NAME, registry.keys)

    def test_uninstall_all_browsers_removes_all_windows_manifests(self):
        browsers = ["chrome", "chromium", "edge", "brave", "firefox"]
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "chrome_extension_id", return_value="abc123"):
            home = Path(temp)
            registry = MockWindowsRegistry([])
            for browser in browsers:
                install.register_browser(browser, "/tmp/pegai_host.bat", "win32", home, registry)
            manifests = [
                install.windows_manifest_directory(home) / browser / f"{install.HOST_NAME}.json"
                for browser in browsers
            ]
            with patch.object(install, "_registry_module", return_value=registry):
                install.uninstall(browsers, "win32", home)
            self.assertEqual(registry.keys, set())
            self.assertTrue(all(not manifest.exists() for manifest in manifests))

    def test_second_windows_uninstall_does_not_raise(self):
        browsers = ["chrome", "chromium", "edge", "brave", "firefox"]
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            registry = MockWindowsRegistry([])
            with patch.object(install, "_registry_module", return_value=registry):
                install.uninstall(browsers, "win32", home)
                install.uninstall(browsers, "win32", home)

    def test_linux_uninstall_with_empty_temp_directory_does_not_raise(self):
        browsers = ["chrome", "chromium", "edge", "brave", "firefox"]
        with tempfile.TemporaryDirectory() as temp:
            install.uninstall(browsers, "linux", Path(temp))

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
        with tempfile.TemporaryDirectory() as temp:
            install.unregister_windows("firefox", registry, Path(temp))
        self.assertEqual(registry.DeleteKey.call_args.args[1], r"Software\Mozilla\NativeMessagingHosts\br.pegai.host")

    def test_register_and_remove_brave_with_mocked_windows_paths(self):
        registry = MagicMock()
        registry.HKEY_CURRENT_USER = object()
        registry.KEY_WRITE = 1
        registry.REG_SZ = 1
        with tempfile.TemporaryDirectory() as temp, patch.object(install, "chrome_extension_id", return_value="abc123"):
            home = Path(temp)
            install.register_browser("brave", "/tmp/pegai_host.bat", "win32", home, registry)
            manifest = home / "AppData/Local/Pegaí/brave/br.pegai.host.json"
            self.assertTrue(manifest.is_file())
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["allowed_origins"], ["chrome-extension://abc123/"])
            self.assertEqual(
                registry.CreateKeyEx.call_args.args[1],
                r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\br.pegai.host",
            )
            install.unregister_browser("brave", "win32", home, registry)
            self.assertFalse(manifest.exists())
            self.assertEqual(
                registry.DeleteKey.call_args.args[1],
                r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\br.pegai.host",
            )


if __name__ == "__main__":
    unittest.main()
