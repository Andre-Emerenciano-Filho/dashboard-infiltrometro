# ADR-0016 — Encerramento preso à campanha e CSV bruto geral

- **Status:** implementada (Plano C, C05–C06); aguarda aprovação do responsável.

## Contexto

O botão de encerrar usava a rota por gateway: uma página aberta numa campanha já encerrada encerrava a campanha seguinte do mesmo gateway, sem confirmação (risco 1 da C01). O CSV geral só existia simplificado, e `?formato=bruto` era ignorado.

## Alternativas

1. Manter a rota por gateway e só pedir confirmação: o alcance errado continua.
2. Encerrar ensaio a ensaio no navegador: falha parcial deixa a campanha meio aberta.
3. Uma rota por campanha, idempotente, que encerra só os ensaios dela e cancela a simulação daquela campanha; o bruto geral consolidado dos brutos individuais, como o geral simplificado (ADR-0004).

## Decisão

Alternativa 3. A tela da coleta (`/painel/campanhas/<id>`) confirma em diálogo, que diz o nome, a ESP, quantos ensaios e se a simulação será interrompida. O bruto geral não grava arquivo novo: é montado no pedido, no mesmo snapshot dos individuais, e bloqueia (`409`) se um deles exigir intervenção. `formato` desconhecido passa a receber `400`.

## Consequências e riscos

- A rota por gateway permanece para clientes antigos; o painel não a usa mais para campanhas.
- Repetir o encerramento devolve `ja_encerrada: true` e lista vazia.
- O início pelos cartões numa ESP com coleta ativa é recusado (`409`), para que outra aba não entre na coleta em andamento; a configuração manual e a API mantêm o comportamento v0 (os ensaios entram na campanha ativa), e a tela da coleta se recarrega quando isso acontece.
- A simulação iniciada pelo painel encerra os próprios ensaios ao terminar, mesmo com erro de envio.
- O prefixo `simulado_`/`real_` no nome do arquivo identifica a origem fora do painel.

## Testes

`tests/export/test_general_raw.py`, `tests/dashboard/test_campaign_flow.py` e os testes `c05`/`c06` de navegador.

## Adendo (16/12/2026) — descontinuação e exclusividade

Decisão do responsável: a rota por gateway fica **descontinuada**, com o mesmo corpo, cabeçalhos `Deprecation`/`Link` e aviso no log; sem data de remoção. Todo início pelo formulário de simulação (também o antigo) passa a recusar (`409`) uma ESP com coleta ativa. Abrir os ensaios e registrar a thread da simulação passaram a ser um passo só sob o lock do ciclo de vida, que o encerramento por campanha também respeita. Testes: `tests/dashboard/test_maintenance.py`.
