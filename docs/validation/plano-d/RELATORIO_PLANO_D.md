# Relatório do Plano D — recepção de JSON e gravação em CSV

Relatório único e incremental. Dados exclusivamente simulados.

## Ambiente e linha de base (D01, 16/12/2026)

- Branch `main`, HEAD `fb88f60`, com 39 entradas não commitadas (auditoria pós-Plano C e manutenção corretiva, já validadas: 415 testes).
- Linux 7.0.0-44, Python 3.12.3, Flask 3.1.3, Werkzeug 3.1.9, requests 2.34.2, pytest 9.2.0, Ruff 0.17.7, Playwright 1.66.0 com Chrome do sistema.
- Caminho de uma medição: `POST /api/medicoes` → `api.medir` → `GatewayReceiver` → `DataRouter` → `CsvRepository.receive` (lock por ensaio, `fsync`) → `CsvExporter` nos downloads.

### Matriz inicial (`tests/integration/test_plano_d.py`, antes de qualquer alteração: 34 passam, 5 falham)

| Requisito | Situação inicial |
|---|---|
| Válida 201, reenvio 200, conflito 409, JSON inválido 400, linhas no CSV | Atendido |
| Descoberta aponta o ensaio; exemplo do contrato | Atendido |
| Tipos, ausências, nulos, booleanos, texto, NaN/infinito | Atendido |
| JSON com aninhamento excessivo (50 mil `[`) | **Falho**: `500`, que o emissor reenviaria para sempre |
| Consolidado com ensaio de metadados ilegíveis ou CSV sumido | **Falho**: saía `200`, sem o ensaio, sem aviso |
| Limite superior para `sequencia` e `tempo_ms` | Ausente por decisão anterior (ver pendência P1) |
| Fila, reenvio e falhas no simulador; registro para reconciliação | Ausente |
| Guia de integração para o ESP32 | Ausente |

## Etapas

| Etapa | Status | Aceite (evidência) |
|---|---|---|
| D01 | Concluída | Linha de base acima |
| D02 | Concluída | Exemplo do contrato e descoberta em `test_plano_d.py`; contrato em `data_contract.md` |
| D03 | Concluída | Entradas recusadas não gravam e a válida seguinte é aceita; ensaios independentes; fora de ordem fecha lacuna |
| D04 | Concluída | Quatro downloads conferidos por cabeçalho e conteúdo; precisão preservada; consolidado completo ou recusado |
| D05 | Concluída | Reenvio, conflito, 8 requisições idênticas simultâneas, falha de `fsync`, linha incompleta após reinício, encerramento concorrente |
| D06 | Concluída | `test_d06_coleta_continua_com_o_navegador_fechado` e os testes de navegador anteriores, sem rede externa |
| D07 | Concluída | `simulador.py --emular-esp`; `test_esp_emulator.py` (cada falha isolada e todas juntas) |
| D08 | Concluída | `tools/plano_d_matrix.py`; resultado em [matriz.json](evidencias_D/matriz.json) |
| D09 | Concluída | [Guia da ESP32](../../integracao/GUIA_INTEGRACAO_ESP32.md); exemplos curl e os dois comandos do simulador executados num servidor temporário (201, 200, 409 e quatro CSVs) |
| D10 | Concluída | `ruff check .` sem apontamentos; suíte completa sem rede: **468 passed** em 170 s |

## Reaproveitado

Validação (`GatewayReceiver`), roteamento, repositório CSV, recuperação, exportador, transporte HTTP, séries sintéticas, `MockGateway.open_sessions`, `tools/load_test.py` (processo servidor e resumo estatístico) e a dashboard aprovada.

## Falhas encontradas, causas e correções

| Falha | Causa | Correção |
|---|---|---|
| `500` em JSON muito aninhado | `RecursionError` não tratado na leitura | `400` |
| Consolidado sem um ensaio, em silêncio | O vínculo com a campanha só existia nos metadados do próprio ensaio | A campanha registra os ensaios abertos; `409` nos consolidados e aviso na tela |
| Emulador parava após cerca de mil falhas seguidas (revisão) | Expoente da espera sem limite | Expoente limitado |
| `--descobrir` podia enviar a um ensaio real antigo da mesma ESP (revisão) | `ensaios_ativos` traz tudo o que está aberto na ESP | Só os participantes da coleta simulada |
| Teste da semente não comparava nada (revisão) | Asserção ausente | Compara valores e contagens de duas execuções |
| Matriz aprovaria falha que não ocorreu (revisão) | Sem exigência de efeito | Cenários de falha e reinício exigem o efeito |
| Código de saída 0 com leituras recusadas (revisão) | Só pendências contavam | Sai com 2 |

## Medições e reconciliação (D08)

Método: servidor real num processo próprio, pasta temporária, loopback, semente 7, 30 leituras por instrumento; latência medida no emissor (envio até confirmação); memória é o `VmHWM` do servidor. Comparação por chave (`ensaio_id`, `sequencia`) e valores entre o registro do emissor, o disco e os quatro downloads.

| Cenário | Únicas geradas / gravadas em disco | Tentativas | Respostas sem confirmação / duplicadas / 400 | Duração (s) | Gravações/s | Confirmação: mediana / p95 / máx (ms) | Pico de memória (MiB) |
|---|---|---|---|---|---|---|---|
| normal, 1 instrumento(s) | 30 / 30 | 30 | 0 / 0 / 0 | 0.06 | 465.7 | 2.0 / 2.1 / 3.2 | 37.1 |
| normal, 5 instrumento(s) | 150 / 150 | 150 | 0 / 0 / 0 | 0.31 | 476.4 | 2.0 / 2.2 / 2.5 | 37.6 |
| normal, 10 instrumento(s) | 300 / 300 | 300 | 0 / 0 / 0 | 0.63 | 474.2 | 2.0 / 2.2 / 3.2 | 37.9 |
| normal, 20 instrumento(s) | 600 / 600 | 600 | 0 / 0 / 0 | 1.34 | 448.8 | 2.0 / 2.2 / 58.7 | 38.7 |
| 20 emissores concorrentes | 600 / 600 | 600 | 0 / 0 / 0 | 0.54 | 1118.7 | 15.3 / 18.5 / 27.2 | 39.3 |
| todas as falhas, 5 instrumentos | 150 / 150 | 207 | 21 / 35 / 14 | 3.8 | 36.1 | 2.0 / 2.2 / 3.1 | 37.5 |
| reinício do servidor, 5 instrumentos | 150 / 150 | 154 | 4 / 0 / 0 | 6.93 | 21.7 | 2.2 / 3.3 / 4.6 | não medido |

Em todos os cenários: **0 faltando, 0 extras, 0 diferentes**, brutos e simplificados conferem, nenhuma pendência. Troca de coleta: 5 leituras antigas recusadas com `409` e nenhuma linha na coleta nova.

Limitações: intervalo zero (exceto o reinício, 0,2 s), então a taxa não é a frequência dos sensores; amostras curtas; loopback, sem Wi-Fi; nenhuma capacidade máxima é declarada; memória não medida no cenário com reinício. Com resposta perdida, a leitura aparece como `duplicada` na contagem do emissor, por isso `gravadas` fica abaixo das geradas.

## Comandos

```bash
.venv/bin/ruff check .
unshare -rn sh -c 'ip link set lo up && .venv/bin/python -m pytest -q -p no:cacheprovider -rfE'
.venv/bin/python tools/plano_d_matrix.py --out docs/validation/plano-d/evidencias_D/matriz.json
```

Testes pulados: nenhum na suíte.

## Pendências

| # | Pendência | Impacto |
|---|---|---|
| P1 | Sem limite superior para `sequencia` e `tempo_ms` (decisão anterior, fixada em teste). Acima de 2^53 o navegador perderia dígitos. Proposta: limitar no servidor | Só com emissor defeituoso |
| P2 | O painel não abre coleta simulada sem o emissor próprio; `--descobrir` usa ensaios abertos pela API | Ensaio de bancada |
| P3 | O servidor só reconhece `ESP-01` por configuração | Definir o ID físico |
| P4 | Campanhas anteriores ao Plano D não têm a lista de ensaios | Não são conferidas |
| P5 | `GET /api/campanhas` (listagem) não aponta ensaios ausentes; o resumo da coleta aponta | Baixo |
| P6 | A fila do emulador é em memória; a ESP precisará persistir | Decisão de firmware |

UML não mudou: o caminho de ingestão é o mesmo; o emulador é ferramenta de teste.

## Prontidão

- **Validação simulada:** concluída para o fluxo JSON → CSV.
- **Bancada com a ESP:** pronta para começar pelo lado do servidor, depois de fechar unidade e referência das pressões, origem de `tempo_ms`, persistência de `sequencia` e IDs.
- **Campo:** não. **B06** não executado, **B07** parcial, **F01** não iniciado. Dados simulados não validam nada experimental.

Mesmo commit-base (`fb88f60`); nada commitado nem enviado.
