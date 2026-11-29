#!/usr/bin/env python3
"""Gera pacotes instaláveis da extensão Pegaí."""

import shutil
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "extension"
DIST = ROOT / "dist"


def build_browser(name, manifest_name):
    target = DIST / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(SOURCE, target)
    selected = target / manifest_name
    for manifest in (target / "manifest.chrome.json", target / "manifest.firefox.json"):
        if manifest != selected:
            manifest.unlink()
    selected.rename(target / "manifest.json")
    return target


def build():
    DIST.mkdir(exist_ok=True)
    build_browser("chrome", "manifest.chrome.json")
    firefox = build_browser("firefox", "manifest.firefox.json")
    manifest = json.loads((firefox / "manifest.json").read_text(encoding="utf-8"))
    archive = DIST / f"pegai-firefox-v{manifest['version']}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(firefox.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(firefox))
    print(f"Chrome: {DIST / 'chrome'}")
    print(f"Firefox: {DIST / 'firefox'}")
    print(f"Firefox ZIP: {archive}")


if __name__ == "__main__":
    build()
