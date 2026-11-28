# Contexto do projeto

## Projeto

Pegaí é um baixador de YouTube em Python com `yt-dlp`. Hoje roda apenas no terminal via `pegai.py`.

Objetivo: criar extensão para Chrome e Firefox, instalada em modo desenvolvedor, sem publicação em loja, mantendo:

- download de vídeo ou MP3 em 192 kbps;
- escolha de qualidade;
- download de playlist inteira.

## Arquitetura

- Extensão fina, com popup e background, em `extension/`.
- Native Messaging host em Python, em `host/`, reutilizando o núcleo do Pegaí.
- Instalador multiplataforma em `install.py`, que prepara a venv e registra o host no Chrome e no Firefox.
- A CLI `pegai.py` continua funcionando.
- Os testes existentes em `test_pegai.py` continuam passando.

## Regras

- No host, `stdout` é exclusivo do protocolo Native Messaging: mensagens JSON com prefixo de 4 bytes.
- Nunca use `print()` no caminho do host. Envie logs para `stderr` ou arquivo.
- O host é a fronteira de segurança. Valide tudo que vier da extensão.
- Suporte Python 3.11+.
- Não adicione dependências além das já usadas.
- Mensagens e textos de UI devem estar em português do Brasil.

