# Pegaí v0.1.1

## Novidades

- A versão da extensão agora aparece discretamente no rodapé do popup.
- O README foi reorganizado para priorizar a extensão e manter as instruções da CLI no final.

## O que funciona

- Extensões para Chrome, Brave e Firefox conectadas ao host Native Messaging em Python.
- Download de vídeos e playlists do YouTube, com escolha de qualidade.
- Extração de áudio em MP3 a 192 kbps.
- Leitura da fila carregada de Mix do YouTube; se a fila não puder ser lida, o Mix é obtido com yt-dlp e a ordem pode diferir.
- Acompanhamento e cancelamento de downloads pela extensão.
- Uso pela CLI Python também está disponível.

## Requisitos

- Python: testado com Python 3.12. O código exige Python 3.11 ou superior.
- Acesso à internet para instalar as dependências e baixar conteúdo.
- yt-dlp para obter vídeos e playlists. O instalador prepara uma venv e instala yt-dlp com os componentes auxiliares necessários.
- FFmpeg para converter áudio em MP3. O instalador prepara a versão portátil por meio de imageio-ffmpeg.
- A primeira instalação baixa cerca de 120 MB.

## Instalação sem clonar o repositório

1. Baixe `pegai-chrome-v0.1.1.zip` para Chrome ou Brave, ou `pegai-firefox-v0.1.1.zip` para Firefox, e extraia o arquivo. Mantenha a pasta da extensão em um local estável.
2. Baixe e extraia `pegai-host-v0.1.1.zip` em uma pasta permanente. Não mova essa pasta depois da instalação, pois o wrapper do host usa o caminho absoluto de seus arquivos.
3. Abra um terminal na pasta do host e instale o host para o navegador desejado:

   ```bash
   python3 install.py --chrome
   # ou
   python3 install.py --brave
   # ou
   python3 install.py --firefox
   ```

   No Windows, use `py install.py --chrome`, `py install.py --brave` ou `py install.py --firefox` (não testado). O instalador cria uma venv, instala as dependências, registra o host e cria seu wrapper.

4. Carregue a extensão:
   - **Chrome:** abra `chrome://extensions`, ative **Modo do desenvolvedor**, selecione **Carregar sem compactação** e escolha a pasta extraída do ZIP do Chrome.
   - **Brave:** abra `brave://extensions`, ative **Modo do desenvolvedor**, selecione **Carregar sem compactação** e escolha a pasta extraída do ZIP do Chrome.
   - **Firefox:** abra `about:debugging#/runtime/this-firefox`, selecione **Carregar extensão temporária** e escolha `manifest.json` na pasta extraída do ZIP do Firefox.

5. Abra um vídeo ou playlist do YouTube, clique no ícone do Pegaí, escolha vídeo ou MP3 e inicie o download.

## Desinstalar

No Linux ou macOS, execute `python3 install.py --uninstall`. O comando remove os registros do host e preserva `.venv` e os downloads.

## Se mover a pasta do host

Rode novamente o comando de instalação do navegador, por exemplo `python3 install.py --brave`, porque o wrapper do host guarda caminhos absolutos.

## Uso

Uso pessoal. Respeite os Termos de Serviço do YouTube e os direitos autorais.

## Verificar os arquivos baixados

Os hashes SHA-256 dos pacotes estão em `dist/SHA256SUMS`. A partir da pasta `dist/`, confira-os com:

```bash
sha256sum -c SHA256SUMS
```

## Limitações conhecidas

- Testado manualmente pelo mantenedor em Ubuntu com pacotes `.deb`, usando Chrome, Firefox e Brave.
- Windows e macOS foram cobertos apenas por testes com caminhos simulados; nunca foram executados em máquinas reais.
- Snap, Flatpak e Edge não foram testados.
- A extensão não é distribuída nas lojas. No Chrome e no Brave, deve ser carregada em modo do desenvolvedor. No Firefox, é uma extensão temporária sem assinatura e some ao reiniciar o navegador.
