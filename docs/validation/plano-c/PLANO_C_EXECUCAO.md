# Plano C — registro de execução

## C01 — Linha de base (15/12/2026)

### Revisão

| Item | Resultado |
|---|---|
| Branch / HEAD / `origin/main` (após `git fetch`) | `main` / `66ec552` / `66ec552` (0 à frente, 0 atrás) |
| Diferença em relação à referência do plano | Nenhuma |
| Não rastreados antes da C01 | `docs/PLANO_C_FRONTEND.md` |
| Criados pela C01 | este registro e [`evidencias_C01/`](evidencias_C01/) |
| Código funcional | Sem alteração; sem commit ou push |

Ambiente: Linux, Python 3.12.3, Playwright 1.66.0, Google Chrome 159, dados simulados em pasta temporária, rede externa bloqueada no navegador (nenhum pedido externo).

### Percurso atual

| Tarefa | Hoje |
|---|---|
| Iniciar simulação com 1 unidade | 1 clique, após rolar (botão a 1774 px em 1280 × 800; 2052 px em 390 × 844) |
| Iniciar simulação com 4 | Escolher a quantidade e clicar (sempre os primeiros IDs) |
| Iniciar simulação com 5 | Digitar os IDs (a lista vai até 4) e clicar |
| Iniciar coleta real | Digitar o nome (obrigatório) e clicar; botão a 1888 px |
| Padrão da simulação | 1 equipamento, 5 leituras, envio de uma vez |
| Fim com 1 unidade | Abre a página do ensaio, já “Ensaio encerrado” |
| Fim com 5 unidades | Volta a `/painel/simulado#infiltrometros`; a visão geral lista 5 |
| Tempo real | Abre a visão geral; o término automático muda para “Simulação parada”, **sem resumo nem destaque de download** |
| Voltar pelo histórico | Histórico → ID → página individual; botão de CSV a 1256 px |
| Visão geral → bruto individual | 2 cliques, com rolagem |
| Encerrar e baixar bruto geral | Não existe bruto geral; encerrar é 1 clique, sem confirmação |

Capturas: [espera real](evidencias_C01/real_espera.png), [início simulado](evidencias_C01/simulado_inicio.png), [uma unidade](evidencias_C01/uma_unidade_ensaio.png), [cinco na visão geral](evidencias_C01/cinco_visao.png), [tempo real](evidencias_C01/tempo_real_andamento.png), [individual](evidencias_C01/individual_inf02.png).

### Downloads

| Rota | Arquivo e colunas |
|---|---|
| `/api/ensaios/<id>/csv` | `INF-xx_<id>_simplificado.csv`: `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` |
| `/api/ensaios/<id>/csv?formato=bruto` e `/painel/<id>/csv` | `<id>.csv`: `recebido_em;infiltrometro_id;ensaio_id;sequencia;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa;nivel_mm` |
| `/api/campanhas/<id>/csv` | `campanha_<id>_geral.csv`: `infiltrometro_id;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` |
| Mesma rota com `?formato=bruto` ou `?formato=xyz` | **200 com o simplificado**: o parâmetro é ignorado |

### Linha de base para a C08 (1.204 linhas)

HTML inicial: 128,1 KiB (individual) e 126,5 KiB (ensaio). Sem novidades, a página individual pede a cada 3 s 307 + 316 bytes.

### Diferenças em relação ao Plano C

Todas as linhas da tabela da seção 1 do plano conferem; nada de C02–C10 está pronto. Em resumo, faltam: ação da etapa no topo; seleção explícita de IDs; consulta de disponibilidade por ESP; início sem digitar no real; acompanhamento e resumo da campanha; confirmação e alcance do encerramento; bruto geral; download em destaque no detalhe; limite do HTML inicial.

### Riscos confirmados

1. **Aba antiga encerra coleta nova:** com a página aberta na campanha 1, encerrada e substituída pela 2, o botão antigo encerrou o ensaio da 2, sem confirmação (rota por gateway). Alvo da C05.
2. **`?formato=bruto` no geral devolve o simplificado** sem aviso. Alvo da C06 (e `400` para formato desconhecido muda o comportamento atual).
3. **Seletores dos testes:** `#form-simulacao`, `#ids-infiltrometros`, `#quantidade`, `#envio`, `#nome`, `#estado-coleta`, `#controle`, `#visao-*`, `#ensaios`, `#corpo-medicoes`, `#ind-*`, `.ambiente-atual`, `.ambientes a`, `.tema`, `.hero .estado`, os textos “Iniciar simulação”, “Iniciar coleta”, “Encerrar ensaio”, “Controle de ensaios” e os campos `equipamentos`/`infiltrometros`. A C02–C04 precisa preservá-los ou atualizar os testes como mudança de requisito.

### Testes

`pytest -q tests/browser tests/dashboard tests/export tests/experiment tests/gateway tests/test_selecao_equipamentos.py tests/test_gateway.py tests/test_infiltrometros.py tests/test_dia3.py`: **160 passed**. Ruff sem ocorrências. Nenhuma falha preexistente nesse recorte; a suíte completa não foi rodada.

### Próximo passo

C02 (interface compartilhada), mediante autorização.

## C02 — Interface compartilhada (15/12/2026)

- **Base:** `66ec552` com a C01 (sem commit).
- **Arquivos:** `web/templates/_ambiente.jinja` (cabeçalho comum), `painel.jinja` e `infiltrometro.jinja` (ação no topo), `web/assets/painel.css`. Sem mudança em Python, JavaScript ou `tema.js` (a preferência já valia entre páginas). `web/index.html`, página estática fora do Flask, não foi alterada.

### Alterações

| Requisito | Implementação |
|---|---|
| Cabeçalho compacto | Fixo no topo; marca `proj_infiltro`, rótulo e ícone do ambiente preenchidos com a cor da ação, troca de ambiente, seções e tema. Uma linha em 1280 px; em 390 px, duas linhas, sem os atalhos de seção e com o tema só em ícone (nome acessível “Modo escuro” mantido) |
| Cores | Simulado `#08794F`/`#07573D` e real `#175AC9`/`#103F8D` em ação, foco e faixa do topo (claro); no escuro, tons claros das mesmas famílias |
| Tamanhos | Texto mínimo de 16 px (raiz de 17 px), leituras de 24,6 a 32,3 px, campos e controles de 48 px, ação principal de 56 px |
| Uma ação dominante | Botão claro no topo: **Nova coleta** / **Nova simulação** (ou **Acompanhar …** com coleta ativa), **Baixar CSV bruto** no ensaio e **Baixar CSV bruto · INF-xx** no infiltrômetro |
| Âncoras | `scroll-margin-top` para o conteúdo não ficar sob o cabeçalho fixo |

Ação principal em 1280 × 800: y = 264 px nos dois ambientes (antes, o formulário ficava a 1774–1888 px); em 390 × 844: y = 328 px. Capturas: [real claro](evidencias_C02/real_claro.png), [real escuro](evidencias_C02/real_escuro.png), [simulado claro](evidencias_C02/simulado_claro.png), [simulado escuro](evidencias_C02/simulado_escuro.png), [390 px claro](evidencias_C02/simulado_claro_390.png), [390 px escuro](evidencias_C02/simulado_escuro_390.png).

### Testes

- Novos em `tests/browser/test_e2e.py` (6): nos quatro pares ambiente × tema, em 1280 e 390 px, no painel, num ensaio e num infiltrômetro, todo texto visível tem contraste ≥ 4,5:1 (3:1 se grande) e ≥ 16 px, todo controle tem ≥ 48 px e não há rolagem horizontal; rótulo e ícone do ambiente seguem visíveis após rolar; foco visível nos 9 primeiros `Tab`; tema mantido ao voltar; trocar de ambiente não encerra coleta nem mostra dados do outro.
- Por impacto: `tests/browser tests/dashboard tests/test_*.py tests/integration tests/devices`: **162 passed**. Ruff sem ocorrências.

### Falhas e correções

| Falha | Correção |
|---|---|
| Antes da mudança, os 5 testes novos falhavam (texto de 11,5 a 15 px, controles de 44 px, “Simulação parada” com 4,25:1 no verde) | Tamanhos e cor do destaque verde (`#e6fbee`) |
| Campos com 47 px | `min-height: 48px` |
| Cabeçalho do simulado quebrava em duas linhas em 1280 px | Tema só com ícone abaixo de 1320 px |

### Riscos e limites

- O contraste é medido contra os fundos sólidos e as cores extremas dos degradês; imagens não são avaliadas. Sol forte não foi testado.
- As cores, os tamanhos e o cabeçalho mudaram para quem já usava o painel; os seletores e textos usados pelos testes foram preservados.
- A ação **Nova coleta** ainda leva ao formulário atual: o início sem digitar é da C04.

### Próximo passo

C03 (ESP e seleção de infiltrômetros), mediante autorização.


## C03 a C08 — Seleção, início, coleta, downloads, detalhe e leitura (15/12/2026)

- **Base:** `66ec552` com C01 e C02 (sem commit). Ambiente: Ubuntu Linux, Python 3.12.3, Flask 3.1.3, pytest 9.2.0, Playwright 1.66.0, Google Chrome 159.0.8154.58, Ruff 0.17.7. Dados: somente simulados, em pastas temporárias.
- As etapas foram implementadas em bloco porque compartilham a tela nova da coleta; os testes de aceite estão separados por etapa (`c03` a `c09` nos nomes).

### Arquivos

| Origem reutilizada ou criada | Consumidores verificados |
|---|---|
| `devices/availability.py` (novo), `gateway/mock_inventory.py` (novo), `config.Settings.simulated_inventory`, `Runtime.availability()` | painel simulado e real, `POST /painel/simular`, rota de disponibilidade |
| `ExperimentManager.busy_devices()` e `campaign_sessions()` | disponibilidade, tela da coleta, detalhe do infiltrômetro |
| `SimulationRunner.is_running()` e `cancel()`; `MockGateway.run(sessions=...)` | início e encerramento da simulação; lançador (`cancel_all`, inalterado) |
| `CSVExporter.general_raw` (mesmo snapshot de `general`) | rota `GET /api/campanhas/<id>/csv?formato=bruto`, tela da coleta |
| `dashboard/campaign_view.py` (novo); rotas `GET /painel/campanhas/<id>`, `GET /api/campanhas/<id>`, `POST /api/campanhas/<id>/encerrar` | `campanha.jinja`, `js/campaign.js`, `js/controls.js` |
| Macros `_cartoes.jinja`, `_visao.jinja`, `_encerrar.jinja` | `painel.jinja` e `campanha.jinja` (a visão geral é a mesma, fixa na coleta) |
| `js/selection.js`, `js/start-form.js` (novos); `overview.js`, `device-view.js` (`TabelaDeMedicoes`), `controls.js` | painel, coleta e infiltrômetro |
| `infiltrometro.jinja`, `_historico.jinja`, `painel.css` | página do infiltrômetro, ensaio e histórico, nos dois temas |

### Resultado por etapa

| Etapa | Antes (C01) | Depois |
|---|---|---|
| C03 | Quantidade de 1 a 4 (sempre os primeiros IDs) ou IDs digitados | Cartões da ESP com estado online, offline ou ocupado; **Selecionar disponíveis**, **Limpar**, **Atualizar** (e a cada 10 s); contagem “N selecionados de M”; troca de ESP descarta a seleção e ignora respostas atrasadas; quedas desmarcam com aviso; novidades não são marcadas sozinhas |
| C04 | Rolar até 1774 px e digitar 38 caracteres para cinco | 1 toque, 0 caracteres; botão a no máximo 757 px em 1280 × 800; nome sugerido; 20 leituras em tempo real; duplo clique abre uma vez; erro junto ao botão, sem JSON cru |
| C05 | Sem resumo; encerrar por gateway sem confirmação | Tela `/painel/campanhas/<id>`: cronômetro pelo relógio do servidor, participantes e totais, aviso de servidor indisponível; diálogo de confirmação; encerramento preso à campanha e cancelamento só da simulação dela |
| C06 | Sem bruto geral; `?formato=bruto` ignorado | **Baixar CSV bruto geral** no topo da coleta encerrada (3 toques desde a coleta ativa); arquivo `simulado_`/`real_campanha_<id>_geral_bruto.csv`; `400` para formato desconhecido; bloqueio explícito com ensaio defeituoso |
| C07 | CSV a 1256 px, sem contexto do ensaio | Da coleta: cartão → **Baixar CSV bruto** (2 toques); contexto do ensaio no topo, **Nesta coleta**, **← Voltar à coleta** |
| C08 | HTML inicial com 1.204 linhas: 128,1 KiB (individual) e 126,5 KiB (ensaio) | 12,1 KiB e 10,5 KiB (50 linhas, mais recentes primeiro); **Mostrar 50 anteriores**; gráficos com unidade, cor e traço por infiltrômetro; sem novidades, só o cursor é consultado |

### Testes

- Novos no servidor: `tests/devices/test_availability.py` (7), `tests/dashboard/test_campaign_flow.py` (18), `tests/export/test_general_raw.py` (4).
- Novos no navegador: `test_c03_*` (3), `test_c04_*` (2), `test_c05_*` (2), `test_c06_*`, `test_c07_*`, `test_c08_*`, `test_c09_*`.
- Atualizados como mudança de requisito: `simular()` usa os cartões; `test_serie_incremental` espera as mais recentes primeiro e a abertura com 50; o fluxo real abre a configuração manual e confirma o encerramento; rótulo **Novo ensaio** no lugar de **Nova coleta**/**Nova simulação**; `test_dia3`, `test_gateway` e `test_selecao_equipamentos` seguem o redirecionamento para a tela da coleta.

### Falhas e correções

| Falha | Correção |
|---|---|
| Cabeçalho em duas linhas a 1280 px com os atalhos novos | Atalhos de seção ocultos abaixo de 1400 px |
| Números dos indicadores da coleta menores dentro de `<span>` | `font: inherit` |
| Contexto do ensaio repetido na página do infiltrômetro | Fundido na linha de subtítulo |
| Com mais de uma ESP, a contagem mostrava “0 selecionados de 0” | Mensagem “Escolha a ESP que vai repassar as leituras.” |
| `test_c08` intermitente: a carga inicial chega em duas fatias (1000 + 204) e a contagem de consultas começava antes da segunda | O teste espera a primeira consulta sem novidade (`desde=1204-1204`) antes de contar |

## C09 — Uso em campo e recuperação (15/12/2026)

Capturas (dados simulados): [preparação 1280 claro](evidencias_C09/1280_claro_preparacao.png), [coleta 1280 claro](evidencias_C09/1280_claro_coleta.png), [detalhe 1280 claro](evidencias_C09/1280_claro_detalhe.png), [espera real 1280 claro](evidencias_C09/1280_claro_real_espera.png), [encerrada 1280 escuro](evidencias_C09/1280_escuro_encerrada.png), [painel 390 escuro](evidencias_C09/390_escuro_painel_com_coleta.png), [coleta 390 escuro](evidencias_C09/390_escuro_coleta.png), [confirmação 390 escuro](evidencias_C09/390_escuro_confirmacao.png), [encerrada 390 escuro](evidencias_C09/390_escuro_encerrada.png). O nome da coleta nas capturas tem 80 caracteres, para conferir a quebra.

| Verificação | Resultado |
|---|---|
| Só teclado em 390 × 844 até **Iniciar simulação** e Enter | Inicia; contagem visível |
| Rolagem horizontal em 390 px e em zoom de 200 % (640 × 400 px CSS) | Nenhuma no painel real, simulado, coleta e infiltrômetro |
| Voltar do navegador depois de abrir páginas | Volta à coleta com os cinco participantes |
| Recarregar a coleta | Cronômetro continua; a coleta não reinicia |
| Servidor indisponível (rotas da API bloqueadas) | Aviso “Sem conexão com o servidor”; últimos estados permanecem; nada é encerrado; o aviso some quando volta |
| Escape no diálogo | Fecha sem encerrar e devolve o foco ao botão |
| Contraste, tamanho de texto e alvos (testes da C02) | Estendidos à tela da coleta e aos cartões, nos dois ambientes e temas |

Limite: sol forte, luvas e telas físicas não foram testados; o celular é emulado no Chrome.

## C10 — Consolidação (15/12/2026)

Documentação atualizada: `README.md` (tutorial ilustrado, arquivos, API, diagnóstico, limitações, pendências), `docs/data_contract.md` (§ 6, 10, 11), ADRs [0015](../../adr/0015-disponibilidade-e-selecao-explicita.md) e [0016](../../adr/0016-encerramento-por-campanha-e-bruto-geral.md), `docs/architecture.md` (§ 0.2), `docs/uml/` (fontes, SVG e PNG renderizados com PlantUML 1.2026.10 local), `CHANGELOG.md`. Revisão de código independente: 2 achados importantes e 3 menores corrigidos, com testes; 4 menores registrados. Suíte completa sem internet: 389 passed (duas rodadas). Resultados e comparativo em [C10_RELATORIO_FINAL.md](C10_RELATORIO_FINAL.md).
