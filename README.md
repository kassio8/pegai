![Pegaí](assets/banner-Pegai.svg)

# Pegaí

Baixe vídeos do YouTube ou transforme uma **playlist inteira de músicas em MP3** pelo terminal. Cada vídeo da playlist vira um arquivo de áudio a **192 kbps**.

## Como começar

Você precisa de **Python 3.11 ou superior**, conexão com a internet e permissão para gravar nas pastas do projeto e dos downloads.

1. Baixe e extraia o ZIP do projeto ou clone o repositório com `git clone https://github.com/kassio8/pegai.git`.
2. Abra o terminal na pasta que contém `pegai.py`.
3. Execute o comando do seu sistema.

| Sistema | Comando |
| --- | --- |
| Windows | `py pegai.py` |
| macOS ou Linux | `python3 pegai.py` |

Na primeira execução, o Pegaí prepara o ambiente e instala o yt-dlp, o Deno e uma versão portátil do FFmpeg. Quando o menu aparecer, cole o link do YouTube e escolha o que deseja baixar.

## Qual opção escolher?

| Opção | O que você recebe |
| --- | --- |
| **1 — Vídeo (melhor qualidade)** | Cada vídeo na melhor qualidade disponível. |
| **2 — Vídeo (escolher qualidade)** | Para um vídeo, escolha uma das resoluções listadas. Para uma playlist, informe uma altura máxima, como 720 ou 1080 pixels. |
| **3 — Somente áudio (MP3)** | Um MP3 para um vídeo avulso ou um MP3 por vídeo da playlist. |

## Como baixar uma playlist de músicas

1. Cole o link da playlist no Pegaí. Um link direto como `youtube.com/playlist?list=...` já seleciona a lista inteira.
2. Se você copiou o link enquanto um vídeo tocava (`watch?v=...&list=...`), escolha **2 — Playlist inteira**. Para baixar apenas o vídeo aberto, pressione **Enter**.
3. No menu de formato, escolha **3 — Somente áudio (MP3)**.
4. Pressione **Enter** para salvar na pasta sugerida com o nome da playlist. Se preferir, digite o destino exato, como `D:\Músicas\BK`.

Os arquivos recebem o número de cada vídeo na lista, como `01 - Até Amanhã [lJY-xj-SBhk].mp3`. Se uma faixa estiver indisponível ou falhar na conversão, o Pegaí segue para a próxima e mantém a numeração original. Ao final, mostra quantos itens ficaram salvos e identifica as falhas por número e título.

### Por que aparece `This playlist type is unviewable`?

Se o link contém `list=RD...`, ele pode apontar para um **Mix do YouTube**, uma sequência automática de recomendações. Alguns Mixes precisam do vídeo inicial para listar as faixas. Ao escolher **Playlist inteira**, o Pegaí envia apenas o identificador da lista. Nesses casos, o YouTube devolve essa mensagem antes de o download começar.

Para baixar **uma faixa do Mix**, abra o vídeo desejado no YouTube, clique em **Compartilhar** e cole o link no Pegaí. Se aparecer a pergunta **Só este vídeo ou Playlist inteira?**, escolha **1 — Só este vídeo**. Depois, escolha vídeo ou MP3. Para baixar várias faixas juntas, você pode reuni-las em uma playlist comum e usar o link dessa lista.

## Onde ficam os arquivos?

O menu mostra a pasta de destino antes de baixar. O Pegaí procura `Downloads` ou `Download` na sua pasta de usuário. Se nenhuma delas existir, usa a pasta de usuário como base. Para playlists, acrescenta o nome da lista à sugestão. Um caminho digitado por você é usado diretamente. O Pegaí cria a pasta escolhida se necessário.

Cada arquivo inclui o título e o ID do vídeo, como `Minha música [abc123].mp3`. Assim, vídeos diferentes com o mesmo título têm arquivos distintos.

Se faltar espaço ou permissão para gravar, o Pegaí interrompe a playlist e informa quantos itens ficaram pendentes. Libere espaço ou escolha uma pasta onde você possa gravar.

## Se aparecer um aviso sobre a .venv

A pasta `.venv` guarda o ambiente Python do projeto. Se ela estiver incompleta ou incompatível, o Pegaí para e preserva o conteúdo. Renomeie a pasta para um nome livre, como `.venv.backup`, e execute o comando novamente. O Pegaí criará um ambiente novo.

## Extensão para Chrome, Chromium, Edge, Brave e Firefox

**Testado em:** Linux (Ubuntu) com Chrome, Brave (.deb; vídeo, MP3, playlist, Mix e cancelamento) e Firefox (.deb). Windows e macOS foram cobertos apenas por testes com caminhos simulados, sem teste manual.

A extensão é uma interface fina para navegadores baseados em Chromium e Firefox. O popup e o background ficam em `extension/`; o host Native Messaging em Python fica em `host/` e reutiliza `pegai_core.py`. O host é dono da validação, do destino e do download; o background mantém a conexão mesmo quando o popup fecha.

### Requisitos

- Python 3.11 ou superior;
- Chrome, Chromium, Edge ou Brave, ou Firefox;
- conexão com a internet;
- permissão para instalar dependências e registrar o host;
- FFmpeg para baixar MP3. O instalador prepara o FFmpeg portátil usado pelo projeto.

### Instalação

Abra um terminal na raiz do projeto e execute:

```bash
python install.py
python build.py
```

Use `py` no Windows se `python` não apontar para Python 3.11+.

O instalador cria ou reutiliza `.venv`, instala yt-dlp e imageio-ffmpeg, cria o wrapper do host, grava `host/config.json` com a pasta Downloads padrão e registra o host nos navegadores detectados. Para forçar navegadores específicos, use `python install.py --chrome`, `--chromium`, `--edge`, `--brave` ou `--firefox`. As flags podem ser usadas juntas.

Depois carregue a extensão em modo desenvolvedor:

1. Chrome, Chromium ou Edge: abra `chrome://extensions`, ative **Modo desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
2. Brave: abra `brave://extensions`, ative **Modo desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
3. Firefox: abra `about:debugging#/runtime/this-firefox`, clique em **Carregar extensão temporária** e selecione `dist/firefox/manifest.json`.

### Como usar

1. Abra um vídeo ou playlist do YouTube.
2. Clique no ícone do Pegaí.
3. Escolha **Vídeo** ou **MP3 (192 kbps)**.
4. Em vídeo avulso, escolha **Melhor qualidade** ou uma qualidade listada pelo host.
5. Escolha o perfil **Compatível (MP4/H.264)** ou **Máxima qualidade (pode vir WebM/AV1)**. Acima de 1080p, H.264 pode não existir.
6. Para links com `list=`, escolha **Só este vídeo** ou **Playlist inteira**. Em playlist, escolha a resolução máxima ou **Melhor disponível**.
7. Clique em **Baixar**. O popup mostra antes um resumo como `Vai baixar: 1 vídeo (MP4)` ou `Vai baixar: 25 faixas da fila (MP3)`.

Em Mix do YouTube (`list=RD...`), a opção de fila exata lê somente faixas já carregadas no painel da página, na ordem mostrada. A fila muda a cada recarga da página. Se a leitura falhar ou estiver vazia, o Pegaí usa yt-dlp e avisa que a ordem pode diferir. Há um download por vez. Fechar popup não cancela download; o background mantém estado e conexão até o fim. Cancelamento interrompe o download entre faixas e no próximo progresso.

Vídeos privados ou indisponíveis são pulados. O resumo agrupa essas faixas por número e mostra outros erros em linhas curtas. O texto completo fica em **Detalhes** no popup.

### Desinstalação

Remova o host e os manifests registrados com:

```bash
python install.py --uninstall
```

Depois remova a extensão pela página de extensões do navegador. O comando não remove `.venv` nem arquivos baixados.

### Solução de problemas

- **Host não encontrado:** execute `python install.py` novamente, confirme que o ID da extensão carregada corresponde a `extension/EXTENSION_ID.txt` e recarregue `dist/chrome`. Confira também se `host/pegai_host.sh` ou `host/pegai_host.bat` aponta para o Python absoluto de `.venv`. No Firefox instalado via Snap, registre o host no mesmo ambiente do navegador ou use uma instalação não confinada; o Snap pode bloquear o wrapper.
- **FFmpeg ausente:** execute `python install.py` para instalar `imageio-ffmpeg`, ou instale FFmpeg no sistema e tente novamente. MP3 precisa de FFmpeg.
- **yt-dlp desatualizado:** atualize dentro da venv. Em macOS/Linux, use `.venv/bin/python -m pip install -U yt-dlp`; no Windows, use `.venv\Scripts\python -m pip install -U yt-dlp`.
- **Link `list=RD`:** use a fila exata com as faixas já carregadas. O YouTube pode regerar a fila após recarregar a página. Se o aviso indicar fallback, use uma playlist comum para preservar a lista.
- **Vídeo privado ou indisponível:** o Pegaí segue para a próxima faixa e agrupa os números no resumo. Confirme acesso ao vídeo no navegador.
- **.venv quebrada:** não apague a pasta automaticamente. Renomeie-a para `.venv.backup` e execute o instalador novamente.
- **.venv movida de pasta:** os scripts da venv guardam caminhos absolutos. Recrie a venv na raiz original ou renomeie a pasta quebrada e rode `python install.py` novamente.
- **Colar no Console:** não cole scripts no Console do navegador. A extensão usa `scripting.executeScript` somente para ler IDs da fila já carregada; não execute código recebido de terceiros.

### Aviso de uso

Uso pessoal. O usuário responde pelo respeito aos termos do YouTube e aos direitos autorais. A extensão não é distribuída em lojas.

## Licença

Criado por **kassio8**. [Licença MIT](LICENSE)
