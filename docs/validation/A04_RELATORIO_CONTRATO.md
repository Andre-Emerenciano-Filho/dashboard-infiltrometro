# A04 — Contrato de dados e compatibilidade

- **Data:** 15/12/2026.
- **Branch e commit:** `refactor/modular-architecture` @ `5171652`, sem commits novos. A árvore está suja.
- **Ambiente:** Linux 7.0.0-44-generic, Python 3.12.3 (`.venv`), pytest 9.2.0, Ruff 0.17.7.
- **Autorização:** mensagem do responsável de 15/12/2026, que também aprova a A02 e a A03 e fixa as decisões pendentes.
- **Status:** [~] critérios atendidos; aguardando revisão do responsável.

## Alterações

| Arquivo | Mudança |
|---|---|
| `infiltro/core/measurement.py` | `Measurement` imutável (`frozen`): três grandezas e metadados; invariantes estruturais em `__post_init__`; `to_reading()` para o CSV v0; `is_finite_number` |
| `infiltro/core/identifiers.py` | Fonte única dos formatos de ID; `is_valid_device_id`, `is_valid_gateway_id`, `parse_session_id` |
| `infiltro/core/exceptions.py` | `InfiltroError` e `ValidationError`, esta com contexto para o log |
| `infiltro/modules/distribution/gateway_receiver.py` | `GatewayReceiver.receive` (medição) e `parse_session_request` (`SessionRequest`), com as mesmas regras, mensagens e ordem de verificação de antes |
| `infiltro/modules/dashboard/api.py` | `POST /api/ensaios` e `POST /api/medicoes` delegam a validação ao receptor. URLs e respostas inalteradas |
| `infiltro/modules/dashboard/errors.py` | `ValidationError` → 400 `{"erro": ...}`, com log `WARNING` (método, rota, motivo, infiltrômetro, ensaio e sequência; sem o payload completo) |
| `armazenamento.py` | Só importa os formatos de ID do núcleo (DRY). Lógica inalterada |
| `tests/test_gateway.py` | Correção do Ruff B007, autorizada: a variável sem uso foi renomeada para `_infiltrometro`. A lógica do teste não mudou |
| `tests/core/`, `tests/distribution/`, `tests/infiltro/test_api_contract_v0.py` | 74 testes novos. Os de modelo e receptor foram escritos antes da implementação e falharam na coleta |
| `docs/data_contract.md` | Contrato v0 formalizado: dicionário de dados, regras, exemplos, respostas, preservação de valores, `nivel_mm` e formato do CSV |
| `docs/adr/*` | ADRs marcados como aprovados, com as decisões de 15/12/2026; ordem do CSV geral ajustada no ADR-0005 |
| `README.md`, `docs/PLANO_ATIVIDADES.md` | Links, estrutura, tabela de testes, contagem e status |

**Não foram alterados:**

- `simulador.py` e `selecao.py`;
- `requirements.txt`;
- os lançadores;
- o formato dos dados;
- as URLs.

## Testes

| Comando | Resultado |
|---|---|
| `.venv/bin/pytest -q` | **136 passed**: os 62 anteriores (55 originais + 7 da A03) e 74 novos |
| `.venv/bin/ruff check .` | 1 ocorrência: `armazenamento.py` B905, mantida para a A08 por decisão do responsável |
| Verificação manual com cliente de teste | Ensaio inexistente → 404; gateway diferente → 409; erros múltiplos → primeiro na ordem documentada; ID `_campanhas` → 400 |

**Casos cobertos:**

- entradas válidas;
- campo ausente ou extra;
- tipos inválidos, incluindo booleano, texto e decimal em campos inteiros;
- NaN e ±inf;
- inteiro grande demais para `float`;
- IDs malformados (`""`, `../x`, 33 caracteres, espaço, prefixo `_`);
- tempo negativo ou nulo;
- sequência zero ou booleana;
- `nivel_mm` legado;
- preservação textual dos valores gravados (`101.30000000000001`, `1e-07`);
- reenvio idêntico (200) e conflito (409);
- mensagens de erro v0 preservadas.

## Critérios de aceite (plano, A04)

| Critério | Situação | Evidência |
|---|---|---|
| Medição imutável com três grandezas e metadados | Atendido | `Measurement` e `test_medicao_valida_e_imutavel` |
| Validação estrutural centralizada, sem tratamento científico | Atendido | `GatewayReceiver`; `test_sem_limites_cientificos_arbitrarios` |
| Dicionário de dados e contrato versionado com exemplos | Atendido | `docs/data_contract.md` (`v0-provisorio`) |
| Testes de entrada e compatibilidade | Atendido | 74 testes novos; os 62 anteriores passam |
| Valores de pressão sem transformação | Atendido | `test_valores_preservados_sem_transformacao` e `test_valores_gravados_sem_transformacao` |
| `nivel_mm` fora das novas coletas, sem apagar o legado | Parcial, conforme ADR-0009 | O contrato v0 continua aceitando o campo e o documenta como legado. O simulador deixa de enviá-lo na A05; visualizações e exportações, na A11–A13 |
| Unidades e parâmetros de hardware provisórios | Atendido | Avisos em `data_contract.md` e no README |

## Lacunas de caracterização da A03 (para as etapas indicadas)

| Lacuna | Etapa |
|---|---|
| `iniciar_painel.py` só tem teste de `--help`. O bind, o `--rede`, a detecção de porta ocupada e o novo `--host` não têm teste automatizado | A14 (ADR-0011) |
| Lançadores Windows (`.cmd`) não executados; o suporte ao Windows continua não testado | A15 (documentar) |
| `configure_logging` (formato e nível) sem teste | A14 |
| Falha da thread de simulação do painel só registrada em log, sem teste; a lista `simulacoes` cresce sem limite | A05 (`SimulationRunner`) |
| O 500 em JSON foi testado com um armazenamento falso; falha de I/O real e o 503 ainda não existem | A08 (ADR-0010) |
| Os links do painel renomeados para `pages.*` são cobertos pelos testes de página e pela verificação manual da A03, mas não por um teste por link | A12–A13 |
| Os 6 arquivos de teste antigos continuam fora da organização por funcionalidade | A07 (ADR-0012) |

## Pendências

- O simulador ainda envia `nivel_mm`. Isso é proposital até a A05 (ADR-0009).
- O ADR-0005 agora define a ordem por `infiltrometro_id`, `tempo_ms` e `sequencia`, também no individual simplificado. A implementação está prevista para a A10 e a A11.
- O mecanismo da campanha implícita para a API v0 será confirmado na A07 (ADR-0003).
- Próxima etapa: A05. Só será iniciada com autorização.
