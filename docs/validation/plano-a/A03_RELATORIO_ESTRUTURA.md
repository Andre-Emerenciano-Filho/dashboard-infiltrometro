# A03 — Estrutura modular, ambiente e ferramentas

- **Data:** 15/12/2026.
- **Branch e commit:** `refactor/modular-architecture` @ `5171652`, sem commits novos. A árvore está suja, com as mudanças descritas abaixo.
- **Ambiente:** Linux 7.0.0-44-generic, Python 3.12.3 (`.venv`), Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7.
- **Autorização:** mensagem do responsável de 15/12/2026, que pede a execução da A03 "conforme … a arquitetura aprovada" (A02).
- **Status:** [~] critérios atendidos; aguardando revisão do responsável.

## Escopo executado

Passos 1 e 2 do plano de migração (`docs/architecture.md` §8): pacote, factory, configuração, logging, ferramentas e erros 5xx em JSON na API.

| Arquivo | Mudança |
|---|---|
| `infiltro/main.py` | `create_app(storage_provider, settings, simulations)`, o composition root |
| `infiltro/config.py` | `Settings` (com os padrões idênticos aos anteriores) e `configure_logging` |
| `infiltro/modules/dashboard/pages.py` | Rotas HTML movidas de `app.py` sem mudança de lógica nem de URL |
| `infiltro/modules/dashboard/api.py` | API v0 movida de `app.py` sem mudança de lógica nem de URL |
| `infiltro/modules/dashboard/errors.py` | 404 e 409 como antes; 500 agora em JSON (`codigo: erro_interno`) nas rotas `/api`, com log de contexto; nas páginas continua em HTML |
| `infiltro/modules/dashboard/simulation.py` | `ClienteInterno` e thread de simulação movidos; o log da falha agora informa gateway e equipamentos |
| `infiltro/modules/dashboard/runtime.py` | Dependências de cada aplicação (armazenamento por provedor, configuração e lista de simulações) |
| `app.py` | Reduzido a uma fachada de 28 linhas que mantém `app`, `dados` (substituível por `monkeypatch`), `simulacoes`, `INFILTROMETROS`, `GATEWAYS` e `LEITURAS_PERMITIDAS` |
| `web/templates/*.jinja` | Só os nomes de endpoint no `url_for` mudaram (`pages.*`), porque as rotas passaram para blueprints. URLs e HTML gerado continuam iguais |
| `iniciar_painel.py` | Chama `configure_logging()`. A interface de linha de comando não mudou |
| `pyproject.toml` | Configuração do pytest (`pythonpath`, `testpaths`) e do Ruff. Não declara dependências |
| `requirements-dev.txt` | `-r requirements.txt` + `ruff==0.17.7`, instalado na `.venv` |
| `.editorconfig`, `.gitignore` | Regras básicas de edição; `.ruff_cache/` ignorado |
| `tests/infiltro/test_app_factory.py` | 7 testes novos, escritos antes da implementação (falhavam na coleta) |

**Não foram alterados:**

- `armazenamento.py`, `simulador.py` e `selecao.py`;
- os 6 arquivos de teste existentes;
- `requirements.txt`;
- os scripts `.sh` e `.cmd`;
- o formato dos dados.

## Comandos e resultados

| Comando (na raiz) | Resultado |
|---|---|
| `.venv/bin/pytest -q` | 62 passed (55 originais + 7 novos). Antes da A03, falhava na coleta |
| `.venv/bin/python -m pytest -q` | 62 passed |
| `cd tests && ../.venv/bin/pytest -q` | 62 passed |
| `./testar.sh` | 62 passed |
| `.venv/bin/ruff check .` | 2 ocorrências, ambas anteriores à A03 (ver Pendências). Os arquivos novos e alterados passam sem erro |
| `.venv/bin/python iniciar_painel.py --help` | Mesmas opções de antes (`--rede` e `--porta`) |
| Servidor real (`make_server`, porta efêmera, dados temporários) | `POST /api/ensaios` 201; `POST /api/medicoes` 201 e depois 200 `duplicada`; `/painel` 200; download CSV 200; `/static/painel.js` 200 |
| Navegador (painel interno, `127.0.0.1:5077`, dados temporários) | "Gerar dados de teste" redirecionou ao ensaio com 5 medições. A página `INF-01` foi exibida, com links e estados corretos, sem erros no console |

Os dados de todas as verificações foram temporários e simulados. Não houve uso de hardware real.

## Critérios de aceite (plano, A03)

| Critério | Situação | Evidência |
|---|---|---|
| Execução Linux reproduzível | Atendido | `preparar.sh` e `requirements.txt` sem mudança; `requirements-dev.txt` documentado no README; os quatro modos de execução dos testes acima |
| Testes de caracterização passam | Atendido | 55/55 originais sem alteração |
| Sem dependências circulares | Atendido | `test_sem_dependencias_circulares_no_pacote`; `infiltro/` não importa `app` nem `iniciar_painel` |
| Sem arquivos vazios artificiais | Atendido | Os três `__init__.py` têm docstring e são necessários ao pacote. Nenhum módulo da estrutura alvo foi criado antes da hora |
| Pacote e factory; entrypoints compatíveis | Atendido | `create_app`; fachada `app.py`; lançadores sem mudança |
| Configuração e logging centralizados | Atendido | `infiltro/config.py`; `logging.getLogger(__name__)` nos módulos novos |
| Ruff, `.gitignore`, `.editorconfig` | Atendido | Arquivos criados ou atualizados |
| Testes organizados por funcionalidade | Parcial | Os testes novos ficam em `tests/infiltro/`. Os 6 arquivos antigos não foram movidos, porque os testes atuais ficam intocados até a A07 (ADR-0012) |

## Pendências e riscos

- **Ocorrências do Ruff anteriores à A03:**
  - `armazenamento.py:218` B905 (`zip` sem `strict`): será tratada na A08, junto com o storage;
  - `tests/test_gateway.py:104` B007 (variável de laço sem uso): exige editar um teste existente, o que depende de autorização.
- **Decisões específicas da A02 ainda abertas** (relatório A02, §8):
  - a A03 adotou o pacote `infiltro/` com fachadas (ADR-0012), conforme a arquitetura aprovada;
  - continuam abertas: 409 para segundo ensaio ativo, campanha implícita, ordem do CSV geral, 503 em falha de I/O e política de recuperação.
- **Comportamento novo:** um erro inesperado em `/api` passa a devolver JSON em vez da página HTML do Flask. O status (500) é o mesmo.
- **Teste de interface:** foi manual, no navegador do aplicativo. O Playwright continua adiado por decisão do responsável.
- **Próxima etapa:** A04, contrato de dados. Só será iniciada com autorização.
