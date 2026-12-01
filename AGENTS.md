# Contexto do projeto

## Projeto

Pegaí é um baixador de YouTube em Python com `yt-dlp`, disponível pela CLI e por extensão de navegador.

A extensão para Chrome e Firefox é instalada em Modo do desenvolvedor, sem publicação em loja, mantendo:

- download de vídeo ou MP3 em 192 kbps;
- escolha de qualidade;
- download de playlist inteira.

## Arquitetura

- Extensão fina para Chrome Manifest V3 e Firefox, com popup e background, em `extension/`.
- Host Native Messaging em Python, em `host/`, reutilizando `pegai_core.py`.
- Instalador multiplataforma em `install.py`, que prepara a venv e registra o host no Chrome e no Firefox.
- A CLI `pegai.py` continua funcionando.
- Os testes existentes em `test_pegai.py` continuam passando.

## Segurança do host

- No host, `stdout` é exclusivo do protocolo Native Messaging: mensagens JSON com prefixo de 4 bytes.
- Nunca use `print()` no caminho do host. Envie logs para `stderr` ou arquivo.
- O host é a fronteira de segurança. Valide tudo que vier da extensão.
- URLs devem ser validadas pela allowlist do YouTube.
- A extensão nunca define caminho de saída nem seletor de formato.
- `format_id` é um ID simples, validado contra o último `info`. O host mantém o mapeamento de ID para seletor e resolve o seletor internamente.
- IDs de fila devem ser validados: cada ID tem 11 caracteres e a fila aceita até 100 IDs.
- O limite de cada mensagem Native Messaging é 64 KB.
- Execute apenas um download por vez.
- `done.folders` não deve expor caminhos absolutos.

## Mix e popup

- Leia a fila exata do Mix pela página usando `scripting` e `activeTab`, com fallback para o `yt-dlp`.
- `extractQueueIds` deve ser autocontida: ela é serializada pelo `executeScript` e não pode depender de variáveis ou funções externas.
- O popup deve gerar o payload por `buildDownloadPayload`, a partir do estado atual dos controles.

## Contrato das qualidades

- Em `pegai_core.listar_qualidades`, arredonde o FPS para inteiro antes do agrupamento e da descrição; exiba-o sem casas decimais.
- Agrupe formatos por resolução, FPS inteiro e codec, preservando a distinção entre formatos com áudio e só vídeo. Escolha o maior `tbr`, depois o maior `filesize`; em empate completo, mantenha o primeiro.
- Preserve a preferência por `avc1` (H.264), o campo `compativel` e os campos `format_id` simples, `selector` e `description`.

## Arquivos gerados

Não inclua no git:

- `dist/`
- `.venv/`
- `host/config.json`
- `host/pegai_host.sh`
- `host/pegai_host.bat`

## Regras gerais

- Suporte Python 3.11+.
- Não adicione dependências além das já usadas.
- Mensagens e textos de UI devem estar em português do Brasil.

## Validação

Preserve o funcionamento da CLI, da extensão e do host. Execute os seguintes comandos na raiz do projeto:

```bash
python -m unittest discover -v
node test_queue.js
python build.py
```

Use o Python da venv com as dependências do projeto para executar todos os testes, inclusive os que exigem `yt-dlp`.

