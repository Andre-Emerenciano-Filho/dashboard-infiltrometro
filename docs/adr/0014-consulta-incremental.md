# ADR-0014 — Consulta incremental por ordem de chegada

- **Status:** implementada (Plano B, B03).

## Contexto

A cada 3 s o navegador recebia a série inteira (2,4 MiB com cinco instrumentos e 3.600 leituras).

## Alternativas

1. Cursor por `tempo_ms` ou `sequencia`: perde leituras atrasadas ou fora de ordem.
2. Fluxo do servidor (SSE/WebSocket): conexão longa e estado a recuperar.
3. Cursor pela posição da linha no CSV, que só cresce, com conferência da última linha.

## Decisão

Alternativa 3, por parâmetros aditivos (`limite`, `desde`); sem eles a resposta é a anterior.

## Consequências e riscos

- Sem estado no servidor; reinício não exige nada do navegador.
- Cursor que não confere faz a série recomeçar.
- O servidor ainda lê o arquivo inteiro a cada consulta.

## Testes

`tests/dashboard/test_incremental.py` e o navegador.
