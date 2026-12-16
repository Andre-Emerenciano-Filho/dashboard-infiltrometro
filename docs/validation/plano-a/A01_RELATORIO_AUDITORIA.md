# A01 — Relatório de auditoria e baseline

| Item | Valor |
|---|---|
| Atividade | A01 — Auditoria e baseline (plano `docs/PLANO_ATIVIDADES.md`) |
| Data | 15/12/2026, 13:05–13:15 (UTC−3) |
| Branch / commit auditado | `refactor/modular-architecture` @ `517165261208aadc35213c5e5eb4a3c8c4191882` |
| Estado da árvore | Código-fonte idêntico ao commit (`git diff --stat` só mostra `.gitignore`, alterado na implantação do agente). Não versionados: `.claude/`, `CLAUDE.md`, `docs/` |
| Autorização | Responsável, 15/12/2026: "início exclusivo da atividade A01". A refatoração só começa depois da revisão deste relatório |
| Restrições cumpridas | Nenhum arquivo de código, teste, dependência ou diagrama UML foi alterado. Não houve hardware real, commit nem push. A A02 não foi iniciada |

> **Nome do entregável:** o plano previa `docs/validation/baseline.md`. O responsável determinou `docs/validation/plano-a/A01_RELATORIO_AUDITORIA.md`, e pela hierarquia acordada prevalece a decisão do responsável. Este arquivo cumpre os dois papéis (diagnóstico e mapa de regressão).

---

## 1. Objetivo da auditoria

A auditoria serve para estabelecer o estado real do software antes da refatoração. Responde a cinco perguntas:

- O que existe e funciona hoje, com evidência executada?
- Como o código está organizado e onde há acoplamento, duplicação e risco?
- O que deve ser preservado, movido, dividido ou descontinuado?
- Em que pontos a implementação diverge dos requisitos do `CLAUDE.md` e dos diagramas conceituais de `docs/uml/`?
- Qual caminho incremental leva à arquitetura pretendida sem reescrita integral?

Esta é uma auditoria de software com dados simulados. Ela não avalia medições de solo, sensores nem o desempenho físico do instrumento.

## 2. Ambiente e versões utilizadas

| Componente | Versão / valor | Como foi obtido |
|---|---|---|
| Sistema operacional | Linux Mint 22.3, kernel 7.0.0-44-generic x86_64 | `uname -srvm`, `lsb_release -ds` |
| Python | 3.12.3 (`.venv` na raiz do projeto) | `pytest -v`, cabeçalho da sessão |
| Flask / Werkzeug / Jinja2 | 3.1.3 / 3.1.9 / 3.1.6 | `pip freeze`, idêntico ao `requirements.txt` |
| pytest / pluggy | 9.2.0 / 1.7.0 | idem |
| requests | 2.34.2 | idem |
| Navegador / Playwright | Não usados: o Playwright foi adiado por decisão do responsável | — |
| Skills usadas | `proj_infiltro-docs` (invocada para a auditoria documental). `writing-plans`, `systematic-debugging` e `verification-before-completion` foram aplicadas como procedimento (organização em etapas, diagnóstico por evidência da falha de coleta e checagem dos critérios de aceite). `brainstorming` e `requesting-code-review` não foram necessárias: não houve decisão de design nem código produzido | — |

**Evidências brutas** (em [`evidencias_A01/`](evidencias_A01/)):

| Arquivo | Conteúdo |
|---|---|
| `pytest_v_saida.txt` | Saída de `.venv/bin/python -m pytest -v` |
| `pytest_duracoes.txt` | Os 10 testes mais lentos (`--durations=10`) |
| `pytest_puro_coleta_saida.txt` | Falha de coleta do executável `pytest` |
| `sondagem_funcional.py` | Script de sondagem funcional. É um artefato de evidência e não faz parte da suíte nem do aplicativo |
| `sondagem_funcional_saida.txt` | Saída da sondagem |

A sondagem foi executada com:

```bash
TMPDIR=<pasta temporária> .venv/bin/python -I docs/validation/plano-a/evidencias_A01/sondagem_funcional.py "$PWD"
```

Ela aponta o armazenamento para diretórios temporários. Antes e depois de todas as execuções, `ls dados` confirmou que a pasta de dados real não existe e não foi criada.

## 3. Inventário da estrutura atual

```text
.
├── app.py                 326 linhas  rotas Flask, validação HTTP, controle de ensaios, simulação em thread
├── armazenamento.py       346 linhas  EnsaiosCSV: persistência, índice/deduplicação, histórico, online/offline, gateways
├── simulador.py           186 linhas  séries sintéticas INF-01..04, simulação com e sem gateway, CLI
├── selecao.py              76 linhas  seleção de quantidade, gateway e modo de envio (match/case)
├── iniciar_painel.py       65 linhas  lançador: detecta servidor existente, bind local ou 0.0.0.0, abre navegador
├── preparar.sh / abrir-painel.sh / abrir-painel-rede.sh / testar.sh   lançadores Linux
├── windows/*.cmd          lançadores Windows (preservar)
├── requirements.txt       18 pacotes fixados (fonte única de dependências)
├── Plano_Infiltrometros.xlsx   planilha de checklist do histórico do projeto
├── web/index.html         página estática de instruções (não servida pelo Flask)
├── web/templates/         painel.jinja, infiltrometro.jinja, _unidades, _gateways, _selecao
├── web/assets/            painel.css, tema.js, painel.js (56 linhas), infiltrometro.js (151 linhas)
├── tests/                 6 arquivos, 630 linhas, 55 testes
└── dados/                 (não existe neste clone; criado em uso e ignorado pelo Git)
```

### 3.1 Módulos, classes e funções

| Módulo | Elementos públicos | Responsabilidade atual |
|---|---|---|
| `app.py` | `app` (Flask global), `dados` (EnsaiosCSV global), `simulacoes` (lista global), 13 rotas, `ClienteInterno`, `_RespostaInterna`, `_numero`, `_medicao_json`, `_unidade` | Fronteira HTTP (painel e API), validação de payload, regra "um ensaio ativo por infiltrômetro" no painel, simulação em segundo plano, tratamento de erro 404/409 |
| `armazenamento.py` | `EnsaiosCSV` (classe única, cerca de 300 linhas), `Conflito`, constantes do contrato (`CONTRATO`, `CAMPOS_LEITURA`, `COLUNAS`, `COLUNAS_LEGADO`, `ID_INFILTROMETRO`, `ID_GATEWAY`, `ORIGENS`, limites online) | Criação de ensaio e metadados, localização de arquivos, leitura/escrita CSV com `fsync`, índice de sequências (deduplicação e conflito), lacunas, histórico, resumo por infiltrômetro e por gateway, estado online/offline, exportação |
| `simulador.py` | `SERIES`, `INFILTROMETROS`, `GATEWAYS`, `leitura_simulada`, `simular`, `simular_varios`, `simular_gateway`, CLI | Mock da fonte de dados: gera séries sintéticas e envia pela API (HTTP real ou cliente interno) |
| `selecao.py` | `selecionar_equipamentos`, `intervalo_de_envio`, `selecionar_gateway`, `SelecaoInvalida` | Validação de entradas de formulário e CLI |
| `iniciar_painel.py` | `enderecos_rede`, `main` | Inicialização do servidor e descoberta de IPs |
| `web/assets/*.js` | `painel.js` (encerrar ensaio/gateway, polling de estado a cada 5 s), `infiltrometro.js` (polling a cada 3 s, gráficos SVG próprios) | Apresentação |

### 3.2 Rotas HTTP (contrato público atual, v0)

| Método | Rota | Função (`app.py`) |
|---|---|---|
| GET | `/` | `status` (l. 23) |
| GET | `/painel`, `/painel/<uuid>` | `painel` (l. 28) |
| GET | `/painel/infiltrometros/<id>` | `painel_infiltrometro` (l. 51) |
| GET | `/painel/<uuid>/csv` | `baixar_csv` (l. 229) |
| POST | `/painel/simular` | `gerar_simulacao` (l. 170) |
| POST | `/painel/ensaios` | `iniciar_com_equipamento` (l. 202) |
| POST | `/api/ensaios` | `iniciar` (l. 255) |
| POST | `/api/medicoes` | `medir` (l. 280) |
| POST | `/api/ensaios/<uuid>/encerrar` | `encerrar` (l. 323) |
| GET | `/api/ensaios/<uuid>/medicoes` | `medicoes` (l. 121) |
| GET | `/api/infiltrometros`, `/api/infiltrometros/<id>` | l. 79, l. 84 |
| GET | `/api/gateways`, `/api/gateways/<id>` | l. 91, l. 96 |
| POST | `/api/gateways/<id>/encerrar` | l. 109 |
| GET | `/static/<path>` | assets locais |

### 3.3 Formatos persistidos

- **Atual (contrato `v0-provisorio`):** `dados/<infiltrometro_id>/<ensaio_id>.csv`, mais `.json` (metadados: nome, origem, `criado_em`, contrato, `gateway_id`) e `.encerrado` (marcador vazio).
  - CSV em UTF-8 com BOM, separador `;`, terminador CRLF (P02), linhas na ordem de chegada (P14).
  - Colunas, nessa ordem: `recebido_em`, `infiltrometro_id`, `ensaio_id`, `sequencia`, `tempo_ms`, `pressao_ar_kpa`, `pressao_coluna_agua_kpa` e `nivel_mm` (`armazenamento.py:15-16`).
- **Legado (pré-v0):** `dados/<ensaio_id>.csv` com colunas `sequencia;tempo_ms;nivel_mm` e nome em `<ensaio_id>.nome` (`armazenamento.py:17-18`).
  - Continua legível e baixável (P13).
  - Recusa novas medições com `409` (`armazenamento.py:288-289`).

### 3.4 Fluxo de comunicação e armazenamento (como está)

```text
ESP (futura) / simulador CLI ──HTTP──▶ POST /api/ensaios ─▶ EnsaiosCSV.criar ─▶ <id>.csv (cabeçalho) + <id>.json
                                      POST /api/medicoes ─▶ validação em app.medir ─▶ EnsaiosCSV.receber
                                                             └─ lock global → índice por sequência → append + fsync → 201/200/409
Painel "Gerar dados de teste" ─▶ simular_gateway(...) com ClienteInterno (app.test_client) ─▶ mesmas rotas /api
Navegador ─▶ GET /painel, /api/infiltrometros (5 s), /api/ensaios/<id>/medicoes (3 s) ─▶ EnsaiosCSV.historico/consultar
Download ─▶ GET /painel/<id>/csv ─▶ EnsaiosCSV.exportar (cópia do arquivo sob lock)
```

A ESP descobre o `ensaio_id` de cada infiltrômetro em `GET /api/gateways/<id>`, campo `ensaios_ativos`. Esse é o contrato provisório documentado em `app.py:96-106`.

## 4. Mapeamento das funcionalidades existentes

Legenda: **T** = coberto pela suíte existente; **S** = verificado pela sondagem desta auditoria (Pnn, ver `sondagem_funcional_saida.txt`); **L** = só leitura de código.

| Funcionalidade pedida | Situação observada | Evidência |
|---|---|---|
| Simulação da fonte de dados | Implementada. Um gateway (`ESP-01`) intercala as leituras de 1 a 4 infiltrômetros pela mesma API. Existem a CLI, o modo "de uma vez" e o modo tempo real em thread no servidor. As séries são sintéticas, com `round(…, 4)` aplicado ao valor gerado pelo mock (`simulador.py:32-34`) | T (`test_gateway`, `test_selecao_equipamentos`); S P01 (CLI, 3 instrumentos, HTTP real, 6 leituras cada) |
| Recebimento das medições | Implementado. A validação estrutural ocorre na rota. A confirmação `201` só sai depois de `flush` + `fsync` | T (`test_dia2`); S P04, P05; L `armazenamento.py:327-330` |
| Identificação dos infiltrômetros | Pelo `infiltrometro_id` de cada leitura, conferido com o metadado do ensaio. O gateway é conferido quando informado. Qualquer ID válido é aceito pela API | T; S P05 (ensaio de outro infiltrômetro → 409; gateway diferente → 409), P06 |
| Gerenciamento dos experimentos | Por **ensaio por infiltrômetro** (sessão individual). Não há entidade de campanha: o vínculo entre os ensaios criados juntos é implícito (mesmo nome e mesmo gateway). Há encerramento individual e em lote por gateway | T; L `app.py:202-226`, `109-118` |
| Visualização geral | Parcial. O painel principal mostra cartões de gateway e de infiltrômetros (estado, ensaio ativo) e o histórico de ensaios. **Não há gráfico nem tabela com as medições de todos os instrumentos juntos** | L `painel.jinja`; T `test_infiltrometros` |
| Visualização individual | Implementada. A página `/painel/infiltrometros/<id>` traz seletor, indicadores, lista de ensaios, três gráficos SVG e tabela, com atualização a cada 3 s | T (`test_pagina_individual_nao_mistura_infiltrometros`); S P06 (INF-07 → 200) |
| Armazenamento CSV | Implementado, um CSV por ensaio e infiltrômetro, com gravação incremental. A ordem é a de chegada, não a da sequência | T; S P01, P02, P14 |
| Download dos arquivos | **Individual:** implementado (CSV bruto completo, 8 colunas). **Geral:** inexistente | S P02, P03 (nenhuma rota de CSV geral) |
| Duplicatas e retransmissões | Implementado. Reenvio idêntico → `200 duplicada`, inclusive após reinício. Mesma sequência com outro valor → `409`. As lacunas são contadas e não preenchidas | T (`test_duplicatas_concorrentes…`); S P04, P09 (inteiro `101` reconhecido como duplicata de `101.0`) |
| Tratamento de erros | Erros de validação → `400` JSON. Vínculo inválido ou encerrado → `409` JSON. Falha de I/O → `500` em HTML, sem falso sucesso. Linha parcial no fim do CSV → `500` permanente no ensaio. Rejeições não são registradas em log | S P05, P08, P11, P12, P17 |
| Funcionamento offline | Assets locais, sem CDN nem URL externa no HTML. Os gráficos são SVG próprio | S P15; L `grep` em `web/` (único `http://` é o namespace SVG) |
| Coleta sem navegador | Implementada. A ingestão é passiva, por HTTP, e a simulação em tempo real roda em thread no servidor | T (`test_tempo_real_continua_em_segundo_plano`) |
| Estados de comunicação | Implementados. Online/offline por infiltrômetro (3 × mediana dos intervalos, piso de 10 s, padrão de 30 s) e por gateway (online se algum infiltrômetro estiver online) | T (`test_offline_segue_a_frequencia_de_envio`, `test_gateway_fica_offline…`) |
| Histórico | Implementado: lista todos os ensaios (inclusive legados), com download | T (`test_dia3`); S P13 |
| Snapshot em downloads | Consistente: a cópia é feita sob o mesmo lock da escrita. Em 200 downloads concorrentes com escrita contínua não houve linha parcial nem número de colunas errado | S P10 |
| Precisão numérica | Os valores JSON são gravados com `repr` do `float` do Python, sem arredondamento pelo servidor. Inteiros grandes de `tempo_ms` (2^53+n) são preservados. Pressões inteiras são normalizadas para float (`101` → `101.0`): o valor é igual, mas a representação muda | S P09; L `app.py:313-314` |

## 5. Diagnóstico arquitetural

| Princípio alvo (`CLAUDE.md` §3) | Situação atual | Avaliação |
|---|---|---|
| Monólito modular / Package by Feature | Quatro módulos planos na raiz, organizados por camada técnica (rotas, armazenamento), não por funcionalidade. Não há pacote `app/` | Divergente |
| Composition root / factory | `app = Flask(...)` e `dados = EnsaiosCSV()` em nível de módulo (`app.py:15-20`). Os testes substituem `app.dados` por `monkeypatch` | Divergente. Funciona, mas com estado global mutável |
| Rotas sem regra de domínio | `iniciar_com_equipamento` decide "um ensaio ativo por infiltrômetro" (`app.py:217-221`). `encerrar_gateway` itera ensaios. `gerar_simulacao` monta nomes e dispara threads | Parcial |
| Domínio sem Flask | Não há camada de domínio separada. `EnsaiosCSV` mistura modelo, persistência e regras. O simulador usa `ClienteInterno`, que embrulha `app.test_client()` (`app.py:143-160`): a simulação de produção depende do cliente de teste do Flask | Divergente |
| SRP | `EnsaiosCSV` acumula sete responsabilidades: arquivos, metadados, índice de deduplicação, histórico, estado online, agregação por gateway e exportação | Divergente (classe grande, mas legível) |
| Fonte centralizada de dados | Atendida: tudo entra por `POST /api/medicoes`, e o simulador também passa pela API | Conforme |
| N dinâmico | **API:** sem limite (7 IDs aceitos, P06). **Painel e simulador:** limite prático de 4, porque `SERIES` tem 4 entradas e o seletor vai de 1 a `len(INFILTROMETROS)` (`simulador.py:19-26`, `_selecao.jinja:10`); o painel recusa 5 (P06) | Parcial |
| Armazenamento individual | Atendido: CSV por infiltrômetro e ensaio, com confinamento de caminho por regex de ID e UUID | Conforme |
| Consolidação geral | Inexistente | Ausente |
| Exportação dos CSVs | Só o individual bruto. Não existem o export com as 3 grandezas nem o export geral | Parcial |
| Isolamento de falhas | Um CSV corrompido afeta só o seu ensaio (P12: as outras rotas seguem `200`). Porém, um **lock global único** serializa toda a I/O de todos os ensaios (`armazenamento.py:54`), e o `historico()` relê todos os arquivos a cada consulta | Parcial |
| Logging por módulo | Só `logging.exception` no logger raiz (`app.py:167`). Não há `getLogger(__name__)` nem log de rejeições | Divergente |
| Frontend modular | Dois scripts por página, sem módulos (`ApiClient`, `ChartManager`), mas sem lógica de domínio e sem CDN | Parcial |

**Avaliação geral:** o código é pequeno (cerca de 1.000 linhas de Python), coeso por arquivo, testado e cumpre as garantias críticas de integridade (confirmação após `fsync`, idempotência, conflito, isolamento de caminhos). Os problemas são sobretudo estruturais e de requisitos ausentes, não de correção do núcleo. **Uma reescrita integral não se justifica.** A refatoração incremental com testes de caracterização é viável.

### 5.1 Acoplamento e duplicação

| Ponto | Local | Observação |
|---|---|---|
| Validação de ID e nome duplicada | `app.py:210`, `app.py:266` | A mesma regra de nome (1 a 80 caracteres imprimíveis) aparece em dois lugares |
| `situacao()` duplicada em JS | `painel.js` e `infiltrometro.js` | Mesma função nos dois arquivos |
| Tabela de medições duplicada | `painel.jinja` (tabela do ensaio) e `infiltrometro.jinja:75-77`, além do JS | Três implementações da mesma tabela |
| Iteração do simulador duplicada | `simular` e `simular_gateway` | Abertura, envio e encerramento repetidos |
| Leituras repetidas do disco | `painel()` chama `historico()` três vezes por requisição (direta e via `infiltrometros()` e `gateways()`) | Custo O(dados totais) × 3 |
| Simulador ↔ app | `app.py` importa `GATEWAYS` e `INFILTROMETROS` do simulador | A lista de equipamentos "conhecidos" vem do mock |

### 5.2 Dependências

O `requirements.txt` não tem pacote desnecessário em produção. O `requests` é usado pelo simulador, pelo lançador e pelos testes. O `pytest` e suas dependências (`iniconfig`, `pluggy`, `packaging`, `Pygments`) estão na mesma lista de produção. Separá-los em grupo de desenvolvimento é recomendável na A03, sem mudar versões. O `colorama` só tem uso no Windows. O `preparar.sh` executa `pip install --upgrade pip`, o que torna a versão do pip não fixada.

## 6. Resultados dos testes

Comando pedido, executado na raiz:

```bash
.venv/bin/python -m pytest -v
```

| Métrica | Resultado |
|---|---|
| Coletados | **55** (igual à referência anterior) |
| Aprovados | **55** |
| Reprovados | **0** |
| Ignorados / xfail / avisos | **0 / 0 / 0** |
| Tempo | **7,63 s** (repetições: 7,62 s, 7,65 s, 7,78 s) |
| Mensagens de erro | Nenhuma |
| Teste mais lento | `test_tempo_real_continua_em_segundo_plano`: 4,02 s, porque usa o relógio real (`sleep` de 1 s entre leituras) |

Saída completa em `evidencias_A01/pytest_v_saida.txt`.

### 6.1 Por que `pytest` falha e `python -m pytest` funciona

**Sintoma.** `.venv/bin/pytest --collect-only` falha com `ModuleNotFoundError: No module named 'app'` nos 6 arquivos de teste. `.venv/bin/python -m pytest` coleta os 55.

**Causa (verificada):**
1. Os testes importam módulos da raiz (`import app`, `from armazenamento import …`).
2. Não há `tests/__init__.py`, `conftest.py` na raiz nem configuração do pytest (`pytest.ini`, `pyproject.toml`, `setup.cfg`, `tox.ini`). No modo de importação padrão (`prepend`), o pytest insere em `sys.path` apenas o diretório do arquivo de teste, `tests/`, e não a raiz.
3. `python -m` insere o **diretório de trabalho atual** em `sys.path[0]`. Por isso funciona quando executado da raiz, que é o que `testar.sh` faz com `cd` antes.

**Provas:**

| Execução | Resultado |
|---|---|
| `pytest -o pythonpath=.` | 55 coletados |
| `PYTHONPATH=. pytest` | 55 coletados |
| `python -m pytest <raiz>/tests` executado fora da raiz | Falha igual ao `pytest` puro |

Ou seja, mesmo o `python -m pytest` depende do diretório corrente.

**Solução proposta (A03, não aplicada):** criar `pyproject.toml` com `[tool.pytest.ini_options]`, `pythonpath = ["."]` e `testpaths = ["tests"]`. Isso também atende à preferência do `CLAUDE.md` §5 por `pyproject.toml`. Quando o código migrar para o pacote `app/`, a configuração passa a apontar para ele.

### 6.2 Lacunas da suíte

Não há testes para os seguintes cenários (comparação com a matriz T01–T14 do plano):

| Cenário | Matriz |
|---|---|
| Falha de I/O sem falso sucesso | T06 (verificado só pela sondagem P11) |
| Linha parcial ou recuperação após queda | T07 (P12) |
| N maior que 4 | T01 (P06) |
| CSV geral e correspondência geral × individual | T02 (inexistente) |
| Segundo ensaio ativo via API | P07 |
| Download durante coleta | T09 (P10) |
| Logs emitidos | — |
| Campanha nova sem mistura | T10 |
| Projeção de `nivel_mm` fora das novas visualizações | T14 |

Além disso, `test_tempo_real…` depende do relógio real, contra a recomendação de relógio controlável do `CLAUDE.md` §5.

## 7. Problemas identificados

| ID | Problema | Evidência |
|---|---|---|
| P-01 | Não existe CSV geral nem rota de download geral. O requisito obrigatório "download CSV geral e de cada infiltrômetro" não é atendido | S P03. Única rota: `/painel/<uuid>/csv` (`app.py:229`) |
| P-02 | O export individual é o CSV bruto com 8 colunas (inclui `recebido_em`, `ensaio_id` e o legado `nivel_mm`). O formato-alvo é de 3 grandezas | S P02. `armazenamento.py:121-128` |
| P-03 | Não há entidade de campanha. Os ensaios de vários instrumentos iniciados juntos não ficam ligados por um identificador comum. Isso impede consolidar "a campanha" e separar campanhas de forma determinística | L `app.py:222-223`, `armazenamento.py:80-84` |
| P-04 | Uma linha parcial no fim do CSV (queda de energia durante o `write`) bloqueia o ensaio: toda medição seguinte retorna `500`, porque `_indice` falha ao converter. Não há procedimento documentado de recuperação | S P12. `armazenamento.py:284-295` |
| P-05 | A API permite um segundo ensaio ativo no mesmo infiltrômetro (`201`), enquanto o painel o recusa (`409`). `GET /api/gateways` informa à ESP apenas o mais recente, mas o antigo continua aceitando leituras. O README afirma `409` sem distinguir os dois caminhos | S P07. `app.py:255-277` contra `app.py:217-221` |
| P-06 | Falha de I/O responde `500` em HTML, sem corpo JSON e sem log com contexto (módulo, ensaio, infiltrômetro, sequência). Rejeições `400` e `409` não são registradas | S P11, P17. `app.py:235-243` |
| P-07 | Limite prático de 4 infiltrômetros no painel e no simulador. Os infiltrômetros "conhecidos" vêm de `SERIES` do mock | S P06. `simulador.py:19-26`, `selecao.py:18`, `_selecao.jinja:10` |
| P-08 | Estado global mutável e composição em nível de módulo (`app`, `dados`, `simulacoes`). Não há factory | `app.py:15-20` |
| P-09 | `EnsaiosCSV` com responsabilidades demais (ver §5) | `armazenamento.py:44-346` |
| P-10 | Custo de leitura O(total de linhas) por consulta. Com 20 ensaios × 5.000 linhas: `/api/infiltrometros` levou 0,14 s e `/painel`, 0,43 s, chamados a cada 5 s pelo navegador. O lock global faz a ingestão esperar essas leituras. O polling individual devolve o ensaio inteiro a cada 3 s | S P16. `armazenamento.py:135-154`, `infiltrometro.js:135-151` |
| P-11 | `nivel_mm` continua no contrato, no CSV e nas visualizações (indicador "Último nível gravado" e gráfico de nível). Há um placeholder obsoleto, "Gráfico previsto para o Dia 4", na página do ensaio | `painel.jinja:36`, `painel.jinja:107`, `infiltrometro.jinja:62-63` |
| P-12 | A coleta de testes depende do diretório corrente (§6.1) | `evidencias_A01/pytest_puro_coleta_saida.txt` |
| P-13 | O modo rede faz bind em `0.0.0.0` (todas as interfaces), não só na interface da rede de campo. Não há login, o que está documentado | `iniciar_painel.py:55` |
| P-14 | `EnsaiosCSV.registrar` escreve sem lock e sem `fsync`. Só os testes o usam | `armazenamento.py:272-278`, `tests/test_dia1.py:19` |
| P-15 | Thread de simulação `daemon` sem cancelamento. A lista `simulacoes` cresce sem limite | `app.py:20`, `app.py:191-194` |
| P-16 | Ferramentas ausentes: Ruff, `pyproject.toml`, configuração de logging. Testes com relógio real | §6.2 |
| P-17 | Lacunas documentais (ver §11) | README, `docs/` |

## 8. Classificação de criticidade

Critérios usados:

- **Crítica:** perda ou corrupção silenciosa de dado.
- **Alta:** requisito obrigatório ausente, ou risco de bloqueio da coleta.
- **Média:** desvio de arquitetura ou de regra que afeta manutenção, diagnóstico ou escala.
- **Baixa:** melhoria localizada.

| ID | Criticidade | Impacto | Justificativa |
|---|---|---|---|
| P-04 | **Alta** | Coleta de um instrumento interrompida até intervenção manual | Não há perda silenciosa (o erro é explícito e os outros ensaios seguem), mas a queda de energia é um cenário realista em campo |
| P-01 | **Alta** | Requisito obrigatório ausente | Download geral exigido pelo `CLAUDE.md` §2 |
| P-03 | **Alta** | Base para consolidação geral e para separar campanhas | Bloqueia P-01 de forma determinística |
| P-05 | **Média-alta** | Leituras podem se dividir entre dois ensaios ativos | Depende do comportamento da ESP. Regra inconsistente entre painel e API |
| P-02 | Média | Formato de export diferente do alvo | Exige migração com compatibilidade (manter o export bruto) |
| P-06 | Média | Diagnóstico de campo difícil. Clientes recebem HTML em vez de JSON | Viola `CLAUDE.md` §4 e §5 (log com contexto) |
| P-07 | Média | N limitado no painel e no simulador | Viola "sem limite arbitrário de quatro" |
| P-10 | Média | Latência crescente com o histórico e disputa de lock com a ingestão | Não é problema no volume atual, mas cresce linearmente |
| P-11 | Média | Campo legado em destaque nas visualizações novas | `CLAUDE.md` §2 |
| P-08, P-09 | Média | Manutenção e testabilidade | Alvo da A03 |
| P-12, P-16 | Baixa | Ergonomia de testes e ferramentas | Alvo da A03 |
| P-13 | Baixa | Exposição de rede | Mitigado pela rede de campo isolada. Revisar na A14 |
| P-14, P-15 | Baixa | Código de uso restrito | Descontinuar ou proteger |
| P-17 | Média | Reprodutibilidade e rastreabilidade científica | §11 |

Não foi encontrado problema **crítico**: não houve perda nem corrupção silenciosa de dados nos cenários executados.

## 9. Evidências e referências aos arquivos e linhas

As referências de linha valem para o commit `5171652`. A tabela abaixo liga cada sondagem ao código correspondente.

| Sondagem | Cenário | Resultado observado | Código |
|---|---|---|---|
| P01 | CLI, 3 instrumentos via ESP-01, HTTP real | Código de saída 0. Três CSVs com 6 linhas cada, um ID por arquivo | `simulador.py:114-151` |
| P02 | Formato do download | `200 text/csv`, BOM, `;`, CRLF, 8 colunas | `app.py:229-232`, `armazenamento.py:73-77` |
| P03 | CSV geral | Nenhuma rota. Quatro tentativas retornaram `404` | — |
| P04 | Reenvio, conflito, reinício | `201 gravada`, `200 duplicada`, `409`, `200 duplicada` após reinício. Lacuna informada | `armazenamento.py:297-335` |
| P05 | 13 payloads inválidos, incluindo `NaN`/`Infinity` literais | Todos `400`/`409`/`415`, sem linha gravada | `app.py:280-310` |
| P06 | 7 IDs pela API; 5 pelo painel | API aceita os 7. Painel recusa 5 (`Escolha de 1 a 4`) | `selecao.py:18-46` |
| P07 | Segundo ensaio ativo | API `201`, painel `409`. Gateway lista só um | `app.py:217-221`, `255-277` |
| P08 | Encerrado, vazio, inexistente | `409`, `409`, `404` | `armazenamento.py:121-128`, `322-323` |
| P09 | Precisão | `101.30000000000001`, `1e-07`, `-0.0`, `5e-324` e `1.7976931348623157e+308` preservados; `101` → `101.0` | `app.py:313-314` |
| P10 | 200 downloads durante escrita contínua | Nenhum erro de formato | `armazenamento.py:121-128` |
| P11 | CSV somente leitura | `500 text/html`, nenhuma linha extra. Após restaurar a permissão, `201` | `armazenamento.py:327-330`, `app.py:235-243` |
| P12 | Linha parcial no fim | `/api/medicoes` → `500`; `/painel` e `/api/infiltrometros` → `200` | `armazenamento.py:284-295` |
| P13 | Ensaio legado | Painel `200`, CSV com cabeçalho legado | `armazenamento.py:17-18`, `107-119` |
| P14 | Chegada 3, 1, 2 | Gravado como 3, 1, 2 | `armazenamento.py:327-328` |
| P15 | Assets | 4 × `200`, sem URL externa | `web/assets/` |
| P16 | 20 × 5.000 linhas | 0,14 s / 0,14 s / 0,43 s | `armazenamento.py:135-154` |
| P17 | Logs | Só os três `500` geraram `ERROR`. Nenhum `400`/`409` registrado | `app.py:167`, `235-243` |

## 10. Funcionalidades que devem ser preservadas (mapa de regressão)

Cada item deve ter teste de caracterização **antes** de ser movido na refatoração. A coluna "Teste atual" indica o que já protege o comportamento.

| # | Comportamento | Teste atual | Ação na refatoração |
|---|---|---|---|
| R01 | Contrato `POST /api/ensaios` e `POST /api/medicoes` (campos, tipos, códigos 201/200/400/409/415) | `test_dia2::test_validacao`, `test_gateway` | **Manter** (adaptador para a nova fronteira) |
| R02 | Confirmação só após `flush` + `fsync` | Indireto | **Manter**, com teste explícito de falha de I/O |
| R03 | Deduplicação por sequência, inclusive após reinício; conflito `409` | `test_duplicatas_concorrentes…` | **Manter**. Mover para o storage ou distribution |
| R04 | Lacunas contadas e nunca preenchidas | idem | **Manter** |
| R05 | Ensaio encerrado recusa novas leituras, mesmo após reinício | `test_dia2`, `test_dia3` | **Manter** |
| R06 | Vínculo infiltrômetro × ensaio × gateway | `test_vinculo…`, `test_gateway` | **Manter** |
| R07 | Validação e confinamento de IDs (regex, UUID) | `test_validacao`, `test_infiltrometro_inexistente…` | **Manter** em `core` |
| R08 | Layout `dados/<id>/<ensaio>.csv` + `.json` + `.encerrado`; formato legado legível | `test_ensaio_antigo_continua_legivel` | **Manter** (caminho legado até migração aprovada) |
| R09 | CSV UTF-8 com BOM e `;` | `test_dia3` | **Manter** |
| R10 | Estado online/offline (infiltrômetro e gateway) | `test_offline…`, `test_gateway_fica_offline…` | **Mover** para serviço próprio |
| R11 | `GET /api/gateways/<id>` com `ensaios_ativos` (descoberta pela ESP) | `test_gateway` | **Manter** até definição do contrato de hardware |
| R12 | Encerramento em lote por gateway | `test_gateway` | **Manter**. Pode virar "encerrar campanha" |
| R13 | Simulador pela mesma API (CLI e painel, de uma vez e em tempo real, sem navegador) | `test_selecao_equipamentos`, `test_gateway` | **Mover** para `gateway/MockGateway`. Remover a dependência de `app.test_client` |
| R14 | Página individual com gráficos SVG e polling | `test_infiltrometros` | **Manter** o SVG. Modularizar o JS |
| R15 | Histórico com download | `test_dia3` | **Manter** |
| R16 | Marcação "simulado" (`origem`) | `test_gateway` | **Manter**. Base para não misturar simulado e real |
| R17 | Snapshot consistente no download | (sondagem P10) | **Manter**, com teste |
| R18 | Lançadores Linux e Windows, `--rede`, `--porta`, detecção de servidor ativo | Parcial | **Manter** |
| R19 | Tema escuro e acessibilidade básica (skip link, `aria-live`) | — | **Manter** |
| R20 | Leitura da cauda sem carregar o arquivo inteiro | `test_cauda_le_arquivo_grande…` | **Manter** |

**Classificação dos componentes:**

- **Manter:** `selecao.py`, como validação de UI e CLI, sem o limite de 4.
- **Dividir:**
  - `armazenamento.py` em repositório CSV, índice e deduplicação, status e consultas.
  - `app.py` em blueprints (`dashboard`, `api` de ingestão, `export`) e em factory.
- **Mover:** `simulador.py` para `modules/gateway`, como `MockGateway` e CLI.
- **Descontinuar:**
  - `EnsaiosCSV.registrar` (P-14), depois de migrar o teste que o usa.
  - Placeholder "Dia 4" (P-11).
  - `nivel_mm` das novas visualizações, preservando o histórico.
  - Lista `simulacoes` global (P-15).
- **Avaliar:** `web/index.html`, página estática que não é servida pelo Flask. Manter só se o responsável quiser.

## 11. Diagnóstico documental

Auditoria feita com a skill `proj_infiltro-docs`. O README não foi alterado.

**Pontos fortes do README atual:**

- Instruções de instalação e execução para Linux e Windows, completas e testáveis.
- Contrato da API v0 detalhado, com tabela de códigos de resposta.
- Política de reenvio e lacunas explícita.
- Unidades e referências marcadas como "a confirmar".
- Troubleshooting útil.
- Todos os 16 links relativos apontam para arquivos existentes.

**Lacunas:**

| Tema | Lacuna | Severidade |
|---|---|---|
| Reprodutibilidade | As evidências ficam embutidas no README ("Registro metodológico"), sem commit, comando exato nem ambiente de cada resultado. Há resultados de navegador não reproduzíveis por comando. "No Windows… 5 passed" é histórico e não foi reverificado | Média |
| Rastreabilidade | Não há `docs/validation/` anterior a esta atividade, nem `CHANGELOG.md` ou ADRs. A referência a "Dia 1–4" e à planilha `Plano_Infiltrometros.xlsx` não se liga ao novo plano A01–A15 | Média |
| Arquitetura | Não há `docs/architecture.md`. O README não vincula `docs/uml/README.md`, contrariando o `CLAUDE.md` §7 | Média |
| Contrato de dados | Não há `docs/data_contract.md` com dicionário formal. Faltam: separação grandeza × metadado, terminador CRLF, ordem de linhas por chegada, representação decimal (`repr` do float; inteiros viram `.0`) e política para linha parcial | Média |
| Metodologia de testes | Lista de arquivos de teste sem a matriz T01–T14 e sem as lacunas da §6.2 | Baixa |
| Limitações | Não menciona o limite de 4 no painel, a ausência de CSV geral, o segundo ensaio ativo via API (P-05) nem o bind em `0.0.0.0` | Média |
| Referências | Não cita a referência instrumental BEST (bestsoilhydro.net), nem licença, autoria ou `CITATION.cff`. Isso está correto enquanto não houver confirmação, mas a ausência não é declarada | Média |
| Coerência UML | O README não referencia os diagramas. Os diagramas são conceituais (alvo) e estão marcados como tal em `docs/uml/README.md` | Baixa |
| Dados pessoais | O README cita uma pessoa pelo nome ("alinhados com Anthony") como ponto de decisão. Revisar se isso deve constar num documento público | Baixa |
| Precisão de afirmações | "Um infiltrômetro que já tem ensaio ativo não ganha outro (resposta 409)" vale só para o painel (P-05) | Média |

## 12. Divergências em relação aos requisitos e aos diagramas UML

| Elemento do UML / requisito | Implementação atual | Divergência |
|---|---|---|
| Caso de uso "Iniciar coleta" / "Finalizar coleta" (campanha) | Início por infiltrômetro (painel ou API). Fim individual ou por gateway | Não existe campanha global. O "encerrar por gateway" é o equivalente mais próximo |
| "Listar infiltrômetros" | `GET /api/infiltrometros` e cartões no painel | Conforme |
| "Visualizar dados gerais" | Só estado e histórico | Faltam as medições consolidadas |
| "Visualizar dados individuais" | Página por infiltrômetro | Conforme |
| "Baixar CSV geral" | Inexistente | Ausente |
| "Baixar CSV individual" | CSV bruto do ensaio | Formato difere do alvo (P-02) |
| "Receber medições" «include» "Identificar infiltrômetro" | `medir` → `receber`, conferindo o ID | Conforme no comportamento. Componentes não separados |
| Sequência: `ExperimentManager`, `GatewayReceiver`, `DataRouter`, `DeviceManager`, `CSVRepository`, `CSVExporter` | `app.py` (rotas) + `EnsaiosCSV` | Nenhum desses componentes existe isoladamente |
| Sequência: "Persistência confirmada" antes do ACK | `fsync` antes do `201` | Conforme |
| Sequência: snapshot consistente para download durante a coleta | Cópia sob lock | Conforme para o individual. Não se aplica ao geral (inexistente) |
| Sequência: falha de persistência → diagnóstico | `500` HTML sem diagnóstico | Parcial (P-06) |
| Requisito: N configurável sem limite de 4 | API sem limite; painel e simulador limitados a 4 | Parcial (P-07) |
| Requisito: export individual com 3 grandezas e geral com 3 grandezas + `infiltrometro_id` | Export bruto de 8 colunas | Divergente |
| Requisito: `nivel_mm` fora das novas visualizações | Exibido | Divergente (P-11) |
| Requisito: logging com contexto | Ausente | Divergente (P-06) |

## 13. Proposta de refatoração incremental

**Princípio:** mover sem mudar o comportamento, protegido por testes de caracterização. Cada passo termina com a suíte verde e o contrato v0 intacto. Nenhuma etapa reescreve o núcleo de persistência, que já é correto: ele é dividido.

| Etapa do plano | Passo | Resolve |
|---|---|---|
| A03 | `pyproject.toml` (pytest `pythonpath`, Ruff); pacote `app/` com `create_app(config)` e injeção do repositório; `app.py` raiz vira um wrapper fino que exporta `app`, para os lançadores e testes continuarem funcionando; logging por módulo | P-08, P-12, P-16 |
| A03 | Caracterização dos comportamentos R01–R20 que ainda não têm teste (falha de I/O, linha parcial, download concorrente, N > 4 via API) | Base de regressão |
| A04 | `core/measurement.py` (dataclass imutável) e validação extraída de `medir`; dicionário de dados; política para linha parcial (ADR); handler JSON para `500`; decisão sobre `nivel_mm` (aceitar e ignorar nas novas projeções, ou manter opcional) | P-02 (contrato), P-04 (decisão), P-06, P-11 |
| A05 / A06 | `MockGateway` a partir do simulador, com N configurável e séries geradas para qualquer ID; lista de dispositivos desacoplada de `SERIES`; remoção da dependência de `app.test_client` (chamada direta ao serviço de ingestão) | P-07, P-09 |
| A07 | Entidade de campanha associada aos ensaios existentes (metadado adicional, sem reescrever CSV); regra "um ensaio ativo por infiltrômetro" no domínio, valendo para API e painel | P-03, P-05 |
| A08 | `CSVRepository` extraído de `EnsaiosCSV` (escrita, índice, recuperação de linha parcial conforme o ADR); lock por ensaio em vez de global; cache do histórico por `mtime` | P-04, P-10, P-14 |
| A09 | `DataRouter` / `GatewayReceiver` entre a rota e o repositório | Arquitetura alvo |
| A10 / A11 | `CSVExporter`: individual com 3 grandezas, geral consolidado por snapshot dos individuais com ordem determinística, export bruto legado mantido; rotas novas sem quebrar `/painel/<id>/csv` | P-01, P-02 |
| A12 / A13 | Visão geral com medições de todos; JS modular (`ApiClient`, `ChartManager`); polling incremental (só as linhas novas); remoção do placeholder | P-10, P-11 |
| A14 | Bind restrito à interface de campo (opção), testes offline e de robustez T01–T14 | P-13 |

**O que não fazer:**

- Não criar interfaces para cada classe.
- Não introduzir banco de dados nem fila.
- Não trocar o Flask nem o SVG próprio.
- Não regravar CSVs históricos.

## 14. Recomendações para a atividade A02

Decisões a registrar em ADR, cada uma com alternativas e marcada como "proposta" até a aprovação:

1. **Campanha × ensaio:** propor "ensaio" como a sessão individual atual e "campanha" como agrupador novo em metadado, com compatibilidade para os ensaios sem campanha.
2. **Fonte única:** confirmar o CSV individual como fonte persistente, o que já é o caso hoje, e o CSV geral gerado por consolidação, sem dupla escrita.
3. **Formato de export:** definir colunas e ordem do individual (3 grandezas) e do geral (3 + `infiltrometro_id`), mantendo o export bruto como "legado/diagnóstico".
4. **`nivel_mm`:** política de descontinuação nas novas coletas, preservando o histórico.
5. **Registro de instrumentos:** automático (qualquer ID válido, como faz a API hoje) ou por seleção (como o painel). Política de N.
6. **Um ensaio ativo por infiltrômetro:** regra única no domínio (P-05).
7. **Recuperação de linha parcial (P-04):** opções a comparar:
   - truncar a última linha incompleta na abertura, registrando em log e preservando cópia;
   - ignorar a linha no índice;
   - bloquear e exigir intervenção.
   A decisão é científica e operacional, e cabe ao responsável.
8. **Formato de erro e logging:** JSON para `4xx`/`5xx`; campos de contexto no log.
9. **Fronteira de rede:** bind configurável (P-13).
10. **UML:** produzir `use_case.puml` e `sequence.puml` (já registrado no plano). Refletir a campanha e marcar o que é hipótese de hardware.

## 15. Limitações da auditoria

- **Navegador:** não houve teste de interface com navegador (Playwright adiado por decisão do responsável). A interface foi verificada pelo HTML renderizado, pelo cliente de teste do Flask e por HTTP local. O comportamento do JavaScript (polling, gráficos) foi lido, mas não executado.
- **Escopo de execução:** só dados simulados, uma máquina Linux e um processo. Windows, rede Wi-Fi, ESP32 e múltiplos processos não foram testados.
- **Medição de desempenho (P16):** execução única, nesta máquina, com volume sintético. Serve como ordem de grandeza, não como benchmark.
- **Falha de I/O:** simulada só por permissão de arquivo. Disco cheio e falha de `fsync` não foram reproduzidos.
- **Linha parcial:** simulada escrevendo diretamente no arquivo, não por queda real de energia.
- **Varredura de código:** revisão manual completa dos arquivos Python, templates e JS. Não houve análise estática automatizada (Ruff ausente até a A03).
- **Comando da suíte:** a suíte foi executada também com `-p no:cacheprovider` e `-rA` em execuções adicionais, para não depender de cache. O resultado (55 aprovados) foi igual ao do comando pedido.

## 16. Checklist dos critérios de aceite

Critérios do plano (A01) e determinações do responsável:

| Critério | Situação | Evidência |
|---|---|---|
| Inspecionar branch, commit, status, README, dependências, scripts, API, armazenamento, frontend e testes | Atendido | §2, §3, §5, §11 |
| Mapear acoplamento e duplicação | Atendido | §5.1 |
| Executar a suíte em Linux/venv sem assumir que passa | Atendido: 55/55 | §6, `pytest_v_saida.txt` |
| Simular 2 ou mais instrumentos e testar downloads e histórico | Atendido (3 e 7 instrumentos, downloads, histórico e legado), com dados temporários | P01, P02, P06, P10, P13 |
| Inventariar rotas, campos, arquivos, formatos legados, comportamento geral/individual e política de reenvio | Atendido | §3.2, §3.3, §4 |
| Identificar o que manter, mover, dividir ou descontinuar | Atendido | §10 |
| Verificar a existência de CSV geral | Atendido: não existe | P03 |
| Investigar `pytest` × `python -m pytest` sem corrigir | Atendido | §6.1 |
| Diagnóstico com referência ao commit e mapa de regressão | Atendido | Cabeçalho, §10 |
| Alterações do usuário preservadas; sem mudança em código, testes, dependências e UML | Atendido | `git diff --stat` só mostra `.gitignore` (da implantação); `docs/uml/` intacto |
| Auditoria documental sem reescrever o README | Atendido | §11 |
| Classificação por criticidade e impacto | Atendido | §8 |
| Status no plano atualizado com evidência | Atendido | `PLANO_ATIVIDADES.md`, A01 e registro de execução |
| Não avançar para a A02 | Atendido | — |

**Status proposto:** todos os critérios verificáveis pelo agente foram atendidos com evidência. No plano, a A01 fica como `[~]` (critérios atendidos, aguardando revisão do responsável). Muda para `[x]` após a aprovação deste relatório, já que a refatoração depende dessa revisão.

**Próxima atividade desbloqueada após aprovação:** A02 — Arquitetura, UML e decisões. Não iniciada.
