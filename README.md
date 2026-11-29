![Pegaí](assets/banner-Pegai.svg)

# Pegaí

Pegaí é uma extensão para Chrome, Firefox e Brave que baixa vídeos, playlists e MP3 do YouTube.

> **A extensão precisa do host local (`install.py`).** Ela se comunica com esse programa pelo Native Messaging; instale o host antes de carregar a extensão.

## O que faz

- Baixa vídeos na melhor qualidade disponível ou em uma qualidade escolhida.
- Oferece os perfis **Compatível (MP4/H.264)** e **Máxima qualidade (pode vir WebM/AV1)**. Acima de 1080p, H.264 pode não existir.
- Baixa áudio em MP3 a 192 kbps.
- Permite escolher entre baixar só o vídeo aberto ou a playlist inteira.
- Em Mixes do YouTube (`list=RD...`), pode ler a fila carregada na página. Se a leitura falhar ou estiver vazia, usa yt-dlp e avisa que a ordem pode diferir.
- Permite cancelar o download. Há um download por vez; fechar o popup não cancela a tarefa.

## Instalação

1. Baixe da release os arquivos `pegai-host-v0.1.1.zip`, `pegai-chrome-v0.1.1.zip` e, se for usar Firefox, `pegai-firefox-v0.1.1.zip`.
2. Extraia o ZIP do host em uma pasta permanente. Abra um terminal nessa pasta e instale o host para o navegador que vai usar:

   ```bash
   python3 install.py --chrome --brave --firefox
   ```

   Inclua somente as flags dos navegadores desejados. No Windows, use `py` no lugar de `python3` (não testado).

3. Extraia o ZIP da extensão em uma pasta permanente e carregue-a no navegador:

   - **Chrome:** abra `chrome://extensions`, ative **Modo desenvolvedor**, clique em **Carregar sem compactação** e selecione a pasta extraída do ZIP do Chrome.
   - **Brave:** abra `brave://extensions`, ative **Modo desenvolvedor**, clique em **Carregar sem compactação** e selecione a pasta extraída do ZIP do Chrome.
   - **Firefox:** abra `about:debugging#/runtime/this-firefox`, clique em **Carregar extensão temporária** e selecione o `manifest.json` da pasta extraída do ZIP do Firefox. A extensão temporária sem assinatura some ao reiniciar o navegador.

Se mover a pasta do host depois de instalá-lo, rode `install.py` novamente: o wrapper do Native Messaging guarda o caminho absoluto do host.

## Como usar

1. Abra um vídeo ou playlist do YouTube e clique no ícone do Pegaí.
2. Escolha **Vídeo** ou **MP3 (192 kbps)**.
3. Para vídeo, selecione **Melhor qualidade** ou uma das qualidades disponíveis e escolha o perfil compatível ou de máxima qualidade.
4. Para links com `list=`, escolha **Só este vídeo** ou **Playlist inteira**. Em playlists, selecione uma resolução máxima ou **Melhor disponível**.
5. Clique em **Baixar**. O popup apresenta um resumo do que será baixado.

Em um Mix, a fila exata contém as faixas já carregadas no painel da página, na ordem exibida; ela pode mudar ao recarregar a página. O popup mostra o andamento e permite cancelar. Se for fechado, o download continua em segundo plano. Vídeos privados ou indisponíveis são pulados; o resumo informa as falhas.

## Requisitos

- Python (testado com Python 3.12), conexão com a internet e permissão para instalar dependências e registrar o host.
- Chrome, Brave ou Firefox.
- yt-dlp, instalado pelo host; a primeira instalação baixa cerca de 120 MB.
- FFmpeg para converter áudio em MP3. O instalador prepara a versão portátil usada pelo projeto.

## Testado em

**Testado em:** Linux (Ubuntu) com Chrome, Brave (.deb; vídeo, MP3, playlist, Mix e cancelamento) e Firefox (.deb). Windows e macOS foram cobertos apenas por testes com caminhos simulados, sem teste manual.

## Limitações

- Snap, Flatpak e Edge não testados.
- O Firefox usa extensão temporária sem assinatura, que some ao reiniciar o navegador.
- A extensão não é distribuída em lojas.

## Desinstalar

Na pasta extraída do ZIP do host, execute:

```bash
python3 install.py --uninstall
```

No Windows, use `py` (não testado). Depois, remova a extensão pela página de extensões do navegador. A desinstalação do host preserva `.venv` e os downloads.

## Aviso de uso

Uso pessoal. O usuário responde pelo respeito aos termos do YouTube e aos direitos autorais.

## Licença

Criado por **kassio8**. [Licença MIT](LICENSE)

## Desenvolvimento

No clone do repositório, gere as extensões com `python3 build.py`. Para verificar o projeto, rode:

```bash
python3 -m unittest discover -v
node test_queue.js
```

## Uso pela linha de comando (CLI)

O projeto também mantém a interface de terminal para baixar vídeos, playlists e MP3. Na raiz do projeto, execute `python3 pegai.py` (Linux/macOS) ou `py pegai.py` (Windows; não testado).
