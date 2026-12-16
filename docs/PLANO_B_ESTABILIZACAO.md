# proj_infiltro | Plano B — Estabilização antes do hardware

Versão 1.0 · 15/12/2026 · Local sugerido no repositório: docs/PLANO_B_ESTABILIZACAO.md

[Repositório do projeto](https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro)

## Objetivo e ponto de partida

Preparar a apresentação ao professor e validar o software antes da F01. O primeiro marco é demonstrar no próprio frontend duas experiências distintas, a simulação verde com medições sintéticas e o ambiente real azul aguardando equipamento. A integração física permanece fora deste plano.

O relatório A08–A15 registra 299 testes aprovados, Ruff sem ocorrências e 298 testes executados em rede isolada antes da inclusão do último teste. A falha F5 mostrou que o formulário podia falhar no navegador mesmo com a suíte aprovada. O plano usa esses resultados como referência histórica. Repetir as verificações na revisão efetivamente entregue.

Preservar a arquitetura modular, a API v0, os gráficos locais, a operação offline, os históricos e os CSVs geral e individual. Manter o Plano A como histórico. Consultar CLAUDE.md, contrato e ADRs pertinentes. Trabalhar por dependências, sem datas fixas, e atualizar apenas os documentos afetados.

## Quadro de execução

| ID | Atividade | Depende de | Estado |
|---|---|---|---|
| B01 | Revisão funcional e origem das medições | A15 | [x] |
| B02 | Duas versões do frontend e apresentação | B01 | [x] |
| B03 | Atualização incremental | B02 | [x] |
| B04 | Recuperação de falhas e diagnóstico | B01 | [x] |
| B05 | Testes automatizados no navegador | B02, B03, B04 | [x] |
| B06 | Coleta prolongada e carga | B03, B04, B05 | [ ] |
| B07 | Alinhamento do contrato com a equipe de hardware | B01 | [ ] |
| B08 | Revisão documental e versão de referência | B06, B07 | [ ] |

Estados: [ ] pendente · [~] em execução · [!] bloqueada · [x] verificada. Confirmar o estado atual da B01 antes de repetir trabalho. Priorizar B01 → B02 para a apresentação. B04 e B07 podem avançar separadamente após B01.

## B01 — Revisão funcional e origem das medições

- [x] Registrar commit, estado do Git, ambiente e resultados iniciais de pytest e Ruff. Usar dados temporários.
- [x] Comparar os fluxos do painel e da linha de comando. Retirar o envio de nivel_mm das novas simulações do painel. Manter compatibilidade de leitura e download do histórico.
- [x] Rastrear origem, gateway, campanha e ensaio da criação ao download. Confirmar que toda nova simulação declara explicitamente origem=simulado, sem depender do padrão equipamento da API v0.
- [x] Verificar a recusa de origens incompatíveis na mesma campanha. Para históricos sem origem confiável, exibir “Origem não identificada” sem reclassificar arquivos.

Evidência: `docs/validation/plano-b/B01_RELATORIO_ORIGEM.md`.

**Aceite** — Os dois caminhos de simulação produzem apenas tempo, duas pressões e metadados. Leitura histórica preservada. Um teste demonstra que o painel não rotula uma simulação como coleta real.

## B02 — Frontend em duas versões de design

Implementar os dois designs no frontend existente, compartilhando componentes, rotas e regras de domínio. Separar o estilo por variáveis CSS e pelo estado do ambiente. Preservar a escolha de tema claro ou escuro independentemente da origem.

| Elemento | Ambiente simulado | Ambiente real |
|---|---|---|
| Identidade | Verde, ícone de simulação e rótulo “SIMULADO” | Azul atual, ícone de equipamento e rótulo “REAL” |
| Título | Simulação de ensaio | Coleta em campo |
| Área principal | Quantidade ou seleção de IDs, intervalo e controles do simulador | Gateway, equipamentos, última comunicação e estado da coleta |
| Ação principal | Iniciar simulação | Iniciar coleta quando os pré-requisitos forem atendidos |
| Sem fonte ativa | Simulação parada | Aguardando equipamento |
| Dados | Medições sintéticas identificadas | Somente medições de equipamento com origem confirmada |

### Implementação

- [x] Criar acesso explícito aos dois ambientes. Ao abrir cada um, aplicar o design correspondente ao cabeçalho, ação principal, seleção ativa e realces. Usar rótulo textual e ícone persistentes, inclusive no tema escuro.
- [x] Aplicar a distinção à visão geral, tela individual, histórico, detalhes da campanha, avisos e área de downloads. Mostrar origem e identificador da campanha junto ao arquivo a baixar. Preservar os cabeçalhos CSV aprovados.
- [x] Separar origem da medição e estado da conexão. Um equipamento offline continua pertencendo ao ambiente real. Falhas devem ter texto e símbolo próprios. Manter contraste legível e foco de teclado visível.
- [x] Usar o ambiente selecionado para navegação. Para dados existentes, derivar a identificação dos metadados fornecidos pelo servidor. Ao acessar um link direto, respeitar a origem do ensaio. Nunca recolorir a mesma coleta para fazê-la parecer de outra origem.
- [x] Ao trocar de ambiente, limpar leituras, gráficos e links anteriores. Descartar respostas atrasadas. A troca de tela não inicia, encerra nem altera uma coleta em andamento.
- [x] No azul sem ESP, apresentar estado vazio, sem números inventados ou status conectado. Ocultar controles de simulação. Preservar a consulta de históricos reais identificados, mesmo sem conexão.
- [x] Conferir manualmente as duas versões no notebook e em janela estreita, em tema claro e escuro. Testar recarregamento, navegação por teclado, troca rápida, voltar e link direto.

### Roteiro de aceite para apresentar ao professor

1. Abrir o ambiente azul sem equipamento. Confirmar “REAL — Aguardando equipamento” e ausência de leituras fictícias.
2. Abrir o ambiente verde e simular cinco infiltrômetros. Confirmar “SIMULADO” na visão geral e na tela individual.
3. Baixar o CSV geral e o individual de INF-02. Comparar as medições do mesmo instante de exportação ou da campanha encerrada.
4. Durante uma simulação ativa, abrir a tela azul. Confirmar que ela permanece sem dados simulados. Retornar à verde e conferir que a simulação continuou.
5. Verificar que uma pessoa consegue distinguir as duas telas pelos títulos e controles mesmo sem enxergar as cores.

Evidência: `docs/validation/plano-b/B02_RELATORIO_AMBIENTES.md`.

**Aceite** — O roteiro passa na aplicação local. Registrar duas capturas da implementação, uma por ambiente, com o mesmo tamanho de janela, e anexar ao relatório B02. Identificar a tela azul como estado de espera sem validação física. A apresentação pode ocorrer neste marco.

## B03 — Atualização incremental

- [x] Medir o tráfego e o tempo de resposta atuais. Usar como referência o cenário anterior de cinco instrumentos e 3.600 leituras por instrumento.
- [x] Carregar um recorte inicial e consultar apenas novos registros. Usar cursor de chegada por ensaio, independente de tempo e sequência do sensor. Prever ressincronização após reinício ou troca de campanha.
- [x] Testar chegada 3, 1, 2, retransmissão idêntica, consulta sem novidades e alternância entre ambientes.

Evidência: `docs/validation/plano-b/B03_RELATORIO_INCREMENTAL.md`.

**Aceite** — Depois da sincronização, a série exibida corresponde à persistida, sem omissões ou duplicações. Registrar volume e latência antes e depois nas mesmas condições. O CSV completo permanece disponível.

## B04 — Recuperação de falhas e diagnóstico

- [x] Simular desconexão de um instrumento, interrupção do gateway, queda do servidor, arquivo parcial, metadados ilegíveis e falha de gravação. Verificar o estado dos ensaios ao reiniciar.
- [x] Conferir o tratamento da F6. Identificar leituras ilegíveis na interface sem convertê-las em zero ou desenhá-las como medições válidas. Preservar o original e informar ao operador o que ocorreu.
- [x] Verificar backup, recuperação e retransmissão sem duplicatas. Avaliar log rotativo local com limite de espaço e contexto de campanha, ensaio e instrumento.

Evidência: `docs/validation/plano-b/B04_RELATORIO_FALHAS.md`.

**Aceite** — Uma falha isolada não interrompe os demais instrumentos. Não existe confirmação falsa de gravação. O operador identifica o ensaio afetado e sabe como retomar ou encerrar a coleta.

## B05 — Automação no navegador

- [x] Configurar Playwright como ferramenta de desenvolvimento. Automatizar o roteiro da B02 e reproduzir o fluxo de formulário que falhou na F5.
- [x] Testar downloads por clique, conteúdo e identificação dos arquivos, campanha vazia, troca rápida de origem, temas claro e escuro e indisponibilidade do servidor.
- [x] Repetir com acesso externo bloqueado e servidor local acessível.

Evidência: `docs/validation/plano-b/B05_RELATORIO_NAVEGADOR.md`.

**Aceite** — Formulários funcionam no navegador, downloads geram arquivos corretos e nenhuma medição cruza ambientes. Registrar navegador, versões e resultados reais.

## B06 — Coleta prolongada e carga

- [ ] Definir duração e frequência de referência com a equipe. Como ensaio inicial sugerido, executar uma hora com cinco instrumentos e repetir sob carga com doze.
- [ ] Introduzir atraso, perda e reenvio controlados. Fechar e reabrir o navegador, realizar downloads durante a gravação e repetir após encerrar.
- [ ] Comparar sequências emitidas, confirmadas, armazenadas e exportadas. Medir memória, tamanho das respostas, latência e erros ao longo da execução.

**Situação: não executada** (15/12/2026). Ver `docs/validation/plano-b/B06_RELATORIO_CARGA.md`.

**Aceite** — Nenhuma perda inexplicada de leitura confirmada. Nenhuma duplicata persistida. Para o mesmo corte, o CSV geral corresponde aos individuais por ID. Documentar lacunas provocadas e limitações do ensaio.

## B07 — Contrato de integração

- [ ] Alinhar com a equipe de ESP e LoRa as duas pressões, unidades e referências, relógio, frequência, IDs, sequência, reinício e vínculo campanha–ensaio.
- [x] Definir como o gateway descobre os ensaios ativos, identifica origem, interpreta confirmações, trata falhas temporárias e reenvia medições. Distinguir o enlace dos instrumentos do Wi-Fi local entre ESP principal e notebook.
- [x] Criar exemplos de mensagens válidas, duplicadas, tardias e inválidas. Validá-los no simulador e registrar divergências no contrato.

Evidência (parcial): `docs/validation/plano-b/B07_RELATORIO_CONTRATO.md`. O primeiro item depende da equipe.

**Aceite** — Contrato versionado com decisões confirmadas e pendências identificadas por responsável. Manter F01 pendente enquanto houver incompatibilidade que impeça o primeiro teste físico.

## B08 — Revisão e versão de referência

- [ ] Reproduzir instalação e execução Linux em clone limpo. Executar a suíte final, Ruff e testes web offline na mesma revisão.
- [ ] Atualizar README, contrato, UML e ADRs afetados. Documentar os dois ambientes, limitações, instruções de recuperação e resultados simulados. Registrar pendências de licença, autoria e atribuição BEST.
- [ ] Registrar commit de referência, comandos, dados de teste, falhas, correções e riscos restantes. Propor versão para integração sem publicar automaticamente.

Evidência (parcial): `docs/validation/plano-b/B08_RELATORIO_FINAL.md`. Commit de referência: `7f183cf`. Depende da B06.

**Aceite** — O professor consegue reproduzir a demonstração a partir do README. A equipe identifica qual versão usar e quais pontos dependem de teste físico. F01 continua separada do Plano B.

## Registro mínimo por atividade

Em docs/validation/, registrar ID, revisão, alterações, testes executados, evidências, falhas e pendências. Em cada falha, anotar cenário, causa confirmada ou hipótese, correção e reteste. Atualizar o quadro apenas com evidência. Evitar repetir o conteúdo do README nos relatórios.

## Prompt curto para o Claude Code

> Siga o CLAUDE.md e docs/PLANO_B_ESTABILIZACAO.md. Verifique se a B01 já está comprovada e indique lacunas sem repetir trabalho concluído. Priorize a B02 para a apresentação, com dois designs implementados no frontend existente, simulação verde e real azul. Preserve a origem de cada ensaio e mantenha o azul sem dados fictícios. Execute o roteiro de aceite, registre evidências e resuma resultados e pendências. Não inicie a F01.
