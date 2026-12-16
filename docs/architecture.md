# Arquitetura do proj_infiltro

**Situação deste documento:** arquitetura aprovada em 15/12/2026 e **implementada até a A15**. As seções 2 a 8 foram escritas na A02 como proposta e são mantidas como registro do desenho; a §0 lista onde a implementação difere. O comportamento atual está no [README](../README.md) e no [contrato de dados](data_contract.md).

| Categoria | Onde está |
|---|---|
| Estado atual (implementado e testado) | §2; relatório A01 |
| Arquitetura proposta | §3 a §8 |
| Decisões aprovadas pelo responsável | §1.2 (somente as já confirmadas por escrito) |
| Decisões propostas | ADRs 0001–0012 |
| Questões pendentes (hardware e equipe) | §9 |
| Funcionalidades futuras | §8 (por etapa do plano) e F01 |

---

## 0. Implementado e desvios do desenho (A15)

Módulos existentes: `core`, `modules/{gateway, devices, experiment, distribution, storage, export, dashboard}` e o frontend em `web/assets/js/` (`api`, `format`, `chart`, `controls`, `overview`, `device-view`).

| Desenho (A02) | Implementação |
|---|---|
| `_campanhas/<id>.json` | `dados/_campanha-<id>.json` (a subpasta quebrava testes anteriores) |
| `SessionCsvFile`, `SequenceIndex`, `TailRecovery` | `CsvRepository` e funções em `storage/recovery.py` |
| Polling incremental na visão geral | Série completa a cada atualização (ver desempenho no README) |
| Rotas `/painel/campanhas` | Não criadas; o painel usa `/painel/ensaios` e `/api/gateways/<id>/encerrar` |
| Log rotativo opcional em arquivo | Não implementado |

---

## 0.1. Acréscimos do Plano B

| Ponto | Onde |
|---|---|
| Ambientes real e simulado (ADR-0013) | `dashboard/environments.py`; filtro de origem em `DeviceManager`; `_ambiente.jinja` e variáveis CSS |
| Consulta incremental (ADR-0014) | `dashboard/incremental.py`; `web/assets/js/series.js` |
| Defeitos isolados por ensaio (ADR-0008) | `CsvRepository.describe`/`defect`, `recovery.find_defect`, `_defeito.jinja` |
| Log local rotativo (ADR-0010) | `configure_logging(folder=...)`, ligado pelo lançador |
| Integração com o gateway | [proposta](integracao/integration_contract.md) |

## 0.2. Acréscimos do Plano C

| Ponto | Onde |
|---|---|
| Disponibilidade por ESP (ADR-0015) | `devices/availability.py` (`PresenceSource`, `NoDiscovery`, `AvailabilityService`); `gateway/mock_inventory.py`; `Settings.simulated_inventory`; `Runtime.availability()` |
| Seleção e início | `_cartoes.jinja`, `web/assets/js/selection.js`, `start-form.js`; `pages.gerar_simulacao` revalida e abre as sessões antes de iniciar o `MockGateway` (`run(sessions=...)`) |
| Tela da coleta e encerramento (ADR-0016) | `dashboard/campaign_view.py`, `campanha.jinja`, `_encerrar.jinja`, `js/campaign.js`, `js/controls.js`; `SimulationRunner.cancel()` |
| CSV bruto geral (ADR-0016) | `CSVExporter.general_raw` |
| Detalhe e tabela limitada | `infiltrometro.jinja` (últimas 50 linhas no HTML), `TabelaDeMedicoes` em `js/device-view.js` |
| Visão geral reutilizada | macro `_visao.jinja`, no painel e fixa na tela da coleta |

## 1. Objetivo, escopo e premissas

### 1.1 Objetivo

O sistema recebe medições de N infiltrômetros, roteadas por uma única ESP32 principal (gateway). Ele separa as medições por instrumento, grava cada uma de forma durável em CSV e as apresenta numa dashboard com visão geral e individual. Também oferece download dos CSVs geral (por campanha) e individual (por ensaio).

O sistema não faz cálculo científico. Não converte pressão em nível, não calibra, não suaviza, não interpola e não arredonda valores.

### 1.2 Premissas confirmadas pelo responsável

As premissas abaixo vêm do `CLAUDE.md` e das determinações de 15/12/2026.

1. **Comunicação:** uma única ESP principal como gateway. Os infiltrômetros não falam diretamente com a dashboard.
2. **Dados simulados:** nesta fase, só dados simulados, vindos do `MockGateway` pela mesma API do hardware.
3. **N dinâmico:** sem limite arbitrário de quatro equipamentos.
4. **Campanha e ensaio:** dois conceitos distintos, com identificador único de campanha. Os ensaios históricos sem campanha são preservados.
5. **Um ensaio ativo por infiltrômetro**, valendo para a API e para o painel.
6. **Persistência:** o CSV individual é a fonte persistente. O CSV geral é obtido por consolidação, sem dupla gravação.
7. **Formatos simplificados:** o individual tem `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa`. O geral acrescenta `infiltrometro_id` na frente. O download bruto é preservado.
8. **Contrato da API v0 preservado** até a definição formal do hardware. Nomes e unidades são provisórios.
9. **`nivel_mm`** sai das novas coletas, visualizações e exportações simplificadas, mas o histórico é preservado.
10. **Política de linha incompleta:** precisa ser segura. Em caso de ambiguidade, a falha é sinalizada e exige intervenção.
11. **Refatoração incremental:** nada de reescrita integral, nem de abstrações sem necessidade comprovada.
12. **Restrições:** sem banco de dados, sem login e sem serviços externos obrigatórios.

O **detalhamento** de como cumprir cada premissa está nos ADRs e continua como proposta até ser aprovado.

---

## 2. Estado atual (implementado)

Resumo do relatório A01 (commit `5171652`, 55/55 testes aprovados):

```text
app.py            rotas Flask globais + validação HTTP + controle de ensaios + simulação em thread
armazenamento.py  EnsaiosCSV: arquivos, metadados, índice de sequências, histórico, online/offline, gateways, export
simulador.py      séries sintéticas INF-01..04, simulação com/sem gateway, CLI
selecao.py        validação de seleção (quantidade, gateway, modo de envio)
iniciar_painel.py lançador (bind 127.0.0.1 ou 0.0.0.0)
web/              templates Jinja e assets locais (SVG próprio)
```

**Garantias já existentes, que precisam ser preservadas** (mapa R01–R20, relatório A01 §10):

- confirmação só depois de `fsync`;
- deduplicação e conflito por sequência, inclusive após reinício;
- lacunas contadas, nunca preenchidas;
- vínculo entre infiltrômetro, ensaio e gateway;
- confinamento de caminhos;
- formato legado legível;
- estados online e offline;
- simulação pela mesma API;
- download consistente.

**Problemas a resolver** (relatório A01 §7): P-01 a P-17.

---

## 3. Visão da arquitetura proposta

### 3.1 Contexto físico

```text
[INF-01] [INF-02] … [INF-N]          (comunicação interna: responsabilidade do hardware)
        \     |      /
      [ESP principal / gateway]  ← nesta fase: MockGateway (mesmo contrato HTTP)
                 │ Wi-Fi local criado pelo gateway
                 ▼
  [Notebook Linux: servidor Flask]  ──▶  dados/ (CSV individuais + metadados JSON)
                 │
                 ▼
     Navegador do operador (dashboard geral e individual, downloads)
```

### 3.2 Estilo

- **Monólito modular:** um único processo Flask, organizado por funcionalidade (*package by feature*).
- **Composition root:** a montagem acontece em `create_app(settings)`, com dependências injetadas por construtor.
- **Proporção de classes:**
  - classes onde há estado ou ciclo de vida (repositórios, gerenciadores);
  - funções puras onde não há (validação de ID, regra online/offline);
  - **uma única interface (protocolo)** justificada: `GatewayTransport`, a fronteira substituível entre a fonte de dados (mock agora, ESP no futuro) e o servidor.

### 3.3 Nome do pacote e colisão `app.py` × `app/`

O `CLAUDE.md` sugere o pacote `app/`. Na raiz já existe o módulo `app.py`, importado por `iniciar_painel.py` (`from app import app`) e por 6 dos 6 arquivos de teste (`import app`, `app.app`, `app.dados`, `app.simulacoes`, `app.INFILTROMETROS`).

**Comportamento do Python:** quando a mesma entrada de `sys.path` contém um diretório-pacote `app/` (com `__init__.py`) e um módulo `app.py`, o importador usa o **pacote** e ignora o módulo, sem aviso. Criar `app/` ao lado de `app.py` desligaria silenciosamente o `app.py`, quebrando os lançadores e os testes. O risco é maior durante uma migração gradual.

**Proposta ([ADR-0012](adr/0012-refatoracao-incremental.md)):** o novo pacote se chama **`infiltro/`**. O `app.py` permanece na raiz como **fachada de compatibilidade**, que monta a aplicação com `create_app` e reexporta `app`, `dados`, `simulacoes` e `INFILTROMETROS`. O mesmo vale para `armazenamento.py`, `simulador.py` e `selecao.py`. Assim:

- os lançadores Linux e Windows (`iniciar_painel.py`) continuam funcionando sem alteração;
- `import app` e `monkeypatch.setattr(app, "dados", …)` continuam válidos;
- a migração pode ser feita por partes, com a suíte verde a cada passo.

A alternativa de renomear para `app/` e remover `app.py` no mesmo passo foi considerada. Ela é descrita no ADR-0012 e fica disponível se o responsável preferir aderência literal à estrutura indicativa.

---

## 4. Estrutura de diretórios proposta

```text
.
├── app.py                         # FACHADA (mantida): app = create_app(...); reexporta dados, simulacoes, INFILTROMETROS
├── armazenamento.py               # FACHADA (mantida): EnsaiosCSV compatível, constantes do contrato v0, agora()
├── simulador.py                   # FACHADA (mantida): CLI e funções do simulador, delegando ao MockGateway
├── selecao.py                     # mantido (validação de formulário/CLI), sem limite fixo
├── iniciar_painel.py              # mantido; ganha --host opcional (ADR-0011)
├── pyproject.toml                 # NOVO (A03): pytest pythonpath/testpaths, Ruff (sem duplicar dependências)
├── requirements.txt               # mantido como fonte única de dependências
├── infiltro/
│   ├── __init__.py
│   ├── main.py                    # create_app(settings, …): composition root
│   ├── config.py                  # Settings (dataclass): pasta de dados, host, porta, gateways, dispositivos simulados, limites
│   ├── core/
│   │   ├── measurement.py         # Measurement (imutável) e MeasurementValues
│   │   ├── identifiers.py         # validação de IDs de infiltrômetro, gateway, campanha e ensaio
│   │   └── exceptions.py          # InfiltroError, ValidationError, ConflictError (= Conflito), NotFoundError,
│   │                              # SessionIntegrityError, StorageError
│   └── modules/
│       ├── gateway/
│       │   ├── transport.py       # GatewayTransport (Protocol), HttpTransport, InProcessTransport
│       │   ├── mock_gateway.py    # MockGateway, SyntheticSeries
│       │   ├── esp_emulator.py    # emissor com fila e reenvio, para ensaiar a ESP (Plano D)
│       │   └── simulation_runner.py  # SimulationRunner: execuções em segundo plano, com limite e cancelamento
│       ├── devices/
│       │   ├── device_registry.py # DeviceRegistry: infiltrômetros e gateways conhecidos (dados + configuração)
│       │   └── connection_status.py  # funções puras: limite online/offline e resumo de estado
│       ├── experiment/
│       │   ├── models.py          # Campaign, Session (ensaio): dataclasses
│       │   └── experiment_manager.py # ExperimentManager: ciclo de vida, um ensaio ativo por infiltrômetro
│       ├── distribution/
│       │   ├── gateway_receiver.py  # GatewayReceiver: payload v0 → Measurement (validação estrutural)
│       │   └── data_router.py       # DataRouter: resolve o ensaio, confere vínculos, delega a gravação
│       ├── storage/
│       │   ├── session_csv_file.py  # SessionCsvFile: append+fsync, leitura, cauda, limite da última linha íntegra
│       │   ├── sequence_index.py    # SequenceIndex: duplicata, conflito, lacunas
│       │   ├── measurement_repository.py  # MeasurementRepository: lock por ensaio, gravação, snapshots
│       │   ├── metadata_repository.py     # SessionMetadataRepository, CampaignRepository (JSON, marcadores)
│       │   ├── tail_recovery.py     # TailRecovery: política de linha incompleta (ADR-0008)
│       │   └── legacy_format.py     # leitura do formato pré-v0 (sequencia;tempo_ms;nivel_mm)
│       ├── export/
│       │   └── csv_exporter.py      # CSVExporter: bruto (legado), individual simplificado, geral da campanha
│       └── dashboard/
│           ├── pages.py             # Blueprint "pages": /painel… (HTML)
│           ├── api.py               # Blueprint "api": /api… (JSON, contrato v0)
│           ├── downloads.py         # Blueprint "downloads": rotas de CSV
│           ├── errors.py            # handlers de erro JSON/HTML e log com contexto
│           └── presenters.py        # adaptação de objetos de domínio para JSON e templates
├── web/                             # MANTIDO no lugar (sem duplicar): templates/ e assets/
│   └── assets/js/                   # (A12/A13) api-client.js, chart-manager.js, device-view.js, experiment-controls.js
├── tests/                           # 55 testes atuais mantidos; novos testes em tests/<funcionalidade>/
├── docs/
└── dados/                           # caminho legado preservado
    ├── <infiltrometro_id>/<ensaio_id>.csv|.json|.encerrado
    ├── <ensaio_id>.csv|.nome        # legado pré-v0
    ├── _campanhas/<campanha_id>.json   # NOVO: o prefixo "_" é inválido como ID de infiltrômetro (sem colisão)
    └── _recuperacao/<ensaio_id>/<timestamp>.csv.orig  # NOVO: cópias preservadas pela recuperação (ADR-0008)
```

**Por que `_campanhas/` e `_recuperacao/`:** a expressão `ID_INFILTROMETRO` (`[A-Za-z0-9][A-Za-z0-9_-]{0,31}`) exige que o ID comece com letra ou dígito. Um diretório iniciado por `_` nunca coincide com uma pasta de infiltrômetro. Assim, o `historico()` atual, que faz `glob("*/*.csv")`, deve ignorá-lo de forma explícita. Em `_recuperacao/` os arquivos são `.csv.orig`, que já não casam com o glob, e `_campanhas/` contém só `.json`.

---

## 5. Módulos: responsabilidades, dependências e migração

### 5.1 Direção das dependências

```text
dashboard ──▶ experiment, distribution, export, devices, gateway(simulation_runner)
distribution ──▶ experiment, storage, core
export ──▶ experiment, storage, core
devices ──▶ experiment, storage, core
experiment ──▶ storage(metadata_repository), core
gateway ──▶ core   (MockGateway não importa Flask nem storage; fala só pelo GatewayTransport)
storage ──▶ core
core ──▶ (nada do projeto)
main ──▶ todos (montagem)        fachadas da raiz ──▶ main e módulos
```

**Regras:**

- Nenhum módulo importa `dashboard`.
- Só `dashboard`, `main` e as fachadas importam Flask.
- `core` não faz I/O.
- `storage` não conhece HTTP nem regras de campanha: guarda e lê o que recebe.
- Dependências circulares são proibidas. A verificação será automatizada na A03, com um teste de importação por camada.

### 5.2 Fichas dos módulos

#### `infiltro.core`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Modelo imutável da medição, validação de identificadores e hierarquia de exceções. Sem I/O |
| Classes e funções | `Measurement(infiltrometro_id, ensaio_id, sequencia, tempo_ms, pressao_ar_kpa, pressao_coluna_agua_kpa, gateway_id=None, nivel_mm_legado=None)` como dataclass `frozen`; `is_valid_device_id`, `is_valid_gateway_id`, `parse_uuid`; exceções `ValidationError`, `ConflictError` (com alias `Conflito`), `NotFoundError`, `SessionIntegrityError`, `StorageError` |
| Dependências permitidas | Biblioteca padrão |
| Entradas / saídas | Valores Python → objetos validados ou exceção |
| Migra de | `ID_INFILTROMETRO` e `ID_GATEWAY` (`armazenamento.py:19-20`); `Conflito` (`armazenamento.py:32`); regras de tipo de `app.medir` (`app.py:290-310`) |
| Testes | Atuais: `test_dia2::test_validacao`. Novos: `tests/core/` (casos P05 do A01 como testes) |
| Etapa | A04 |

#### `infiltro.modules.gateway`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Representar a ESP principal. Nesta fase, o `MockGateway` gera e envia leituras intercaladas de N infiltrômetros pela mesma interface de transporte da futura ESP |
| Classes e funções | `GatewayTransport` (Protocol: `open_session`, `send_measurement`, `close_session`); `HttpTransport` (requests, para a CLI); `InProcessTransport` (chama `GatewayReceiver`/`ExperimentManager` diretamente, com a mesma validação, **sem `app.test_client`**); `MockGateway(gateway_id, device_ids, transport, clock, interval, step_ms)`; `SyntheticSeries.for_device(id)` (série determinística para **qualquer** ID, derivada do ID); `SimulationRunner` (threads limitadas, cancelamento, lista consultável) |
| Dependências permitidas | `core`; `requests` só em `HttpTransport` |
| Entradas / saídas | Configuração (IDs, quantidade, intervalo) → payloads do contrato v0 enviados pelo transporte |
| Migra de | `simulador.py` inteiro (séries, `simular_gateway`, `_enviar` com 3 tentativas, CLI); `ClienteInterno` e `_RespostaInterna` (`app.py:128-160`), substituídos por `InProcessTransport`; thread de `gerar_simulacao` (`app.py:163-199`) e lista `simulacoes` |
| Testes | Atuais: `test_gateway`, `test_selecao_equipamentos`, `test_dia2::test_dois_infiltrometros…` (`simular_varios`, mantido como legado). Novos: N = 1, 2, 4, 5+ e 50; reenvio, atraso e desconexão simulados (A05) |
| Etapa | A05 |

#### `infiltro.modules.devices`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Saber quais infiltrômetros e gateways existem e o estado de comunicação de cada um. O registro é automático para IDs válidos, ao abrir ensaio numa campanha (ADR-0006) |
| Classes e funções | `DeviceRegistry(metadata_repo, measurement_repo, settings)` com `list_devices()`, `device(id)`, `gateways()`; `connection_status.compute(received_times, now, factor, minimum, default)` (função pura) |
| Dependências permitidas | `experiment.models`, `storage`, `core` |
| Entradas / saídas | Metadados e caudas dos CSVs → resumos (online, última leitura, limite, ensaio ativo) |
| Migra de | `EnsaiosCSV.infiltrometros`, `infiltrometro`, `_resumo`, `_estado`, `gateways`, `gateway`, `_resumo_gateway` (`armazenamento.py:172-270`); constantes `FATOR_LIMITE` e afins |
| Testes | Atuais: `test_infiltrometros`, `test_gateway` (online/offline). Novos: N grande, dispositivo ausente não afeta os demais |
| Etapa | A06 |

#### `infiltro.modules.experiment`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Ciclo de vida de **campanhas** e **ensaios**. Regra única: um ensaio ativo por infiltrômetro. Vínculo entre campanha, ensaio, infiltrômetro e gateway (ADR-0003, ADR-0007) |
| Classes e funções | `Campaign(campanha_id, nome, gateway_id, origem, criada_em, encerrada_em)`; `Session(ensaio_id, infiltrometro_id, campanha_id \| None, gateway_id, origem, nome, criado_em, encerrado)`; `ExperimentManager` com `start_campaign`, `close_campaign`, `start_session`, `close_session`, `active_session(device)` e `active_campaign(gateway)` |
| Dependências permitidas | `storage.metadata_repository`, `core` |
| Entradas / saídas | Comandos do painel e da API → metadados persistidos; consultas de ensaio e campanha |
| Migra de | `EnsaiosCSV.criar` (metadados) e `encerrar`; regra de ocupação de `app.iniciar_com_equipamento` (`app.py:217-221`); `encerrar_gateway` (`app.py:109-118`) |
| Testes | Atuais: `test_gateway` (controle, encerramento em lote), `test_dia2` (encerramento). Novos: segundo ensaio ativo via API → 409; ensaio legado sem campanha visível; campanha nova sem mistura; concorrência entre "abrir ensaio" e "encerrar campanha" |
| Etapa | A07 |

#### `infiltro.modules.distribution`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Receber o payload do gateway, validar a estrutura, resolver o ensaio e encaminhar ao repositório certo. Não conhece HTTP nem interface |
| Classes e funções | `GatewayReceiver.receive(payload: dict) -> Measurement` (validação estrutural v0, aceitando `nivel_mm` opcional); `DataRouter.route(measurement) -> WriteResult` (confere o vínculo ensaio × infiltrômetro × gateway e o estado ativo, chama o `MeasurementRepository`) |
| Dependências permitidas | `experiment`, `storage`, `core` |
| Entradas / saídas | Dicionário JSON → `WriteResult(resultado: gravada \| duplicada, recebido_em, sequencias_ausentes)` ou exceção |
| Migra de | Corpo de `app.medir` (`app.py:280-320`); verificações de vínculo de `EnsaiosCSV.receber` (`armazenamento.py:305-313`) |
| Testes | Atuais: `test_dia2`, `test_gateway`. Novos: medições intercaladas, ID desconhecido, encerramento concorrente, falha de I/O sem falso sucesso |
| Etapa | A09 |

#### `infiltro.modules.storage`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Persistência durável e leitura dos CSVs individuais e dos metadados, deduplicação por sequência, snapshots consistentes e recuperação de linha incompleta. Não faz cálculo, não renderiza e não decide regra de campanha |
| Classes e funções | `SessionCsvFile(path)`: `append_row` com `flush` + `fsync`, `read_rows`, `tail`, `committed_size()`. `SequenceIndex`: `check(seq, values)` → nova, duplicada ou conflito; `missing_count`; `gaps`. `MeasurementRepository(root, clock)`: um lock por ensaio, `write(session, measurement)`, `snapshot(session) -> bytes`, `snapshot_many(sessions)` (ADR-0004). `SessionMetadataRepository` e `CampaignRepository` (JSON e `.encerrado`). `TailRecovery` (ADR-0008). `legacy_format` |
| Dependências permitidas | `core`, biblioteca padrão |
| Entradas / saídas | `Measurement` e IDs → arquivos; arquivos → linhas como **texto original**, sem reconversão numérica |
| Migra de | `EnsaiosCSV.criar` (arquivo), `_arquivo`, `_descricao`, `exportar`, `consultar`, `historico`, `_cauda`, `registrar`, `ler`, `_indice`, `receber` (gravação), `lacunas`, `encerrar` (marcador) |
| Testes | Atuais: `test_dia1`, `test_dia2`, `test_infiltrometros::test_cauda…`. Novos: falha de I/O, linha parcial (casos da ADR-0008), reinício, concorrência entre download e escrita, path traversal |
| Etapa | A08 (recuperação: A08 com testes de A14) |

#### `infiltro.modules.export`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Gerar os CSVs para download a partir de snapshots do storage: bruto (legado e diagnóstico), individual simplificado e geral da campanha (ADR-0005) |
| Classes e funções | `CSVExporter(measurement_repo, experiment_manager)` com `raw(session_id)`, `individual(session_id)` e `general(campaign_id)` |
| Dependências permitidas | `storage`, `experiment`, `core` |
| Entradas / saídas | IDs → `bytes` (UTF-8 com BOM, `;`, CRLF) e nome de arquivo sugerido |
| Migra de | `EnsaiosCSV.exportar` (`armazenamento.py:121-128`), que passa a ser `raw` |
| Testes | Atuais: `test_dia3::test_simulacao_e_download`. Novos: projeção geral × individual (T02), soma de linhas, campanha vazia, legado sem pressões, concorrência (T09), preservação textual dos números (T12) |
| Etapa | A10 e A11 |

#### `infiltro.modules.dashboard`

| Aspecto | Descrição |
|---|---|
| Responsabilidade | Fronteira HTTP. Traduz requisições para os serviços e as respostas para JSON ou HTML. Só apresenta |
| Classes e funções | Blueprints `pages`, `api`, `downloads`; `register_error_handlers(app)`; `presenters` |
| Dependências permitidas | Flask; serviços de `experiment`, `distribution`, `export`, `devices`, `gateway.simulation_runner` (recebidos via `app.extensions["infiltro"]`) |
| Entradas / saídas | HTTP ↔ chamadas de serviço |
| Migra de | Todas as rotas de `app.py`, com **as mesmas URLs**; `_medicao_json`, `_unidade` e handlers de erro |
| Testes | Todos os de integração atuais (via `app.app.test_client()`). Novos: corpo JSON em 5xx, rotas de download geral e simplificado |
| Etapa | A03 (esqueleto e blueprints com as rotas atuais), A11–A13 |

#### Frontend (`web/`)

O frontend permanece em `web/`. Na A12 e A13, o JavaScript é dividido em módulos ES locais:

- `api-client.js`: chamadas `fetch`;
- `chart-manager.js`: SVG atual, extraído de `infiltrometro.js`;
- `device-view.js`;
- `experiment-controls.js`: encerrar ensaio e campanha.

Também nessa etapa: polling incremental (só linhas novas, com o parâmetro `desde_sequencia` ou `desde_linha`); remoção de `nivel_mm` e do placeholder "Dia 4"; visão geral com as medições de todos os instrumentos da campanha. Continua sem CDN e sem framework novo.

---

## 6. Fluxos principais (propostos)

### 6.1 Ingestão de uma medição (contrato v0 preservado)

1. A ESP (ou o `MockGateway`) envia `POST /api/medicoes` com o payload v0.
2. `dashboard.api` exige `Content-Type: application/json` (415) e passa o dicionário ao `GatewayReceiver`.
3. `GatewayReceiver` valida a estrutura, tipos, NaN/inf, IDs e campos extras (400) e produz uma `Measurement`.
4. `DataRouter` resolve o ensaio com o `ExperimentManager` e confere o vínculo com o infiltrômetro e com o gateway (409). Se o ensaio estiver encerrado e a sequência for nova, responde 409.
5. `MeasurementRepository.write`, sob o lock do ensaio:
   - garante que a recuperação de cauda já ocorreu (ADR-0008) ou levanta `SessionIntegrityError`;
   - consulta o `SequenceIndex`:
     - duplicata idêntica → `duplicada`;
     - valores diferentes → `ConflictError`;
     - nova → `append_row` + `fsync` → atualiza o índice → `gravada`.
6. `dashboard.api` responde `201` (gravada) ou `200` (duplicada), com `sequencias_ausentes`.
   - Em `StorageError` (falha de I/O), responde `503` em JSON, sem gravação confirmada. Ver ADR-0010.
   - Em todos os casos registra log com campanha, ensaio, infiltrômetro e sequência.

### 6.2 Campanha

- **Início pelo painel:**
  1. O operador inicia uma campanha (nome, gateway, infiltrômetros).
  2. O `ExperimentManager` cria a campanha e um ensaio por infiltrômetro, recusando os ocupados.
  3. A ESP descobre os `ensaio_id` em `GET /api/gateways/<id>`, como hoje.
- **Início pela API v0** (`POST /api/ensaios`), sem campo de campanha:
  - o ensaio é associado à campanha ativa do gateway informado;
  - se não houver campanha ativa, ou se `gateway_id` não for informado, é criada uma campanha implícita, marcada `criada_por: "api_v0"` (ADR-0003).
- **Encerramento:** o encerramento da campanha encerra os seus ensaios ativos. O encerramento individual continua disponível.

### 6.3 Download

- **Individual simplificado ou bruto:** o snapshot de um ensaio é feito sob o lock dele (como hoje).
- **Geral:**
  1. `snapshot_many` adquire os locks dos ensaios da campanha em ordem determinística (por `ensaio_id`).
  2. Registra `committed_size()` de cada arquivo, que é o fim da última linha completa.
  3. Libera os locks.
  4. Lê cada arquivo até o tamanho registrado.

  Como os arquivos são *append-only* e a recuperação só remove bytes após a última linha íntegra, o conteúdo até o tamanho registrado é imutável. O resultado é um corte consistente de todos os instrumentos no mesmo instante lógico, sem segurar os locks durante a leitura (ADR-0004).

---

## 7. Mapeamentos

### 7.1 Requisitos × módulos

| Requisito (`CLAUDE.md`) | Módulo(s) | ADR |
|---|---|---|
| Gateway único, N instrumentos | gateway, distribution, devices | 0002, 0006 |
| Três grandezas e metadados de roteamento | core, distribution | 0005 |
| Visão geral e individual | dashboard, devices, export | 0001 |
| CSV geral e individual | export, storage | 0004, 0005 |
| Preservação de histórico e isolamento | storage, experiment | 0003, 0009 |
| Coleta sem navegador | distribution, gateway (`SimulationRunner`) | 0002 |
| Offline | dashboard, `web/` | 0011 |
| N configurável | config, gateway, devices, `selecao.py` | 0006 |
| Deduplicação, conflito, confirmação durável | storage | 0004, 0008 |
| Rejeição estrutural com log | distribution, dashboard.errors | 0010 |
| Sem banco, login ou CDN | todos | 0001, 0011 |

### 7.2 Problemas da A01 × solução proposta

| Problema A01 | Solução | Módulo | ADR | Etapa |
|---|---|---|---|---|
| P-01 CSV geral ausente | `CSVExporter.general` por consolidação | export | 0004, 0005 | A10 |
| P-02 Export só bruto | `individual` simplificado; bruto mantido | export | 0005 | A10, A11 |
| P-03 Sem campanha | `Campaign` + `campanha_id` no metadado do ensaio | experiment | 0003 | A07 |
| P-04 Linha incompleta bloqueia o ensaio | `TailRecovery` | storage | 0008 | A08 |
| P-05 Segundo ensaio ativo via API | regra em `ExperimentManager.start_session` | experiment | 0007 | A07 |
| P-06 500 em HTML, sem log | handlers JSON e log com contexto | dashboard, core | 0010 | A03 (base), A09 |
| P-07 Limite de 4 | IDs configuráveis e séries para qualquer ID | gateway, devices, config | 0006 | A05, A06 |
| P-08 Estado global | `create_app` + fachada | main | 0001, 0012 | A03 |
| P-09 `EnsaiosCSV` sobrecarregada | divisão em storage, devices e experiment | vários | 0001 | A06–A08 |
| P-10 Custo O(total) e lock global | lock por ensaio, cache de resumo por `mtime`/tamanho, polling incremental | storage, devices, `web/` | 0004 | A08, A12, A13 |
| P-11 `nivel_mm` nas telas | retirada das novas visualizações | dashboard, `web/` | 0009 | A04, A13 |
| P-12 Coleta do pytest | `pyproject.toml` | — | 0012 | A03 |
| P-13 Bind 0.0.0.0 | `--host` configurável | `iniciar_painel.py`, config | 0011 | A03, A14 |
| P-14 `registrar` sem lock | descontinuar após migrar `test_dia1` | storage | 0012 | A08 |
| P-15 Threads sem controle | `SimulationRunner` | gateway | 0002 | A05 |
| P-16 Ferramentas e relógio real | Ruff; `clock` injetado | config, testes | 0012 | A03 |
| P-17 Documentação | este documento, ADRs, UML, A15 | docs | — | A02, A15 |

### 7.3 Mapa de regressão R01–R20 × proteção

| R | Comportamento | Proteção durante a migração |
|---|---|---|
| R01 | Contrato `/api/ensaios` e `/api/medicoes` | Rotas migram para o blueprint com as mesmas URLs; `test_dia2::test_validacao` + testes novos dos casos P05 da A01 antes de mover |
| R02 | Confirmação após `fsync` | Teste novo de falha de I/O (`StorageError` → sem 201) antes de extrair `SessionCsvFile` |
| R03, R04 | Deduplicação, conflito, lacunas | `test_duplicatas_concorrentes…` intocado; `SequenceIndex` com testes unitários equivalentes |
| R05 | Encerrado recusa | Testes atuais; regra movida para o `DataRouter` |
| R06 | Vínculos | `test_vinculo…`, `test_gateway` |
| R07 | IDs e caminhos | Testes novos de path traversal (A08, A11) |
| R08 | Layout de `dados/` e legado | `test_ensaio_antigo_continua_legivel`; nenhuma regravação; `_campanhas/` ignorado pelo histórico (teste novo) |
| R09 | BOM e `;` | `test_dia3`; testes do exporter |
| R10 | Online/offline | `test_offline…`, `test_gateway_fica_offline…`; função pura com testes de tabela |
| R11 | `GET /api/gateways/<id>` | `test_gateway` |
| R12 | Encerrar em lote | `test_gateway`; passa a encerrar a campanha do gateway |
| R13 | Simulador pela API | `test_gateway`, `test_selecao…`; `InProcessTransport` usa o mesmo `GatewayReceiver` da rota |
| R14 | Página individual | `test_infiltrometros`; teste de navegador na A13 (Playwright, se autorizado) |
| R15 | Histórico | `test_dia3` |
| R16 | Marcação simulado | `test_gateway` |
| R17 | Snapshot no download | Teste novo derivado da sondagem P10 da A01 |
| R18 | Lançadores | `iniciar_painel.py` sem alteração de interface; teste de fumaça do lançador (A03) |
| R19 | Tema e acessibilidade | Revisão manual e de navegador (A12, A13) |
| R20 | Cauda sem ler tudo | `test_cauda…`, que usa `dados._cauda`: mantido pela fachada |

### 7.4 Estratégia de preservação dos 55 testes

1. **Os testes não mudam de A03 a A07.** A suíte atual é o contrato de regressão. A contagem (55) e o resultado (55 aprovados) são verificados ao fim de cada passo.
2. **A superfície usada pelos testes é mantida pelas fachadas:**
   - `app.app`, `app.dados` (inclusive substituído por `monkeypatch`), `app.simulacoes`, `app.INFILTROMETROS`;
   - `armazenamento.EnsaiosCSV`, com os métodos usados, inclusive os privados `_cauda` e `_arquivo`;
   - `armazenamento.COLUNAS`, `armazenamento.LIMITE_MINIMO_S` e `armazenamento.agora`, também substituído por `monkeypatch` como relógio;
   - `selecao.*`;
   - `simulador.SERIES`, `INFILTROMETROS`, `GATEWAYS`, `leitura_simulada`, `nivel_simulado`, `simular_varios` e a CLI.
3. **O `monkeypatch` continua funcionando:**
   - a fachada `app.py` monta a aplicação com um *provider* que lê `app.dados` a cada requisição (`create_app(…, storage_provider=lambda: sys.modules["app"].dados)`), então substituir `app.dados` continua redirecionando o armazenamento;
   - a fachada `EnsaiosCSV` passa ao repositório um relógio que chama `armazenamento.agora()` em tempo de execução.
4. **Configuração padrão compatível:**
   - a lista padrão de infiltrômetros simulados continua `INF-01..INF-04`, configurável para qualquer N, o que mantém `--equipamentos 9 → erro` e os testes de formulário, que usam `len(INFILTROMETROS)`;
   - o cabeçalho do CSV v0 não muda.
5. **Regra de um ensaio ativo:** a instrumentação da suíte na A02 mostrou que **nenhum** dos 55 testes abre um segundo ensaio ativo no mesmo infiltrômetro. A regra única (ADR-0007) não quebra nenhum teste existente.
6. **Migração futura dos testes** (A08 ou posterior, só com aprovação): substituir `monkeypatch` por fixtures de `create_app(tmp_path)`, com mapeamento 1:1 documentado (teste antigo → teste novo, mesmas asserções). A contagem não pode diminuir.
7. **Execução:** `pyproject.toml` com `pythonpath = ["."]` (A03), para que `pytest` e `python -m pytest` coletem o mesmo conjunto de qualquer diretório.

---

## 8. Plano de migração incremental

Cada passo termina com a suíte completa verde, sem mudança de URL e sem regravar dados.

| Passo | Etapa | Conteúdo | Critério de saída |
|---|---|---|---|
| 1 | A03 | `pyproject.toml` (pytest, Ruff); pacote `infiltro/` com `create_app` e `Settings`; blueprints com as rotas atuais movidas sem mudança de lógica; `app.py` como fachada; logging por módulo | 55/55; `pytest` puro coleta 55; Ruff sem erros novos |
| 2 | A03 | Handlers de erro JSON para `/api` (5xx incluído) | Teste novo de 5xx JSON |
| 3 | A04 | `core` (Measurement, identifiers, exceptions); `GatewayReceiver` extraído de `medir`; dicionário de dados (`docs/data_contract.md`) | Casos P05 da A01 como testes |
| 4 | A05 | `MockGateway`, `SyntheticSeries` para qualquer ID, `GatewayTransport`, `SimulationRunner`; `simulador.py` como fachada | N = 5+ e 50 em teste |
| 5 | A06 | `DeviceRegistry`, `connection_status` | Testes atuais de estado + N grande |
| 6 | A07 | `Campaign`, `Session`, `ExperimentManager`; regra de ensaio ativo única; campanha implícita da API v0 | Segundo ativo via API → 409; legado sem campanha visível |
| 7 | A08 | `SessionCsvFile`, `SequenceIndex`, `MeasurementRepository` (lock por ensaio), `TailRecovery`; fachada `EnsaiosCSV` delegando | Testes de I/O, linha parcial e reinício |
| 8 | A09 | `DataRouter` | Integração A05–A08 |
| 9 | A10–A11 | `CSVExporter` e rotas novas de download | T02, T09, T12 |
| 10 | A12–A13 | Visão geral, JS modular, retirada de `nivel_mm`, polling incremental | Testes de navegador, se o Playwright for autorizado |
| 11 | A14–A15 | Robustez, offline, desempenho com procedimento documentado; README final | Matriz T01–T14 |

---

## 9. Questões pendentes (não decididas)

| Questão | Dono | Impacto na arquitetura |
|---|---|---|
| Protocolo e transporte finais da ESP (HTTP/JSON, MQTT, outro) | Equipe de hardware | Só um novo `GatewayTransport` e um adaptador na fronteira |
| Unidade e referência (absoluta ou manométrica) de cada pressão | Hardware e ciência | Só documentação e contrato v1; nenhuma conversão no software |
| Frequência de envio | Hardware | Parâmetros online/offline (hipótese atual mantida) |
| Sincronização de relógios | Hardware | `tempo_ms` continua relativo ao equipamento; `recebido_em` é o relógio do servidor |
| Como a ESP obtém o `ensaio_id` (consulta ou abertura própria) | Hardware | Ambos suportados pela API v0 |
| ID definitivo do gateway | Hardware | Configuração |
| Contrato v1 (sem `nivel_mm`, com ou sem `campanha_id`) | Responsável e hardware | ADR-0009 |
| Ordem do CSV geral (por instrumento ou por chegada global) | Responsável | ADR-0005 (proposta: por instrumento) |
| Política final para linha incompleta | Responsável | ADR-0008 |

---

## 10. Diagramas

Fontes PlantUML e imagens em [`uml/`](uml/README.md):

- **Casos de uso** (`use_case.puml`): atores Operador e ESP principal, com o `MockGateway` como realização na fase atual.
- **Sequência** (`sequence.puml`): campanha, ingestão em loop com validação, deduplicação e persistência antes da confirmação; consultas, consolidação, downloads e falhas.

Os dois diagramas representam a **arquitetura proposta** e não o código atual.
