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

## Extensão para Chrome e Firefox

A extensão adiciona um popup ao navegador. Ela usa o mesmo núcleo do Pegaí por meio de um host Native Messaging em Python. O popup envia a URL, o host consulta o YouTube e executa o download em segundo plano.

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

O instalador cria ou reutiliza `.venv`, instala yt-dlp e imageio-ffmpeg, cria o wrapper do host, grava `host/config.json` com a pasta Downloads padrão e registra o host nos navegadores detectados. Para forçar um navegador, use `python install.py --chrome` ou `python install.py --firefox`.

Depois carregue a extensão em modo desenvolvedor:

1. Chrome, Chromium, Edge ou Brave: abra `chrome://extensions`, ative **Modo desenvolvedor**, clique em **Carregar sem compactação** e selecione `dist/chrome`.
2. Firefox: abra `about:debugging#/runtime/this-firefox`, clique em **Carregar extensão temporária** e selecione `dist/firefox/manifest.json`.

### Como usar

1. Abra um vídeo ou playlist do YouTube.
2. Clique no ícone do Pegaí.
3. Escolha **Vídeo** ou **MP3 (192 kbps)**.
4. Para vídeo avulso, escolha **Melhor qualidade** ou uma qualidade listada pelo host.
5. Para links com `list=`, escolha **Só este vídeo** ou **Playlist inteira**. Em playlist, escolha a resolução máxima ou **Melhor disponível**.
6. Clique em **Baixar**. O popup mostra item atual, total, velocidade, ETA, falhas e permite cancelar.

Fechar popup não cancela download. O background mantém a conexão e o estado até o fim.

### Desinstalação

Remova o host e os manifests registrados com:

```bash
python install.py --uninstall
```

Depois remova a extensão pela página de extensões do navegador. O comando não remove `.venv` nem arquivos baixados.

### Solução de problemas

- **Host não encontrado:** execute `python install.py` novamente, confirme que o navegador foi detectado e recarregue `dist/chrome` ou `dist/firefox/manifest.json`. Feche e abra o navegador se necessário.
- **FFmpeg ausente:** execute `python install.py` para instalar `imageio-ffmpeg`, ou instale FFmpeg no sistema e tente novamente. MP3 precisa de FFmpeg.
- **yt-dlp desatualizado:** execute `python install.py` novamente para verificar as dependências da `.venv`. Se necessário, remova apenas a `.venv` depois de confirmar que não há dados nela e reinstale.
- **Link `list=RD`:** Mix do YouTube pode retornar `This playlist type is unviewable`. Escolha **Só este vídeo** para baixar a faixa atual, ou copie o vídeo para uma playlist comum antes de baixar várias faixas.
- **.venv quebrada:** não apague a pasta automaticamente. Renomeie-a para `.venv.backup` e execute o instalador novamente.

## Licença

Criado por **kassio8**. [Licença MIT](LICENSE)
