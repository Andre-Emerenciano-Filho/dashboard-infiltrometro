# ADR-0017 — Emulador da ESP e consolidado completo

- **Status:** implementada (Plano D, 16/12/2026).

## Contexto

O simulador não tinha fila nem reenvio com espera crescente, e parava na primeira recusa. Um ensaio com metadados ilegíveis perdia o vínculo com a campanha e saía do CSV geral sem aviso.

## Alternativas

1. Acrescentar fila e falhas ao `MockGateway`: ele também move a simulação do painel, cujo comportamento aprovado mudaria.
2. Um emissor próprio (`EspEmulator`), sobre o mesmo transporte e as mesmas séries.
3. Para o consolidado: recusar sempre que houver qualquer ensaio defeituoso (bloquearia campanhas íntegras) ou registrar na campanha os ensaios abertos nela.

## Decisão

Alternativa 2 para o emissor; lista `ensaios` no JSON da campanha para o consolidado, sem mudar as respostas da API.

## Consequências

- A fila do emulador fica em memória, como numa ESP sem armazenamento.
- Campanhas anteriores não têm a lista e não são conferidas.
- Testes: `tests/gateway/test_esp_emulator.py`, `tests/integration/test_plano_d.py`.
