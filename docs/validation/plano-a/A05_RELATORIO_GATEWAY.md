# Relatório da A05 — Gateway mockado único

- **Data:** 15/12/2026
- **Branch / commit base:** `main` / `831e215`. Alterações ainda não commitadas.
- **Ambiente:** Linux, Python 3.12.3 (`.venv`), Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7.
- **Origem dos dados:** apenas dados simulados. Nenhuma ESP32, sensor ou firmware foi usado.
- **Skills:** `test-driven-development`, `verification-before-completion`, `proj_infiltro-docs`. A `systematic-debugging` não foi necessária, porque as duas falhas iniciais eram dos próprios testes novos (formato de ID e pausa de cancelamento) e foram resolvidas no desenho.

## 1. Alterações

| Arquivo | Mudança |
|---|---|
| `infiltro/modules/gateway/transport.py` | `GatewayTransport` (Protocol), `HttpTransport` (requests), `InProcessTransport` (rotas `/api` da própria aplicação), `GatewayTransportError` (repetível) e `GatewayRejectedError` (resposta 4xx/5xx) |
| `infiltro/modules/gateway/series.py` | `SyntheticSeries(seed)`: tempo e duas pressões, sem `nivel_mm`; `INF-01`–`INF-04` mantêm as pressões anteriores e os demais IDs têm séries derivadas da semente. `default_device_ids(n)` gera `INF-01`… sem limite. Os IDs conhecidos e o gateway padrão saíram do `simulador.py` para cá, o que eliminou a dependência de `infiltro/config.py` em relação à raiz |
| `infiltro/modules/gateway/mock_gateway.py` | `MockGateway`: uma ESP abre um ensaio por infiltrômetro (`origem: "simulado"`), envia leituras intercaladas, reenvia até 3 vezes sem resposta e encerra os ensaios. `FaultScenario` determinístico: desconexão (`dropped`), atraso fora de ordem (`delayed`) e reenvio idêntico (`resent`). Relógio e pausa injetáveis; cancelamento entre rodadas |
| `infiltro/modules/gateway/simulation_runner.py` | `SimulationRunner`: simulações do painel em segundo plano, limite simultâneo (`Settings.max_simulations = 4`), cancelamento e falhas no log |
| `infiltro/modules/dashboard/pages.py`, `simulation.py`, `runtime.py` | `POST /painel/simular` usa `MockGateway` + `InProcessTransport`; tempo real via `SimulationRunner` (a quinta simultânea recebe 409). `ClienteInterno` removido |
| `infiltro/config.py` | IDs conhecidos vêm de `series.py`; novo `max_simulations` |
| `simulador.py` | Linha de comando sobre o `MockGateway` (sem `nivel_mm`), com `--total N`, `--infiltrometros` com qualquer ID válido, `--seed` e `--passo-ms`; `--sem-gateway` marcado obsoleto. `simular_gateway` delega ao `MockGateway` com as séries legadas |
| `iniciar_painel.py` | Ao sair (Ctrl+C), cancela as simulações em andamento, encerrando seus ensaios |
| `tests/gateway/` | 41 testes novos |

URLs, contrato v0, formato de armazenamento e testes anteriores não mudaram.

## 2. Verificação

| Comando / procedimento | Resultado |
|---|---|
| `.venv/bin/pytest -q` | `177 passed` (136 anteriores + 41 da A05) |
| `.venv/bin/ruff check .` | 1 ocorrência: B905 em `armazenamento.py:220`, mantida para a A08 por decisão do responsável |
| `simulador.py --total 6 --quantidade 3 --intervalo 0.2 --seed 1` contra servidor real (porta 5078, dados temporários) | 6 ensaios, 3 leituras gravadas em cada, `nivel_mm` vazio, ensaios encerrados |
| 5 pedidos de simulação em tempo real no painel | 4 aceitos (303) e o quinto recusado com 409 e mensagem |
| Ctrl+C no servidor com simulações em andamento | `cancel_all: True`; ensaios marcados como encerrados (`.encerrado`) |
| Navegador: `/painel` e `/painel/infiltrometros/INF-06` | 6 infiltrômetros listados via `ESP-01`; nível "—", pressões e tabela corretas; nenhum erro no console |

## 3. Critérios de aceite

| Critério (plano A05) | Situação | Evidência |
|---|---|---|
| 1, 2, 4 e 5+ instrumentos sem modificar código | Atendido | `test_n_infiltrometros_intercalados_com_ids_proprios[1,2,4,5,50]`, CLI `--total 5` e `--total 6` |
| Payload conforme contrato | Atendido | Payload validado pelo `GatewayReceiver`; só as três grandezas e os metadados |
| Mock claramente identificado | Atendido | `origem: "simulado"` nos ensaios; descrição da CLI e README |
| Nenhuma dependência de ESP real | Atendido | Todos os testes rodam em memória ou em servidor local |
| Repetibilidade, intercalação e falhas | Atendido | Testes de semente, relógio controlado, reenvio, desconexão, atraso, falha de transporte e cancelamento |
| Paridade dos transportes (ADR-0002) | Atendido | `test_mesmo_resultado_em_processo_e_por_http` compara os CSVs |

## 4. Pendências e limitações

- **Ponta a ponta com `DataRouter`:** depende da A09. O `InProcessTransport` ainda passa pelo cliente WSGI do Flask.
- **Painel com `nivel_mm`:** a simulação do painel usa as séries legadas até o nível sair das visualizações (A12/A13). O seletor do painel continua limitado aos 4 IDs conhecidos; o registro dinâmico é da A06.
- **`--equipamentos`** continua de 1 a 4, porque um teste atual verifica a mensagem; N maior usa `--total`.
- **Falha no meio da execução:** se o transporte falhar de vez, os ensaios já abertos ficam ativos (comportamento anterior); podem ser encerrados no painel.
- **Vários ensaios ativos do mesmo infiltrômetro** ainda são possíveis em simulações simultâneas; a regra do 409 é da A07 (ADR-0007).
- As séries são hipóteses de teste, sem significado físico. Unidades e referência de pressão continuam a confirmar.
