#!/usr/bin/env python3
"""Interface de terminal do Pegaí."""

import os
import subprocess
import sys
from pathlib import Path

import pegai_core as core

INSTALL_PACKAGES = ("yt-dlp[default,deno]", "imageio-ffmpeg")
REQUIRED_DISTRIBUTIONS = ("yt-dlp", "yt-dlp-ejs", "deno", "imageio-ffmpeg")
NOME_ARQUIVO = core.NOME_ARQUIVO


def _venv_dir():
    return Path(__file__).resolve().parent / ".venv"


def _venv_python(venv_dir):
    return venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _python_is_supported(python):
    try:
        result = subprocess.run([str(python), "-c", "import sys; raise SystemExit(sys.version_info < (3, 11) or sys.prefix == sys.base_prefix)"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except OSError:
        return False
    return result.returncode == 0


def _dependencies_installed(python):
    check = "import importlib.metadata as m; " f"[m.version(name) for name in {REQUIRED_DISTRIBUTIONS!r}]"
    result = subprocess.run([str(python), "-c", check], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return result.returncode == 0


def instalar_ytdlp():
    if sys.version_info < (3, 11):
        raise RuntimeError("Este programa requer Python 3.11 ou superior.")
    if sys.prefix != sys.base_prefix:
        if not _dependencies_installed(sys.executable):
            print("Instalando dependências no ambiente virtual...", flush=True)
            subprocess.check_call([sys.executable, "-m", "pip", "install", *INSTALL_PACKAGES])
        return
    venv_dir = _venv_dir()
    venv_python = _venv_python(venv_dir)
    if not os.path.lexists(venv_dir):
        print("Criando ambiente virtual...", flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", str(venv_dir)])
    elif not venv_python.is_file() or not _python_is_supported(venv_python):
        raise RuntimeError(f"O ambiente em '{venv_dir}' precisa de um Python 3.11+ funcional. Renomeie .venv para um nome livre, como .venv.backup, e execute novamente.")
    if not _dependencies_installed(venv_python):
        print("Instalando dependências do projeto...", flush=True)
        subprocess.check_call([str(venv_python), "-m", "pip", "install", *INSTALL_PACKAGES])
    print("Iniciando na venv do projeto...\n", flush=True)
    os.execv(str(venv_python), [str(venv_python), *sys.argv])


# Aliases preservam a API usada pela CLI e pelos consumidores antigos.
pasta_downloads_padrao = core.pasta_downloads_padrao
obter_caminho_ffmpeg = core.obter_caminho_ffmpeg
ffmpeg_instalado = core.ffmpeg_instalado
_ler_playlist = core._ler_playlist
_nome_pasta_playlist = core._nome_pasta_playlist
_orientacao_destino = core._orientacao_destino


def listar_qualidades(url):
    dados = core.listar_qualidades(url)
    duracao = dados["duration"]
    print(f"\n📹 Título: {dados['title']}")
    print("⏱  Duração indisponível" if duracao is None else f"⏱  Duração: {int(duracao) // 60}min {int(duracao) % 60}s")
    print(f"👤 Canal: {dados['uploader']}\n")
    return {item["description"]: item["format_id"] for item in dados["qualities"]}, dados["title"]


def _url_playlist(url):
    if core.detectar_tipo_url(url) == "video_playlist":
        while True:
            escolha = input("1. Só este vídeo (Enter)\n2. Playlist inteira\nEscolha: ").strip()
            if escolha in ("", "1"):
                return None
            if escolha == "2":
                break
            print("Escolha 1 ou 2.")
    return core.url_playlist_canonica(url)


def _baixar_faixas(ydl, playlist, pasta):
    def on_item(item):
        print(f"\n{item['index']}/{item['total']} — {item['title']}", flush=True)
    resumo = core._baixar_faixas(ydl, playlist, pasta, on_item=on_item)
    print(f"\nPlaylist: {resumo['saved']} de {resumo['total']} na pasta '{pasta}'. Falhas: {len(resumo['failures'])}.")
    if resumo["pending"]:
        print(f"Itens pendentes: {resumo['pending']}.")
    for falha in resumo["failures"]:
        print(f"  {falha}")


def _on_playlist_done(pasta):
    def mostrar(resumo):
        print(f"\nPlaylist: {resumo['saved']} de {resumo['total']} na pasta '{pasta}'. Falhas: {len(resumo['failures'])}.")
        if resumo["pending"]:
            print(f"Itens pendentes: {resumo['pending']}.")
        for falha in resumo["failures"]:
            print(f"  {falha}")
    return mostrar


def _download_with_legacy_patch(func, *args, **kwargs):
    original = core.obter_caminho_ffmpeg
    core.obter_caminho_ffmpeg = obter_caminho_ffmpeg
    try:
        return func(*args, **kwargs)
    finally:
        core.obter_caminho_ffmpeg = original


def baixar_video(url, qualidade="bestvideo*+bestaudio/best", pasta="downloads", *, playlist=None, perfil="compativel"):
    callbacks = {"on_progress": progresso_hook}
    if playlist is not None:
        callbacks.update(on_item=lambda item: print(f"\n{item['index']}/{item['total']} — {item['title']}", flush=True),
                         on_done=_on_playlist_done(pasta))
    return _download_with_legacy_patch(core.baixar_video, url, qualidade=qualidade, pasta=pasta, playlist=playlist, perfil=perfil, **callbacks)


def baixar_audio(url, pasta="downloads", *, playlist=None):
    callbacks = {"on_progress": progresso_hook}
    if playlist is not None:
        callbacks.update(on_item=lambda item: print(f"\n{item['index']}/{item['total']} — {item['title']}", flush=True),
                         on_done=_on_playlist_done(pasta))
    return _download_with_legacy_patch(core.baixar_audio, url, pasta=pasta, playlist=playlist, **callbacks)


def progresso_hook(d):
    if d["status"] == "downloading":
        print(f"\r⬇️  Baixando: {d.get('_percent_str', 'N/A').strip()} | Velocidade: {d.get('_speed_str', 'N/A').strip()} | ETA: {d.get('_eta_str', 'N/A').strip()}   ", end="")
    elif d["status"] == "finished":
        print("\n✅ Download concluído! Processando arquivo...")


def _perguntar_perfil():
    while True:
        escolha = input("Perfil de vídeo: 1. Compatível (MP4/H.264, Enter)  2. Máxima qualidade: ").strip()
        if escolha in ("", "1"):
            return "compativel"
        if escolha == "2":
            return "maxima"
        print("Escolha 1 ou 2.")


def menu():
    print("=" * 50)
    print("   🎬 PEGAÍ — BAIXADOR DO YOUTUBE")
    print("=" * 50)
    url = input("\nCole a URL do vídeo ou da playlist: ").strip()
    if not url:
        print("❌ URL inválida.")
        return
    try:
        url_playlist = _url_playlist(url)
        print("\nO que deseja baixar?\n  1. Vídeo (melhor qualidade)\n  2. Vídeo (escolher qualidade)\n  3. Somente áudio (MP3)")
        opcao = input("\nEscolha (1/2/3): ").strip()
        if opcao not in ("1", "2", "3"):
            print("❌ Opção inválida.")
            return
        pasta_padrao = Path(pasta_downloads_padrao())
        playlist = None
        if url_playlist:
            print("Consultando playlist...")
            playlist = _ler_playlist(url_playlist)
            pasta_padrao /= _nome_pasta_playlist(playlist)
        destino = input(f"Pasta de destino (Enter para '{pasta_padrao}'): ").strip()
        pasta = os.path.expanduser(destino or str(pasta_padrao))
        perfil = _perguntar_perfil() if opcao in ("1", "2") else "compativel"
        if opcao == "1":
            baixar_video(url, pasta=pasta, playlist=playlist, perfil=perfil)
        elif opcao == "2" and playlist is not None:
            while True:
                try:
                    altura = int(input("Resolução máxima da playlist em pixels (ex.: 720 ou 1080): ").strip())
                except ValueError:
                    altura = 0
                if altura > 0:
                    break
                print("Digite uma altura válida, como 720.")
            baixar_video(url, qualidade=f"bestvideo*[height<={altura}]+bestaudio/best[height<={altura}]", pasta=pasta, playlist=playlist, perfil=perfil)
        elif opcao == "2":
            print("\n🔍 Listando qualidades disponíveis...")
            qualidades, _ = listar_qualidades(url)
            if not qualidades:
                print("Nenhuma qualidade encontrada. Baixando na melhor disponível...")
                baixar_video(url, pasta=pasta, perfil=perfil)
            else:
                print("Qualidades disponíveis:")
                opcoes = list(qualidades)
                for i, qualidade in enumerate(opcoes, 1):
                    print(f"  {i}. {qualidade}")
                while True:
                    try:
                        numero = int(input("\nEscolha o número da qualidade: ").strip())
                    except ValueError:
                        numero = 0
                    if 1 <= numero <= len(opcoes):
                        break
                    print(f"Opção inválida. Digite um número de 1 a {len(opcoes)}.")
                baixar_video(url, qualidade=qualidades[opcoes[numero - 1]], pasta=pasta, perfil=perfil)
        else:
            print("\n🎵 Baixando áudio em MP3...")
            if not ffmpeg_instalado():
                print("❌ FFmpeg não encontrado. Reinstale as dependências ou instale FFmpeg no sistema.")
                return
            baixar_audio(url, pasta=pasta, playlist=playlist)
        if playlist is None:
            print(f"\n✅ Arquivo salvo na pasta: '{pasta}'")
    except Exception as erro:
        print(f"\n❌ Erro: {erro}")
        if (orientacao := _orientacao_destino(erro)):
            print(orientacao)


if __name__ == "__main__":
    try:
        instalar_ytdlp()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as erro:
        print(f"❌ Não foi possível preparar o ambiente: {erro}")
        raise SystemExit(1) from erro
    while True:
        menu()
        if input("\nDeseja fazer outro download? (s/n): ").strip().lower() not in ("s", "sim"):
            print("Saindo. Até logo!")
            break
