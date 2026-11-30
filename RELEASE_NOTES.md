# Pegaí v0.1.2

## O que funciona

- Baixa vídeos na melhor qualidade disponível ou em uma qualidade escolhida.
- Oferece os perfis **Compatível (MP4/H.264)** e **Máxima qualidade (pode vir WebM/AV1)**. Acima de 1080p, H.264 pode não existir.
- Baixa áudio em MP3 a 192 kbps.
- Permite escolher entre baixar só o vídeo aberto ou a playlist inteira.
- Em Mixes do YouTube (`list=RD...`), pode ler a fila carregada na página. Se a leitura falhar ou estiver vazia, usa yt-dlp e avisa que a ordem pode diferir.
- Permite cancelar o download. Há um download por vez; fechar o popup não cancela a tarefa.

## Novidades

- Um ZIP único reúne instalador, host, CLI, extensões, arquivos necessários e documentação.
- A instalação foi simplificada: extraia o pacote e execute `python3 install.py`.
- A v0.1.1 tinha pacotes separados.

## Requisitos

- Python 3.11 ou superior (o instalador verifica a versão) e um terminal.
- Conexão com a internet; a primeira instalação baixa cerca de 120 MB de dependências.
- Chrome, Brave ou Firefox.
- O instalador instala yt-dlp e FFmpeg automaticamente; não é preciso instalá-los à mão.
- No Ubuntu/Debian, se a criação da venv falhar por falta do módulo `venv` ou do `ensurepip`, instale `python3-venv`.

## Instalação

1. Na [página de releases](https://github.com/kassio8/pegai/releases), baixe `pegai-v0.1.2.zip`.
2. Extraia o arquivo numa pasta permanente. A extração cria uma pasta `pegai-v0.1.2/`.
3. Abra um terminal nessa pasta e execute:

   ```bash
   python3 install.py
   ```

   Sem flags, o instalador detecta os navegadores disponíveis. Se quiser escolher um navegador, as flags opcionais são:

   ```bash
   python3 install.py --chrome
   python3 install.py --brave
   python3 install.py --firefox
   ```

   No Windows, use `py` no lugar de `python3` (não testado).

4. Carregue a extensão no navegador:

   - **Chrome:** abra `chrome://extensions`, ative **Modo do desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
   - **Brave:** abra `brave://extensions`, ative **Modo do desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
   - **Firefox:** abra `about:debugging#/runtime/this-firefox`, clique em **Carregar extensão temporária** e selecione `dist/firefox/manifest.json`. A extensão temporária sem assinatura some ao reiniciar o navegador.

## Atualizando de versão anterior

1. Extraia a nova versão em uma pasta nova, sem substituir a pasta antiga.
2. Abra um terminal nessa nova pasta e execute `python3 install.py`.
3. Remova a extensão antiga pela página do navegador e carregue a nova usando os caminhos `dist/chrome` ou `dist/firefox/manifest.json` acima. As versões têm o mesmo ID.
4. Depois de carregar a nova extensão, a pasta antiga pode ser apagada.

Se mover a pasta extraída, rode `install.py` de novo e recarregue a extensão no navegador. O wrapper do host usa o caminho absoluto da pasta.

## Desinstalar

Na pasta extraída do zip, execute:

```bash
python3 install.py --uninstall
```

No Windows, use `py` (não testado). Depois, remova a extensão pela página de extensões do navegador. A desinstalação do host preserva `.venv` e os downloads.

## Verificar o download

Na pasta que contém o ZIP e `SHA256SUMS`, execute:

```bash
sha256sum -c SHA256SUMS
```

## Limitações conhecidas

- **Testado em:** Linux (Ubuntu, pacotes `.deb`) com Chrome, Firefox e Brave, nas funções vídeo, MP3, playlist, Mix e cancelamento. Windows e macOS foram cobertos apenas por testes com caminhos simulados, sem teste manual.
- Snap, Flatpak e Edge não testados.
- O Firefox usa extensão temporária sem assinatura, que some ao reiniciar o navegador.
- A extensão não é distribuída em lojas.

## Uso

Uso pessoal. O usuário responde pelo respeito aos termos do YouTube e aos direitos autorais.
