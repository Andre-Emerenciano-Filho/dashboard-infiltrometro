# B01 — Revisão funcional e origem das medições

- **Data:** 15/12/2026. **Base:** `main`, `48506f2`; árvore limpa, exceto `docs/PLANO_B_ESTABILIZACAO.md` (não versionado).
- **Ambiente:** Linux, Python 3.12.3, dados temporários e simulados. Sem commit.
- **Linha de base:** `pytest -q` → 299 passed; `ruff check .` → sem ocorrências.

## Já atendido antes da B01

- `MockGateway` e `simulador.py` declaram `origem: "simulado"` em todo ensaio.
- Campanha ativa não mistura origens (`409`): `test_mesmo_gateway_entra_na_campanha_ativa_e_origem_diferente_e_recusada`, `test_painel_abre_ensaios_na_campanha_e_recusa_misturar_simulado`. Sem gateway, cada abertura cria campanha própria.

## Lacunas encontradas e correções

| Lacuna | Correção |
|---|---|
| Simulação do painel gravava `nivel_mm` | `simulation.py` usa `SyntheticSeries` |
| `simulador.py --sem-gateway` enviava `nivel_mm` | Parâmetro `leitor` em `simular`/`simular_varios`; a linha de comando usa `SyntheticSeries` |
| Ensaio sem origem gravada aparecia sem aviso, como se fosse coleta real | Macro `web/templates/_origem.jinja`: “Origem não identificada”. Arquivos não são alterados |
| Página individual mostrava “Dados simulados” numa coleta de equipamento se o instrumento tivesse simulação anterior | O selo segue o ensaio exibido |

## Rastreio da origem

`POST /api/ensaios` (`origem`) → `ExperimentManager` (campanha) → `.json` do ensaio e `_campanha-<id>.json` (`origem`, `gateway_id`, `campanha_id`) → histórico, telas e API. Os CSVs simplificados e seus nomes **não** informam a origem (tratado na B02).

## Testes

- Novos: `tests/dashboard/test_origin.py` (5 casos), escritos antes da correção (4 falhavam).
- Alterados por mudança de requisito: três asserções em `test_dia3.py`, `test_gateway.py` e `test_selecao_equipamentos.py` fixavam o nível vindo da simulação; agora exigem nível vazio e conferem as pressões de cada instrumento.
- Escopo direcionado: `tests/dashboard`, `tests/experiment`, `tests/gateway`, `test_dia2`, `test_dia3`, `test_gateway`, `test_infiltrometros`, `test_selecao_equipamentos`, `devices/test_device_routes`: todos passaram; Ruff limpo. **A suíte completa não foi repetida depois das mudanças** e não houve conferência no navegador.

## Falhas durante a execução

Asserção do teste novo ampla demais (achava o selo oculto da visão geral): corrigida. Uma linha longa em `simulador.py` (Ruff E501): corrigida.

## Pendências e riscos

- A API v0 grava `equipamento` quando `origem` é omitida, sem registrar se foi declarada. A B02 pede “origem confirmada” para o ambiente real: decidir se esse padrão conta.
- `leitura_simulada` e `simular_gateway` (legado, sem caminho de usuário) ainda geram `nivel_mm`.

## Critérios de aceite

- [x] Painel e linha de comando produzem só tempo, duas pressões e metadados.
- [x] Histórico continua legível e baixável.
- [x] Teste demonstra que o painel não rotula simulação como coleta real.
