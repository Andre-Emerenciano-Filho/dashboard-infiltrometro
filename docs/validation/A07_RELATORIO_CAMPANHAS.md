# A07 — Campanha e sessões de coleta: relatório de validação

- **Data:** 15/12/2026
- **Base:** `main` @ `831e215`, com a árvore suja (inclui A05 e A06, ainda sem commit)
- **Ambiente:** Linux, Python 3.12.3, Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7
- **Dados:** exclusivamente simulados e de teste (diretórios temporários). Nenhum teste físico.
- **Status:** critérios atendidos; aguardando revisão do responsável.

## 1. O que foi implementado

| Item | Onde |
|---|---|
| Modelo `Campaign` e `Session` (associação explícita campanha → ensaios) | `infiltro/modules/experiment/models.py` |
| `ExperimentManager`: `start_sessions`, `close_session`, `close_campaign`, `close_gateway`, `active_campaign`, `active_sessions`, `ensure_can_start`; um lock para todo o ciclo de vida | `experiment_manager.py` |
| Campanhas em `dados/_campanha-<uuid>.json`, escrita atômica (temporário, `fsync`, `os.replace`) | `campaign_store.py` |
| Adaptador do armazenamento atual (`EnsaiosCSV`) para as sessões | `session_store.py` |
| `ConflictError` → `409` | `infiltro/core/exceptions.py`, `dashboard/errors.py` |
| `EnsaiosCSV.criar(..., campanha=)` grava `campanha_id` só em ensaios novos; `historico()` informa `campanha_id` e ignora pastas `_` | `armazenamento.py` |
| Rotas: `POST /api/ensaios`, `POST /api/ensaios/<id>/encerrar`, `POST /api/gateways/<id>/encerrar`, `GET /api/gateways/<id>` (`campanha_ativa`), `POST /painel/ensaios`, `POST /painel/simular` | `dashboard/api.py`, `pages.py` |
| `MockGateway` encerra os ensaios já abertos se um for recusado | `gateway/mock_gateway.py` |

## 2. Políticas adotadas (hipóteses reversíveis)

| Situação | Comportamento |
|---|---|
| Segundo ensaio ativo no mesmo infiltrômetro (API, painel, simulação) | `409` com o `ensaio_id` ativo. Abertura de vários é tudo ou nada |
| Nova campanha | Uma campanha ativa por gateway. Sem campanha ativa, abre-se uma (`painel` ou `api_v0`); sem `gateway_id`, uma por abertura |
| Mistura `simulado` × `equipamento` no mesmo gateway ativo | `409` |
| Encerrar ensaio | Idempotente. Ao encerrar o último ativo, a campanha também encerra |
| Encerrar campanha / gateway | Encerra os ativos; idempotente. O encerramento do gateway inclui ensaios anteriores à A07 desse gateway |
| Reinício do servidor | Estado recuperado dos metadados; nada fica só em memória |
| Dois ativos herdados no mesmo infiltrômetro | Nada é encerrado, `WARNING` com os IDs, nova abertura bloqueada, medições aceitas |
| Pacote tardio (ensaio encerrado) ou de sessão errada (infiltrômetro ou gateway diferente) | `409`, nenhuma linha gravada (regra herdada de `EnsaiosCSV.receber`) |
| Relógios | A campanha não usa `tempo_ms`; só horários do servidor (`criada_em`, `encerrada_em`) |
| Histórico | Ensaios antigos não são reescritos (hash verificado) e seguem visíveis sem `campanha_id` |
| Falha ao criar um ensaio | Os já criados na mesma chamada são encerrados e a campanha nova é fechada, com log |

## 3. Desvios do ADR-0003

O arquivo da campanha ficou na raiz de `dados/` (`_campanha-<uuid>.json`) e não em `dados/_campanhas/`. Uma subpasta apareceria como "infiltrômetro" para o código e para testes originais. Ressalvas registradas no ADR-0003.

## 4. Verificação

| Comando / cenário | Resultado |
|---|---|
| `.venv/bin/pytest -q` | **248 passed** (217 anteriores + 31 novos) |
| `.venv/bin/ruff check .` | All checks passed |
| TDD | Os 31 testes foram escritos antes do módulo (a primeira execução falhou por falta do módulo). A primeira versão com subpasta quebrou 3 casos de testes existentes, o que levou ao desvio acima |
| Servidor real: simulador duas vezes com 3 infiltrômetros | 2 campanhas distintas (`api_v0`, `simulado`), ambas encerradas ao final |
| Servidor real: `POST /painel/ensaios` com 2 equipamentos | `303`; `campanha_ativa` com `criada_por: painel` e 2 ensaios ativos |
| Servidor real: 2º ensaio pela API e simulação sobre infiltrômetro ocupado | `409` nos dois, com os IDs ativos |
| Navegador: botão **Encerrar os 2 ensaios da ESP-01** | Encerrou os ensaios e a campanha; sem erros no console |
| Log do servidor | Nenhum erro ou traceback |

## 5. Testes novos (`tests/experiment/`)

- Campanha com 1, 2, 5 e 12 infiltrômetros e associação explícita; persistência da campanha.
- Segundo ativo → 409, tudo ou nada, reabertura após encerrar.
- Abertura concorrente: 16 tentativas em 8 threads geram exatamente um ensaio.
- Encerramento concorrente com aberturas: nenhum ensaio ativo em campanha encerrada.
- Reinício (novo gerente sobre os mesmos dados), estado herdado com dois ativos e aviso.
- Campanha implícita, origem misturada, nova coleta sem mistura, encerramento idempotente, campanha inexistente.
- Falha de gravação na criação do ensaio sem campanha ativa remanescente; pedidos inválidos.
- Armazenamento: escrita atômica, ID malicioso não vira caminho, JSON corrompido ignorado com aviso.
- API: 409 com ID ativo, campanha compartilhada, `campanha_ativa`, encerrar gateway, pacote tardio e de sessão errada, legado intacto por hash e visível, painel e simulação, uma campanha por execução do `MockGateway`.

## 6. Riscos e pendências

- **Armazenamento ainda é o `EnsaiosCSV`** (adaptador `CsvSessionStore`). A gravação do `.json` do ensaio e da campanha não é uma única operação atômica: um erro entre as duas é tratado com desfazer e log, mas a reconciliação completa é da A08.
- **O lock vale por processo.** Dois processos sobre a mesma pasta de dados não são cobertos (cenário fora do escopo, servidor único).
- **Cada chamada lê os metadados de todos os ensaios** para checar ocupação; custo cresce com o histórico. Sem meta de desempenho acordada; revisar na A08/A14.
- **Campanhas implícitas** podem proliferar se a ESP abrir ensaios sem `gateway_id`; depende do contrato de hardware.
- **Sinalização visual** de estado herdado com dois ativos e agrupamento "Sem campanha (histórico)" no painel ficam para A12/A13; a API já informa `campanha_id`.
- **CSV geral** por campanha: A10.
- Controle individual × geral de início/fim: mantidos os controles atuais, sem decisão nova.
