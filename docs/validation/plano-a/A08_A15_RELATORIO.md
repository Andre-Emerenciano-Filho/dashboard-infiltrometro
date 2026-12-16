# Relatório das etapas A08 a A15

- **Data:** 15/12/2026. **Branch:** `main`, a partir do commit `d96d69b`.
- **Ambiente:** Linux 7.0.0-44, Python 3.12.3, Flask 3.1.3, Werkzeug 3.1.9, pytest 9.2.0, Ruff 0.17.7.
- **Dados:** somente simulados, em diretórios temporários. Nenhum teste com hardware.
- **Autorização:** o responsável dispensou a aprovação por etapa e autorizou o envio ao GitHub.

## Falhas encontradas e corrigidas

| Nº | O que aconteceu | Correção |
|---|---|---|
| F1 | O campo `codigo` mudou o corpo do `400`, fixado pelo contrato v0 (5 testes) | `codigo` retirado só do `400` |
| F2 | Erro no teste novo de integração (tipo do `FaultScenario`) | Teste corrigido |
| F3 | Corpo grande demais respondia `400` em vez de `413` | Verificação antes da rota |
| F4 | Ruff B008 no teste novo | Função auxiliar |
| **F5** | **Os formulários do painel eram recusados com `403` no navegador, com todos os testes passando** | `Referrer-Policy: same-origin` e asserção no teste |
| F6 | Valor corrompido no CSV causava `500` na consulta de medições | Valor devolvido como texto |

Detalhes em [`REGISTRO_FALHAS_A08_A15.md`](REGISTRO_FALHAS_A08_A15.md).

## Entregas e critérios de aceite

| Etapa | Entrega | Critério verificado por |
|---|---|---|
| A08 | Repositório CSV com lock por ensaio, snapshot, recuperação, `503` | `tests/storage/` (17): falha de I/O, linha parcial, arquivo defeituoso, reinício |
| A09 | `DataRouter` | `tests/distribution/`, `tests/gateway/test_gateway_integration.py` |
| A10 | CSV geral por campanha | `tests/export/`: geral = individuais, campanha vazia, gravação concorrente |
| A11 | Rotas e formatos de exportação | `tests/export/`; download conferido por HTTP |
| A12 | Visão geral | `tests/dashboard/` e navegador: 3 instrumentos, troca de campanha, aviso de servidor fora do ar, sem erros no console durante o uso |
| A13 | Visão individual | Navegador: duas pressões e tempo, sem nível, links de CSV do ensaio correto |
| A14 | Robustez, `--host`, endurecimento | `tests/integration/` (N = 1, 2, 4, 5, 12; perda, reenvio, reinício) e rede isolada |
| A15 | Documentação e reprodução | Este relatório |

## Comandos e resultados

| Comando | Resultado |
|---|---|
| `.venv/bin/pytest -q` | 299 passed |
| `.venv/bin/ruff check .` | All checks passed |
| `unshare -rn sh -c 'ip link set lo up && .venv/bin/python -m pytest -q'` (sem rota externa) | 298 passed (antes do teste de arquivo defeituoso) |
| `iniciar_painel.py --host <IP local>` | responde no IP informado e não em `127.0.0.1` |
| `python -m pip check` | No broken requirements found |
| `Plano_Infiltrometros.xlsx`, recálculo no LibreOffice | sem erros de fórmula |
| PlantUML local `-checkonly`, `-tsvg`, `-tpng` | sem erros |
| Clone limpo (commit `6ca6de5`): `./preparar.sh`, testes, Ruff | 299 passed; Ruff limpo |
| No mesmo clone: simulador com 3 instrumentos e 4 leituras; CSV geral e individual por HTTP | geral com 12 linhas de dados; individual de `INF-02` igual à projeção do geral |

## Desempenho

5 infiltrômetros, app em processo, AMD Ryzen 5 5600, ext4. `POST /api/medicoes`: mediana 1,2 ms e p95 1,3 ms com até 18.000 leituras. Com 3.600 leituras por instrumento, a série da campanha tem 2,4 MiB e leva 123 ms. A tabela completa está no README. Não há meta acordada.

## Revisão de código e segurança

Revisão feita pelo próprio agente (sem revisor independente). Os três `except Exception` restantes desfazem aberturas e propagam o erro, ou registram a falha de uma thread. Nenhum dado é versionado.

## Limitações e riscos

- Sem testes automatizados de navegador (Playwright não instalado).
- Os downloads foram conferidos por HTTP e pelos links na página, não pelo clique no navegador.
- Os cenários de CSV geral vazio e de tema claro não foram conferidos visualmente.
- A visão geral transfere a série inteira a cada atualização.
- Proteção por origem não é autenticação; sem HTTPS.
- Log rotativo em arquivo (opcional no ADR-0010) não implementado.
- A simulação do painel ainda grava `nivel_mm`.
- Windows não testado.

## Pendências

Licença, autores e `CITATION.cff`; atribuição da referência BEST; unidades, referências de pressão, frequência, transporte e sincronização (F01).
