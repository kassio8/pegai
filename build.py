#!/usr/bin/env python3
"""Gera as pastas das extensões e o pacote único instalável do Pegaí."""

import hashlib
import json
import shutil
import stat
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "extension"
DIST = ROOT / "dist"
FIXED_ZIP_TIME = (2020, 1, 1, 0, 0, 0)
IGNORED_NAMES = {".git", ".venv", "downloads", "__pycache__", "tests"}
FORBIDDEN_SUFFIXES = {".pem", ".key", ".crx"}


def _ignore_extension_files(_directory, names):
    ignored = set()
    for name in names:
        path = Path(name)
        if name.casefold() in IGNORED_NAMES or path.suffix.casefold() in FORBIDDEN_SUFFIXES:
            ignored.add(name)
        elif name.startswith("test_") or name.endswith(".pyc"):
            ignored.add(name)
    return ignored


def build_browser(output_dir, name, manifest_name):
    target = output_dir / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(SOURCE, target, ignore=_ignore_extension_files)
    selected = target / manifest_name
    for manifest in (target / "manifest.chrome.json", target / "manifest.firefox.json"):
        if manifest != selected:
            manifest.unlink()
    selected.rename(target / "manifest.json")
    return target


def _package_sources(output_dir):
    sources = {
        Path("install.py"): ROOT / "install.py",
        Path("pegai.py"): ROOT / "pegai.py",
        Path("pegai_core.py"): ROOT / "pegai_core.py",
        Path("host/__init__.py"): ROOT / "host" / "__init__.py",
        Path("host/pegai_host.py"): ROOT / "host" / "pegai_host.py",
        Path("extension/EXTENSION_ID.txt"): SOURCE / "EXTENSION_ID.txt",
        Path("README.md"): ROOT / "README.md",
        Path("LICENSE"): ROOT / "LICENSE",
        Path("assets/banner-Pegai.svg"): ROOT / "assets" / "banner-Pegai.svg",
    }
    for browser in ("chrome", "firefox"):
        browser_root = output_dir / browser
        for path in browser_root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(browser_root)
            if _is_packagable(relative):
                sources[Path("dist") / browser / relative] = path
    return sources


def _is_packagable(relative):
    return not any(part.casefold() in IGNORED_NAMES for part in relative.parts) and relative.suffix.casefold() not in FORBIDDEN_SUFFIXES


def _write_deterministic_zip(archive_path, package_name, sources):
    entries = [(f"{package_name}/", None)]
    entries.extend((f"{package_name}/{relative.as_posix()}", source) for relative, source in sources.items())
    entries.sort(key=lambda item: item[0])
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for archive_name, source in entries:
            info = zipfile.ZipInfo(archive_name, date_time=FIXED_ZIP_TIME)
            info.create_system = 3
            if source is None:
                info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
                data = b""
            else:
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                data = source.read_bytes()
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def build_extension_dirs(output_dir=None):
    """Gera apenas dist/chrome e dist/firefox, sem criar pacote ou checksum."""
    output_dir = Path(output_dir or DIST)
    output_dir.mkdir(parents=True, exist_ok=True)

    chrome = build_browser(output_dir, "chrome", "manifest.chrome.json")
    firefox = build_browser(output_dir, "firefox", "manifest.firefox.json")
    return chrome, firefox


def build(output_dir=None):
    output_dir = Path(output_dir or DIST)
    chrome, firefox = build_extension_dirs(output_dir)
    chrome_manifest = json.loads((chrome / "manifest.json").read_text(encoding="utf-8"))
    firefox_manifest = json.loads((firefox / "manifest.json").read_text(encoding="utf-8"))
    version = chrome_manifest["version"]
    if firefox_manifest["version"] != version:
        raise ValueError("Os manifests Chrome e Firefox têm versões diferentes.")

    for old_archive in output_dir.glob("pegai-*.zip"):
        old_archive.unlink()
    sums_file = output_dir / "SHA256SUMS"
    if sums_file.exists():
        sums_file.unlink()

    archive = output_dir / f"pegai-v{version}.zip"
    _write_deterministic_zip(archive, f"pegai-v{version}", _package_sources(output_dir))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    sums_file.write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
    print(f"Chrome: {chrome}")
    print(f"Firefox: {firefox}")
    print(f"Pacote: {archive}")
    return archive


if __name__ == "__main__":
    build()
