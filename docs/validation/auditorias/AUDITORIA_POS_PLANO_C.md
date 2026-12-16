# Auditoria técnica pós-Plano C

Data: 16/12/2026 (relógio do computador). Commit auditado: `fb88f60` (`main`), com as correções **ainda não commitadas**. Ambiente: Linux 7.0.0, Python 3.12.3, Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7, Playwright 1.66.0 com o Chrome do sistema. **Todos os dados são simulados**: nada aqui é validação física.

## 1. Estado inicial

Árvore limpa, igual a `origin/main`. Ruff sem apontamentos; 363 testes sem navegador passando (a última suíte completa registrada era de 389).

## 2. Método

Leitura do código, reprodução de cada suspeita em pasta temporária (cliente Flask ou Chrome real) antes da correção, teste de regressão, medições de desempenho, capturas em 1280 × 800 e 390 × 844 com 1, 5, 10 e 20 infiltrômetros nos dois temas, e uma revisão independente do diff. Não houve nenhum problema classificado como **crítico** (perda ou corrupção de dados gravados).

## 3. Problemas, causas e correções

| # | Sev. | Problema | Causa | Correção |
|---|---|---|---|---|
| 1 | Alta | Dois inícios simultâneos na mesma ESP se fundiam em uma coleta (20 de 20 tentativas) | A verificação de coleta ativa ficava fora do lock | `start_sessions(..., exclusive=True)` verifica sob o lock; o segundo recebe `409` |
| 2 | Alta | “Encerrar os ensaios antigos”, numa página aberta antes, encerrava a coleta nova | O botão usava a rota que encerra tudo da ESP | O botão encerra só os ensaios que ele lista. A rota pública não mudou |
| 3 | Alta | Depois de **Voltar**, o botão ficava preso em “Iniciando…” | Página restaurada do cache do navegador (o Playwright desliga esse cache por padrão, por isso os testes não viam) | `restore.js`, comum às três páginas, recarrega a página restaurada |
| 4 | Média | Coleta encerrada mostrava a última leitura, a falha e “Online” vindos de outra coleta do mesmo infiltrômetro | O estado vinha do ensaio mais recente do aparelho | `DeviceManager.session_status` por participante; a tabela da coleta mostra “Encerrado” |
| 5 | Média | Linha sem tempo legível (ou com bytes inválidos) dava erro `500` na visão da coleta | Ordenação e decodificação estritas também na leitura de tela | Visão tolerante; arquivos exportados continuam estritos |
| 6 | Média | A atualização automática da lista da ESP tirava o foco do teclado e apagava o aviso de equipamento que saiu da seleção | A lista era refeita sem preservar estado | Foco e avisos preservados; o aviso sai quando o equipamento volta ou o operador mexe na seleção |
| 7 | Média | A mesma atualização reabilitava **Iniciar** durante o envio | O contador não sabia do envio em curso | Marca de envio no formulário |
| 8 | Baixa | Arquivo alterado depois de verificado: CSV simplificado respondia `500` | Exceção de conversão sem tradução | `409` com a mensagem de intervenção |
| 9 | Baixa | “Iniciar simulação” num ensaio vazio exibia JSON cru ao falhar | Formulário sem o tratamento comum | Mesmo tratamento dos outros inícios |
| 10 | Baixa | Na coleta ativa, “1 leituras”, “Sem leituras ainda” e a contagem do diálogo ficavam desatualizados | O script não atualizava esses trechos | Atualizados a cada consulta |
| 11 | Baixa | Falha no meio do encerramento dos antigos dizia “Nada foi encerrado” | Mensagem única (achado da revisão, no código novo) | Informa quantos foram encerrados |
| 12 | Baixa | Legenda sobre a última linha da tabela; texto da comparação prometia cor própria a todos (há 8) | Margem negativa; texto | CSS e texto corrigidos |
| 13 | Baixa | Código sem uso: `ExperimentManager.ensure_can_start`, CSS `.plot` e `.eixo` | — | Removidos |

Desempenho, efeito da correção 4: o resumo da coleta caiu de **241 ms para 13 ms** (200 ensaios no histórico).

## 4. O que foi verificado e estava correto

| Área | Resultado |
|---|---|
| CSVs, 20 aparelhos, 600 leituras enviadas em paralelo | Bruto geral = brutos individuais = arquivo em disco; reenvio idêntico `200`; sequência com outro valor `409`; números preservados sem arredondamento |
| Ambientes | Simulado e real não se misturam nas listas e coletas |
| Reinício do servidor no meio da coleta | A coleta continua ativa e pode ser encerrada; repetir responde “já encerrada” |
| Queda e volta do servidor com a página aberta | Aviso aparece e some; nada é encerrado; sem erros de script |
| Memória e listeners (20 aparelhos) | Heap de 0,8 a 1,5 MB, sem crescimento de listeners; 30 atualizações da ESP não acumulam |
| Sem internet | Suíte completa passa em rede isolada; nenhuma requisição externa |
| Interface | Sem rolagem horizontal; contraste, texto e alvos conferidos pelos testes e pelo script das capturas |
| Ocupado e desconectado, seleção manual | Cobertos por testes existentes, todos passando |

## 5. Arquivos modificados

- Servidor: `campaign_view.py`, `pages.py` (dashboard), `device_manager.py`, `experiment_manager.py`, `csv_exporter.py`.
- Interface: `painel.js`, `campanha.js`, `infiltrometro.js`, `painel.css`, `js/{campaign,controls,overview,selection,start-form}.js`, **novo** `js/restore.js`; `campanha.jinja`, `painel.jinja`, `_visao.jinja`.
- Testes: `tests/browser/test_e2e.py`, `tests/dashboard/test_campaign_flow.py`.
- Documentação: `CHANGELOG.md`, `docs/data_contract.md`, este relatório e `evidencias_AUD/`.

## 6. Resultados dos testes

| Verificação | Resultado |
|---|---|
| Linha de base, sem navegador | 363 passed |
| Regressões novas antes da correção | falharam, como esperado (os testes dos achados da revisão foram escritos junto com a correção) |
| Suíte completa final sem rede (`unshare -rn`), com navegador | **402 passed** em 128,8 s |
| `ruff check .` | sem apontamentos |

## 7. Evidências visuais

[20 aparelhos, preparação](evidencias_AUD/20_claro_1280_preparo.png) · [20 séries, escuro](evidencias_AUD/graf_20_escuro.png) · [infiltrômetro](evidencias_AUD/det_5_claro.png) · [390 px, preparação](evidencias_AUD/10_claro_390_preparo.png) · [390 px, coleta escura](evidencias_AUD/20_escuro_390_coleta.png)

## 8. Pendências e riscos residuais

| Sev. | Item | Depende de |
|---|---|---|
| Média | `POST /api/gateways/<id>/encerrar` encerra o que estiver ativo na ESP, inclusive coleta mais nova. A interface não o usa; é contrato público | Decisão: manter, restringir ou descontinuar |
| Baixa | O botão de cinco leituras do ensaio vazio (formulário antigo) pode entrar na coleta ativa da ESP, embora o texto fale em simulação separada | Decisão sobre o contrato antigo |
| Baixa | Coleta encerrada continua consultando o servidor a cada 3 s (consulta agora barata) | Próxima manutenção |
| Baixa | Lista de threads de simulação não é limpa durante a execução | Próxima manutenção |
| Baixa | Encerrar no instante entre a abertura e o início da thread gera só um erro no log | Próxima manutenção |
| Baixa | Com cores repetidas, mais de oito séries ficam difíceis de distinguir (20 linhas sobrepostas) | Decisão de design |
| Baixa | Metas de primeira tela: cumpridas em 1280 × 800 com até 10 aparelhos; com 20, e em 390 px, o botão de início exige rolagem | Decisão de design |
| Baixa | Sem ícone de página: o navegador registra um `404` de `favicon.ico` | Próxima manutenção |
| Baixa | O aviso de “ESP ocupada por simulação” no ambiente real olha só a primeira ESP | Arquitetura atual usa uma só |

Não testado: sol forte, luvas, telas físicas, Windows, Firefox, coleta longa.

## 9. Prontidão para integração com hardware

**Pronto para começar a integração em bancada, não para uso em campo.** A API de ingestão se comportou bem sob envio concorrente, reenvio e reinício. Antes de campo falta: acordar o contrato com a equipe de ESP/LoRa (presença dos aparelhos, unidades, referência de pressão, frequência e sincronização), executar a coleta prolongada e testar com o equipamento real.

## 10. Pendências do Plano B e físicas

| Item | Situação |
|---|---|
| **B06** — coleta prolongada e carga | **Não executada.** Não há evidência de estabilidade longa |
| **B07** — contrato de integração | Parcial: falta o acordo com a equipe do hardware |
| **F01** — teste com o equipamento | Não iniciado; depende do hardware |

---

## 11. Manutenção corretiva das pendências da seção 8 (16/12/2026)

Auditoria aprovada com ressalvas pelo responsável, que autorizou as nove correções. Mesmo commit de base (`fb88f60`), ainda sem commit. Dados simulados.

| # | Pendência | Solução | Evidência (testes) |
|---|---|---|---|
| 1 | Rota por ESP encerra coleta mais nova | A operação segura já era `POST /api/campanhas/<id>/encerrar`, usada pelo painel. A rota antiga mantém corpo e status, ganhou cabeçalhos `Deprecation`/`Link`, aviso no log e documentação de descontinuação (ADR-0016). **Quem ainda a usar continua com o alcance antigo** | `test_maintenance.py` |
| 2 | Formulário antigo entrava na coleta ativa | Todo `POST /painel/simular` recusa (`409`) | idem |
| 3 | Coleta encerrada seguia consultando | Sem repetição na tela da coleta; no painel e no ensaio encerrado as leituras não são pedidas de novo; botão **Atualizar** | `test_man_coleta_encerrada…`, `…ensaio_encerrado…` |
| 4 | Threads terminadas na lista | Cada thread se retira ao terminar | `test_maintenance.py` |
| 5 | Encerrar durante a inicialização | Abrir ensaios e registrar a thread viraram um passo só sob o lock do ciclo de vida | idem, com a intercalação forçada |
| 6 | Muitas curvas sobrepostas | **Séries nos gráficos**: caixas por aparelho, mostrar e ocultar todas; só o desenho muda; a escolha vale na aba | `test_man_selecionar_series…` (CSV idêntico) |
| 7 | Início e quantidade exigiam rolagem | Barra de ações presa ao pé do formulário | `test_man_quantidade_e_inicio_sem_rolar` (20 aparelhos, 1280 e 390 px) |
| 8 | `404` de ícone | `favicon.svg` local, incluído pelo `_recursos.jinja` comum | `test_man_favicon_local` |
| 9 | Ocupação só da primeira ESP | Vale a ESP escolhida, nos dois ambientes; aviso antes do clique | `test_maintenance.py`, `test_man_esp_ocupada…` |

**Contratos.** Nenhum corpo de resposta mudou. Mudaram: o `409` do formulário antigo de simulação (decisão 2) e os dois cabeçalhos novos.

**Arquivos.** `pages.py`, `api.py`, `experiment_manager.py`, `simulation_runner.py`; `painel.css`, `js/{api,campaign,chart,device-view,overview,selection,start-form}.js`, novos `js/series-filter.js` e `favicon.svg`; `painel.jinja`, `campanha.jinja`, `infiltrometro.jinja`, `_cartoes.jinja`, `_visao.jinja`, novo `_recursos.jinja`; testes (`test_maintenance.py` novo, `test_e2e.py`, `test_selecao_equipamentos.py`); `README.md`, `CHANGELOG.md`, `data_contract.md`, ADR-0016.

**Revisão independente.** Sem problemas críticos. Um importante (aviso de queda não saía no painel com coleta encerrada) e dois menores (ocupação sumia numa falha de rede; filtro de séries se perdia na recarga do fim da coleta), todos corrigidos.

**Resultado final.** `ruff check .` sem apontamentos; suíte completa sem rede: **415 passed** em 157,6 s.

**Capturas.** [barra, 1280](evidencias_AUD/man_barra_1280_claro.png) · [barra, 390](evidencias_AUD/man_barra_390_escuro.png) · [séries, 1280](evidencias_AUD/man_series_1280_claro.png) · [séries, 390](evidencias_AUD/man_series_390_escuro.png)

**Riscos residuais.** A rota antiga segue com o comportamento antigo até ser removida (sem data). A configuração manual e a API v0 continuam entrando na coleta ativa da ESP, como decidido no Plano C. A escolha de séries não passa para outra aba. Continuam sem teste: sol forte, luvas, telas físicas, Windows, Firefox e coleta longa. **B06** não executada, **B07** parcial, **F01** não iniciado. A prontidão para hardware não muda: bancada sim, campo não.
