import hashlib
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from build import build, build_extension_dirs


class BuildArchiveTests(unittest.TestCase):
    def test_extension_dirs_only_does_not_create_archive_or_checksums(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "dist"
            chrome, firefox = build_extension_dirs(output_dir)

            self.assertTrue((chrome / "manifest.json").is_file())
            self.assertTrue((firefox / "manifest.json").is_file())
            self.assertEqual(list(output_dir.glob("*.zip")), [])
            self.assertFalse((output_dir / "SHA256SUMS").exists())

    def test_single_zip_is_complete_clean_and_deterministic(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            archives = []
            for output_dir in (base / "first", base / "second"):
                with redirect_stdout(StringIO()):
                    archives.append(build(output_dir))

            digests = [hashlib.sha256(archive.read_bytes()).hexdigest() for archive in archives]
            self.assertEqual(digests[0], digests[1])
            for archive, digest in zip(archives, digests):
                sums = (archive.parent / "SHA256SUMS").read_text(encoding="utf-8")
                self.assertEqual(sums, f"{digest}  {archive.name}\n")

            chrome_source = json.loads(Path("extension/manifest.chrome.json").read_text(encoding="utf-8"))
            firefox_source = json.loads(Path("extension/manifest.firefox.json").read_text(encoding="utf-8"))
            package_root = f"pegai-v{chrome_source['version']}"
            self.assertEqual(chrome_source["version"], firefox_source["version"])
            self.assertEqual(archives[0].name, f"{package_root}.zip")

            with zipfile.ZipFile(archives[0]) as package:
                names = package.namelist()
                roots = {Path(name).parts[0] for name in names}
                self.assertEqual(roots, {package_root})

                required = {
                    f"{package_root}/install.py",
                    f"{package_root}/pegai.py",
                    f"{package_root}/pegai_core.py",
                    f"{package_root}/host/pegai_host.py",
                    f"{package_root}/extension/EXTENSION_ID.txt",
                    f"{package_root}/dist/chrome/manifest.json",
                    f"{package_root}/dist/firefox/manifest.json",
                    f"{package_root}/README.md",
                    f"{package_root}/LICENSE",
                    f"{package_root}/assets/banner-Pegai.svg",
                }
                self.assertTrue(required.issubset(names))

                chrome_manifest = json.loads(package.read(f"{package_root}/dist/chrome/manifest.json"))
                firefox_manifest = json.loads(package.read(f"{package_root}/dist/firefox/manifest.json"))
                self.assertIn("key", chrome_manifest)
                self.assertEqual(chrome_manifest["version"], firefox_manifest["version"])
                self.assertEqual(chrome_manifest["version"], chrome_source["version"])

                banned_suffixes = {".pem", ".key", ".crx"}
                for name in names:
                    path = Path(name)
                    self.assertNotIn(path.suffix.casefold(), banned_suffixes, name)
                    self.assertNotIn(".venv", path.parts, name)
                    self.assertNotIn("__pycache__", path.parts, name)
                    self.assertNotIn(".git", path.parts, name)
                    self.assertNotIn("tests", path.parts, name)
                    self.assertNotIn("downloads", tuple(part.casefold() for part in path.parts), name)


if __name__ == "__main__":
    unittest.main()
