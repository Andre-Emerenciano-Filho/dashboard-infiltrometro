# B03 — Atualização incremental

- **Data:** 15/12/2026. **Base:** `48506f2` com as mudanças da B01–B03 (sem commit). Linux, Python 3.12.3, dados simulados.

## Alterações

| Componente | Mudança |
|---|---|
| `dashboard/incremental.py` | Cursor de chegada por ensaio (`<linhas>-<última sequência>`), sem estado no servidor |
| `dashboard/api.py` | `?limite=` e `?desde=` aditivos em `/api/ensaios/<id>/medicoes` e `/api/campanhas/<id>/medicoes` (`cursor`, `total`, `reiniciar`) |
| `web/assets/js/series.js` | Acumula as séries para as duas telas; fatias de 1.000 |
| `overview.js`, `device-view.js` | Pedem só o novo; sem novidade, não redesenham |

Ressincronização: troca de campanha descarta o acumulado; reinício do servidor não afeta o cursor; cursor que não confere com o arquivo faz a série recomeçar. CSVs inalterados.

## Medição (cliente de teste do Flask, sem rede; mediana de 15; 5 × 3.600 leituras)

| Consulta | Tempo (ms) | Tamanho (KiB) |
|---|---|---|
| Campanha completa (antes, a cada 3 s) | 72,7 | 2486,2 |
| Fatia inicial (1.000 por ensaio) | 41,3 | 683,7 |
| Depois: sem novidades | 29,9 | 1,1 |
| Depois: 3 novas por instrumento | 30,0 | 3,2 |
| Ensaio completo (antes) | 15,0 | 832,0 |
| Depois: ensaio sem novidades | 5,3 | 0,3 |
| CSV geral (inalterado) | 47,0 | 540,0 |

## Testes

`tests/dashboard` (inclui 7 casos novos: chegada 3, 1, 2; reenvio idêntico; sem novidades; fatias; cursor inválido; cursor por ensaio; resposta sem parâmetros inalterada), `test_dia2`, `test_gateway`, `test_infiltrometros`, `tests/gateway`, `tests/experiment` e `tests/browser` (7, com 1.204 linhas conferidas contra o arquivo e volta de navegação): 127 passed. Ruff sem ocorrências. Alternância de ambientes coberta pelo navegador (B02).

## Limites

- O servidor ainda lê o CSV inteiro a cada consulta; o ganho é em tráfego, conversão e desenho.
- A página de um ensaio ainda renderiza a tabela completa no primeiro carregamento (HTML do servidor).
