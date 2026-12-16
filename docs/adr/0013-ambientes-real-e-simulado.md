# ADR-0013 — Ambientes real e simulado no mesmo frontend

- **Status:** implementada (Plano B, B02).

## Contexto

O operador não distinguia de relance dados sintéticos de dados do equipamento, e a apresentação precisa mostrar a simulação sem parecer coleta de campo.

## Alternativas

1. Duas cópias de páginas, CSS e JavaScript: divergem a cada mudança.
2. Uma página com um seletor no navegador: a origem dependeria do JavaScript e um link direto poderia recolorir dados.
3. Mesmos templates, ambiente decidido no servidor pela origem gravada.

## Decisão

Alternativa 3. `/painel` é o ambiente real (azul) e `/painel/simulado` o simulado (verde); um link de ensaio segue a origem dele. O filtro é aplicado na fonte (`DeviceManager`, campanhas, histórico) e o CSS troca só variáveis, independentemente do tema claro ou escuro. Sem origem gravada, o ambiente é neutro.

## Consequências e riscos

- Dados simulados deixaram de aparecer em `/painel`.
- Origem omitida na API continua valendo `equipamento`, sem como distinguir de uma declaração.
- A origem não entra nos CSVs simplificados; a identificação é na tela.

## Testes

`tests/dashboard/test_environments.py`, `tests/dashboard/test_origin.py`, `tests/browser/test_e2e.py`.
