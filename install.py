#!/usr/bin/env python3
"""Instala o host Native Messaging e prepara a extensão Pegaí."""

import argparse
import importlib.util
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
from pathlib import Path

from pegai import INSTALL_PACKAGES, REQUIRED_DISTRIBUTIONS, _dependencies_installed, _python_is_supported
from pegai_core import pasta_downloads_padrao

ROOT = Path(__file__).resolve().parent
HOST_DIR = ROOT / "host"
HOST_NAME = "br.pegai.host"
FIREFOX_ID = "pegai@kassio8.local"


def venv_dir():
    return ROOT / ".venv"


def venv_python(directory=None):
    directory = Path(directory or venv_dir())
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def ensure_venv():
    if sys.version_info < (3, 11):
        raise RuntimeError("Este instalador requer Python 3.11 ou superior.")
    directory = venv_dir()
    python = venv_python(directory)
    if not os.path.lexists(directory):
        print("Criando ambiente virtual...")
        subprocess.check_call([sys.executable, "-m", "venv", str(directory)])
    elif not python.is_file() or not _python_is_supported(python):
        raise RuntimeError(
            f"O ambiente em '{directory}' precisa de um Python 3.11+ funcional. "
            "Renomeie .venv para um nome livre, como .venv.backup, e execute novamente."
        )
    if not _dependencies_installed(python):
        print("Instalando dependências do projeto...")
        subprocess.check_call([str(python), "-m", "pip", "install", *INSTALL_PACKAGES])
    if not verify_venv_dependencies(python):
        raise RuntimeError(
            f"Dependências não funcionam na venv '{python}'. "
            "yt-dlp não pôde ser importado. Execute novamente install.py."
        )
    return python


def verify_venv_dependencies(python):
    """Confirma import yt_dlp usando exatamente Python da venv."""
    result = subprocess.run(
        [str(python), "-c", "import yt_dlp"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        check=False,
    )
    return result.returncode == 0


def wrapper_path():
    return HOST_DIR / ("pegai_host.bat" if os.name == "nt" else "pegai_host.sh")


def write_wrapper(python=None):
    # Preserve .venv/bin/python. Venv Python is often a symlink; resolve() escapes venv.
    python = Path(python or venv_python()).absolute()
    host_script = (HOST_DIR / "pegai_host.py").resolve()
    wrapper = wrapper_path()
    if os.name == "nt":
        content = f'@echo off\n"{python}" "{host_script}" %*\n'
    else:
        content = f'#!/bin/sh\nexec "{python}" "{host_script}" "$@"\n'
    wrapper.write_text(content, encoding="utf-8", newline="\n")
    if os.name != "nt":
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return wrapper


def chrome_extension_id():
    value = (ROOT / "extension" / "EXTENSION_ID.txt").read_text(encoding="utf-8").strip()
    if not value:
        raise RuntimeError("extension/EXTENSION_ID.txt está vazio.")
    return value


def host_manifest(browser, wrapper):
    manifest = {"name": HOST_NAME, "description": "Host Native Messaging do Pegaí", "path": str(Path(wrapper).resolve()), "type": "stdio"}
    if browser == "firefox":
        manifest["allowed_extensions"] = [FIREFOX_ID]
    else:
        manifest["allowed_origins"] = [f"chrome-extension://{chrome_extension_id()}/"]
    return manifest


def manifest_file(directory, browser, wrapper):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{HOST_NAME}.json"
    destination.write_text(json.dumps(host_manifest(browser, wrapper), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destination


def _darwin_dirs(home):
    root = Path(home) / "Library" / "Application Support"
    return {
        "chrome": root / "Google" / "Chrome" / "NativeMessagingHosts",
        "chromium": root / "Chromium" / "NativeMessagingHosts",
        "edge": root / "Microsoft Edge" / "NativeMessagingHosts",
        "brave": root / "BraveSoftware" / "Brave-Browser" / "NativeMessagingHosts",
        "firefox": root / "Mozilla" / "NativeMessagingHosts",
    }


def _linux_dirs(home):
    root = Path(home) / ".config"
    return {
        "chrome": root / "google-chrome" / "NativeMessagingHosts",
        "chromium": root / "chromium" / "NativeMessagingHosts",
        "edge": root / "microsoft-edge" / "NativeMessagingHosts",
        "brave": root / "BraveSoftware" / "Brave-Browser" / "NativeMessagingHosts",
        "firefox": Path(home) / ".mozilla" / "native-messaging-hosts",
    }


def manifest_directories(system=None, home=None):
    system = system or sys.platform
    home = home or Path.home()
    if system.startswith("win"):
        return {}
    if system == "darwin":
        return _darwin_dirs(home)
    return _linux_dirs(home)


WINDOWS_REGISTRY = {
    "chrome": r"Software\Google\Chrome\NativeMessagingHosts",
    "chromium": r"Software\Chromium\NativeMessagingHosts",
    "edge": r"Software\Microsoft\Edge\NativeMessagingHosts",
    "brave": r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
    "firefox": r"Software\Mozilla\NativeMessagingHosts",
}


def detected_browsers(system=None, home=None, winreg_module=None, environ=None):
    system = system or sys.platform
    home = home or Path.home()
    if system.startswith("win"):
        executables = {"chrome": ("chrome.exe",), "chromium": ("chromium.exe",), "edge": ("msedge.exe",), "brave": ("brave.exe",), "firefox": ("firefox.exe",)}
    elif system == "darwin":
        executables = {"chrome": ("Google Chrome",), "chromium": ("Chromium",), "edge": ("Microsoft Edge",), "brave": ("Brave Browser",), "firefox": ("Firefox",)}
    else:
        executables = {"chrome": ("google-chrome", "google-chrome-stable"), "chromium": ("chromium", "chromium-browser"), "edge": ("microsoft-edge",), "brave": ("brave-browser",), "firefox": ("firefox",)}
    if system.startswith("win"):
        registry = winreg_module or _registry_module()
        roots = (registry.HKEY_CURRENT_USER, registry.HKEY_LOCAL_MACHINE)
        env = environ if environ is not None else os.environ
        program_dirs = [Path(value) for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if (value := env.get(key))]
        app_paths_key = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
        standard_paths = {
            "chrome": (Path("Google/Chrome/Application/chrome.exe"),),
            "chromium": (Path("Chromium/Application/chromium.exe"), Path("Chromium/Application/chrome.exe")),
            "edge": (Path("Microsoft/Edge/Application/msedge.exe"),),
            "brave": (Path("BraveSoftware/Brave-Browser/Application/brave.exe"),),
            "firefox": (Path("Mozilla Firefox/firefox.exe"),),
        }

        def found_in_registry(commands):
            for command in commands:
                key_path = app_paths_key + "\\" + command
                for root in roots:
                    try:
                        with registry.OpenKey(root, key_path) as key:
                            executable, _ = registry.QueryValueEx(key, None)
                        if Path(executable.strip('"')).exists():
                            return True
                    except (OSError, FileNotFoundError, ValueError, TypeError):
                        continue
            return False

        def found_in_standard_dirs(browser):
            return any((directory / relative).exists() for directory in program_dirs for relative in standard_paths[browser])

        return [
            name for name, commands in executables.items()
            if any(shutil.which(command) for command in commands)
            or found_in_registry(commands)
            or found_in_standard_dirs(name)
        ]
    dirs = manifest_directories(system, home)
    return [name for name, directory in dirs.items() if directory.parent.exists() or any(shutil.which(command) for command in executables[name])]


def selected_browsers(force_chrome=False, force_firefox=False, system=None, home=None,
                      force_brave=False, force_chromium=False, force_edge=False):
    forced = {
        "chrome": force_chrome,
        "chromium": force_chromium,
        "edge": force_edge,
        "brave": force_brave,
        "firefox": force_firefox,
    }
    if any(forced.values()):
        return [browser for browser, selected in forced.items() if selected]
    detected = detected_browsers(system, home)
    return detected


def _registry_module():
    import winreg
    return winreg


def register_windows(browser, manifest_path, winreg_module=None):
    winreg = winreg_module or _registry_module()
    key_path = WINDOWS_REGISTRY[browser] + "\\" + HOST_NAME
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, str(Path(manifest_path).resolve()))


def unregister_windows(browser, winreg_module=None, home=None):
    winreg = winreg_module or _registry_module()
    key_path = WINDOWS_REGISTRY[browser] + "\\" + HOST_NAME
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
    except FileNotFoundError:
        pass
    (windows_manifest_directory(home) / browser / f"{HOST_NAME}.json").unlink(missing_ok=True)


def windows_manifest_directory(home=None):
    return Path(home or Path.home()) / "AppData" / "Local" / "Pegaí"


def register_browser(browser, wrapper, system=None, home=None, winreg_module=None):
    system = system or sys.platform
    if system.startswith("win"):
        register_windows(
            browser,
            manifest_file(windows_manifest_directory(home) / browser, browser, wrapper),
            winreg_module,
        )
        return None
    directories = manifest_directories(system, home)
    return manifest_file(directories[browser], browser, wrapper)


def unregister_browser(browser, system=None, home=None, winreg_module=None):
    system = system or sys.platform
    if system.startswith("win"):
        unregister_windows(browser, winreg_module, home)
        return
    target = manifest_directories(system, home)[browser] / f"{HOST_NAME}.json"
    target.unlink(missing_ok=True)


def smoke_test(wrapper):
    request = json.dumps({"id": "install-smoke", "action": "ping"}, separators=(",", ":")).encode("utf-8")
    command = [str(wrapper)]
    if os.name == "nt":
        command = ["cmd", "/c", str(wrapper)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        process.stdin.write(struct.pack("=I", len(request)) + request)
        process.stdin.close()
        header = process.stdout.read(4)
        if len(header) != 4:
            raise RuntimeError("Host não respondeu ao teste de fumaça.")
        size = struct.unpack("=I", header)[0]
        response = json.loads(process.stdout.read(size).decode("utf-8"))
        if response.get("id") != "install-smoke" or not response.get("ok"):
            raise RuntimeError(f"Resposta inválida do host: {response}")
        return response
    finally:
        process.terminate()
        process.wait(timeout=5)


def create_config():
    target = HOST_DIR / "config.json"
    if not target.exists():
        target.write_text(json.dumps({"download_dir": pasta_downloads_padrao()}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def print_instructions(browsers):
    has_dist = (ROOT / "dist").is_dir()
    chrome_directory = str((ROOT / "dist" / "chrome").resolve()) if has_dist else "a pasta extraída do zip do Chrome"
    firefox_manifest = (
        str((ROOT / "dist" / "firefox" / "manifest.json").resolve())
        if has_dist
        else "o manifest.json da pasta extraída do zip do Firefox"
    )
    print("\nExtensão instalada no host.")
    if "chrome" in browsers:
        print(f"Chrome: chrome://extensions → Modo do desenvolvedor → Carregar sem compactação → {chrome_directory}")
    if "firefox" in browsers:
        print(f"Firefox: about:debugging#/runtime/this-firefox → Carregar extensão temporária → {firefox_manifest}")
    if "brave" in browsers:
        print(f"Brave: brave://extensions → Modo do desenvolvedor → Carregar sem compactação → {chrome_directory}")


def ensure_extension_dist():
    """Build extension folders for a repository clone, not for release zips."""
    build_file = ROOT / "build.py"
    extension_dir = ROOT / "extension"
    chrome_dir = ROOT / "dist" / "chrome"
    if build_file.is_file() and extension_dir.is_dir() and not chrome_dir.is_dir():
        spec = importlib.util.spec_from_file_location("_pegai_build", build_file)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Não foi possível carregar {build_file}.")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        builder.build_extension_dirs()


def uninstall(browsers, system=None, home=None):
    for browser in browsers:
        unregister_browser(browser, system, home)
    print("Manifests Native Messaging removidos. .venv e downloads foram preservados.")


def install(args):
    python = ensure_venv()
    wrapper = write_wrapper(python)
    create_config()
    browsers = selected_browsers(
        args.chrome, args.firefox, force_brave=getattr(args, "brave", False),
        force_chromium=getattr(args, "chromium", False), force_edge=getattr(args, "edge", False),
    )
    if not browsers:
        print("Nenhum navegador compatível detectado. Use uma flag --chrome, --chromium, --edge, --brave ou --firefox para forçar.")
        return
    print("Testando comunicação com o host...")
    smoke_test(wrapper)
    for browser in browsers:
        target = register_browser(browser, wrapper)
        print(f"Manifesto registrado: {browser}" + (f" ({target})" if target else ""))
    try:
        ensure_extension_dist()
    except Exception as error:
        print(
            "O host foi registrado, mas o dist não foi gerado. "
            f"Execute `python build.py` e tente novamente. Detalhe: {error}"
        )
        return 1
    print_instructions(browsers)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Instala o host Native Messaging do Pegaí.")
    parser.add_argument("--chrome", action="store_true", help="força instalação para Chrome")
    parser.add_argument("--chromium", action="store_true", help="força instalação para Chromium")
    parser.add_argument("--edge", action="store_true", help="força instalação para Microsoft Edge")
    parser.add_argument("--brave", action="store_true", help="força instalação para Brave")
    parser.add_argument("--firefox", action="store_true", help="força instalação para Firefox")
    parser.add_argument("--uninstall", action="store_true", help="remove manifests e chaves do host")
    args = parser.parse_args(argv)
    if args.uninstall:
        browsers = ["chrome", "chromium", "edge", "brave", "firefox"]
        browser_flags = {
            "chrome": args.chrome,
            "chromium": args.chromium,
            "edge": args.edge,
            "brave": args.brave,
            "firefox": args.firefox,
        }
        selected = [browser for browser in browsers if browser_flags[browser]]
        uninstall(selected or browsers)
        return 0
    return install(args)


if __name__ == "__main__":
    raise SystemExit(main())
