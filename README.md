![Pegaí](assets/banner-Pegai.svg)

# Pegaí

Pegaí é uma extensão para Chrome, Firefox e Brave que baixa vídeos, playlists e MP3 do YouTube.

> **A extensão precisa do host local (`install.py`).** Instale-o antes de carregar a extensão.

O host roda no seu computador e usa yt-dlp para obter o conteúdo e FFmpeg para converter áudio em MP3. A extensão encaminha os pedidos e o host local realiza os downloads.

## O que faz

- Baixa vídeos na melhor qualidade disponível ou em uma qualidade escolhida.
- Oferece os perfis **Compatível (MP4/H.264)** e **Máxima qualidade (pode vir WebM/AV1)**. Acima de 1080p, H.264 pode não existir.
- Baixa áudio em MP3 a 192 kbps.
- Permite escolher entre baixar só o vídeo aberto ou a playlist inteira.
- Em Mixes do YouTube (`list=RD...`), pode ler a fila carregada na página. Se a leitura falhar ou estiver vazia, usa yt-dlp e avisa que a ordem pode diferir.
- Permite cancelar o download. Há um download por vez; fechar o popup não cancela a tarefa.

## Requisitos

- Python 3.11 ou superior (o instalador verifica a versão) e um terminal.
- Conexão com a internet; a primeira instalação baixa cerca de 120 MB de dependências.
- Chrome, Brave ou Firefox.
- O instalador instala yt-dlp e FFmpeg automaticamente; não é preciso instalá-los à mão.
- No Ubuntu/Debian, se a criação da venv falhar por falta do módulo `venv` ou do `ensurepip`, instale `python3-venv`.

## Instalação

1. Se não for clonar o repositório, na [página de releases](https://github.com/kassio8/pegai/releases), baixe o arquivo `pegai-v<versão>.zip` da versão mais recente. Não baixe os arquivos automáticos “Source code (zip/tar.gz)” do GitHub.
2. Extraia o arquivo numa pasta permanente. A extração cria uma pasta `pegai-v<versão>/`.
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

   No Windows, execute em um PowerShell comum, sem abrir como administrador:

   ```powershell
   python install.py
   ```

   Se o comando `python` não existir, use `py install.py`.

   Quem clona o repositório executa o mesmo comando; o instalador gera dist/chrome e dist/firefox quando necessário.

4. Carregue a extensão no navegador:

   - **Chrome:** abra `chrome://extensions`, ative **Modo do desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
   - **Brave:** abra `brave://extensions`, ative **Modo do desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
   - **Firefox:** abra `about:debugging#/runtime/this-firefox`, clique em **Carregar extensão temporária** e selecione `dist/firefox/manifest.json`. A extensão temporária sem assinatura some ao reiniciar o navegador.

Se mover a pasta extraída, rode `install.py` de novo e recarregue a extensão no navegador. O wrapper do host usa o caminho absoluto da pasta.

## Como usar

1. Abra um vídeo ou playlist do YouTube e clique no ícone do Pegaí.
2. Escolha **Vídeo** ou **MP3 (192 kbps)**.
3. Para vídeo, selecione **Melhor qualidade** ou uma das qualidades disponíveis e escolha o perfil compatível ou de máxima qualidade.
4. Para links com `list=`, escolha **Só este vídeo** ou **Playlist inteira**. Em playlists, selecione uma resolução máxima ou **Melhor disponível**.
5. Clique em **Baixar**. O popup apresenta um resumo do que será baixado.

Em um Mix, a fila exata contém as faixas já carregadas no painel da página, na ordem exibida; ela pode mudar ao recarregar a página. O popup mostra o andamento e permite cancelar. Se for fechado, o download continua em segundo plano. Vídeos privados ou indisponíveis são pulados; o resumo informa as falhas.

## Onde ficam os downloads

Por padrão, o host usa a pasta `Downloads` do usuário; se ela não existir, usa `Download` e, se essa também não existir, a pasta pessoal. Os itens de uma playlist são salvos em uma subpasta com o nome da lista.

Para mudar a pasta usada pela extensão, edite `host/config.json` e altere o valor de `download_dir`, por exemplo:

```json
{"download_dir": "/caminho/para/Downloads/Pegai"}
```

No Windows, use o caminho da pasta no formato reconhecido pelo sistema, como `C:\\Users\\Nome\\Downloads\\Pegai` no JSON.

## Privacidade e permissões

O host é um programa Python que roda localmente e executa os downloads. A extensão não escolhe onde o arquivo é salvo nem o formato técnico: ela só informa a opção que você escolheu, e o host valida e decide o resto.

Os manifests declaram estas permissões:

- `nativeMessaging`: troca mensagens entre a extensão e o host local.
- `activeTab`: concede acesso temporário à aba ativa quando o usuário abre o popup.
- `scripting`: executa a leitura dos IDs das faixas do Mix já carregadas na página, quando o usuário escolhe a fila.

A extensão não tem acesso permanente a nenhum site; recebe acesso temporário à aba ativa por `activeTab` quando o usuário abre o popup. O código da extensão não faz requisições de rede: ele só troca mensagens com o host local (o único endereço do YouTube que aparece nele serve para interpretar links). Quem acessa a internet é o yt-dlp, no host, que se comunica com o YouTube e com os servidores de vídeo do Google para baixar o conteúdo. Na instalação, o pip baixa as dependências (incluindo yt-dlp e o FFmpeg portátil) do PyPI.

## Compatibilidade e limitações

- **Testado em:** Linux (Ubuntu, pacotes `.deb`) com Chrome, Firefox e Brave, nas funções vídeo, MP3, playlist, Mix e cancelamento.
- Testado no Windows 11 com Chrome e Python 3.12 da Microsoft Store; Edge e Firefox no Windows não foram testados.
- macOS não testado.
- Snap, Flatpak e Edge não testados.
- O Firefox usa extensão temporária sem assinatura, que some ao reiniciar o navegador.
- A extensão não é distribuída em lojas.

## Desinstalar

Na pasta extraída do zip, execute:

```bash
python3 install.py --uninstall
```

No Windows, execute `python install.py --uninstall`; se o comando `python` não existir, use `py install.py --uninstall` (não testado). Depois, remova a extensão pela página de extensões do navegador. A desinstalação do host preserva `.venv` e os downloads.

## Aviso de uso

Uso pessoal. O usuário responde pelo respeito aos termos do YouTube e aos direitos autorais.

## Licença

Criado por **kassio8**. [Licença MIT](LICENSE)

## Desenvolvimento

No clone do repositório, gere o pacote com `python3 build.py`. Para verificar o projeto, rode:

```bash
python3 -m unittest discover -v
node test_queue.js
```

## Uso pela linha de comando (CLI)

O projeto também mantém a interface de terminal para baixar vídeos, playlists e MP3. Na raiz do projeto, execute `python3 pegai.py` (Linux/macOS) ou `python pegai.py` no Windows; se o comando `python` não existir, use `py pegai.py` (não testado).
