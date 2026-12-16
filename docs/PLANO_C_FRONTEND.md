# Plano C — Operação em campo e melhoria do front-end

**proj_infiltro · 15/12/2026 · Proposta para o Claude Code · Sem alterações no software**

[Repositório](https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro) · [Código revisado da main em 66ec552](https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro/tree/66ec55220d5a78dcc48796459603a44e57e8dc5b) · [Relatório B08 atualizado](https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro/blob/66ec552/docs/validation/B08_RELATORIO_FINAL.md)

**Objetivo** — Permitir que uma pessoa sob sol forte confira a ESP e os equipamentos, inicie a coleta sem digitar, acompanhe os dois canais e saia com os arquivos corretos. Usar a simulação aprovada como referência visual e o projeto Flask como base de implementação.

## 1. O que mudou na main

O commit `7f183cf` implementou a base de referência do Plano B. O commit `66ec552` registrou essa referência na documentação. O B08 publicado informa 341 testes aprovados e Ruff limpo naquela execução. Esta revisão foi estática. Os testes não foram reexecutados para escrever o plano.

| Evidência no código revisado | Decisão para o Plano C |
|---|---|
| `web/templates/_ambiente.jinja`, `web/assets/painel.css` e `environments.py` já separam real e simulado em dois temas. | Manter rotas e componentes compartilhados. Melhorar contraste, posição e hierarquia. |
| `painel.jinja` mostra instrumentos e gráficos antes do formulário. `_selecao.jinja` escolhe os primeiros N IDs ou pede uma lista digitada. | Colocar a ação da etapa atual no topo. Trocar a quantidade inicial por seleção explícita com contagem automática. |
| O README menciona 1 a 4 no fluxo básico. O servidor aceita IDs adicionais e o simulador suporta N. | Corrigir a descrição ao entregar a nova seleção. Testar mais de quatro e IDs fora de sequência. |
| `devices/connection_status.py` estima comunicação pelo horário de recebimento. `GET /api/gateways/<id>` informa ensaios à ESP. | Nenhum dos dois confirma presença antes da primeira leitura. Separar descoberta, ocupação e comunicação. |
| `pages.py` exige nome no real, gera nome no simulado e redireciona conforme a quantidade. `MockGateway.run` encerra os ensaios ao fim das rodadas. | Adotar o mesmo fluxo para um ou N instrumentos e contemplar término automático. |
| `export/csv_exporter.py` oferece geral de quatro colunas. A API individual já oferece bruto. | Acrescentar o bruto consolidado e promover os dois downloads brutos. Manter os simplificados. |
| `series.js`, `overview.js` e `device-view.js` já usam cursores. A página individual ainda abre com a tabela inteira. | Conservar a atualização incremental e limitar o HTML inicial. |

Caminhos Python da tabela relativos a `infiltro/modules/`, com páginas, API e ambientes em `dashboard/`. A B06 prolongada, o acordo físico B07 e a validação de hardware F01 continuam separados. O teste curto da B06 não comprova estabilidade prolongada.

## 2. Fluxo de referência e metas de uso

| Tela | Primeira área visível | Ação principal |
|---|---|---|
| Novo ensaio | Ambiente, ESP principal, nome sugerido, quantidade selecionada e cartões por ID | **Iniciar ensaio** ou **Iniciar simulação** |
| Coleta em andamento | Nome, ESP, cronômetro, conectados/participantes, leituras e aviso de falha | **Encerrar coleta** com confirmação |
| Infiltrômetro | ID, campanha, estado, última leitura e as duas pressões | **Baixar CSV bruto · INF-02** |
| Coleta encerrada | Resumo, duração, registros, equipamentos e eventuais falhas | **Baixar CSV bruto geral** |
| Histórico | Ambiente, data, nome, ESP, estado e participantes | Reabrir campanha ou baixar arquivo identificado |

Metas propostas para a validação, medidas a partir da tela indicada e sem contar o diálogo de salvamento do navegador.

- Uma ESP elegível e seleção automática válida — iniciar com **um toque e zero digitação**.
- Da visão geral ao bruto individual — **dois toques**, um no equipamento e outro no download.
- Da coleta ao bruto geral — **três toques**, encerrar, confirmar e baixar. Após término automático, apenas baixar.
- Em 1280 × 800, com cinco disponíveis, mostrar a ação principal sem rolagem. Em 390 × 844, manter ação e contagem acessíveis sem cobrir conteúdo ou foco.

Na interface, “ensaio” é a tarefa do operador. Internamente, uma campanha reúne os ensaios individuais de uma única ESP. Sempre explicitar se a ação afeta um instrumento ou toda a campanha.

## 3. Atividades em ordem de execução

Todas começam pendentes. Executar na ordem abaixo, sem prazo artificial. C03 e C06 incluem o suporte mínimo de servidor necessário para que a tela seja fiel aos dados.

### [x] C01 — Registrar a linha de base

- Comparar branch, HEAD, status, arquivos não rastreados e diferenças locais com a referência acima. Se houver acesso, atualizar as referências remotas com `git fetch origin` e conferir `origin/main`. Preservar mudanças locais. Ajustar o plano se algo já estiver pronto.
- Ler `CLAUDE.md`, trechos relevantes do README, B08, contratos, templates e testes afetados. Conferir seletores usados pelo Playwright antes de mudar o HTML.
- Em diretório temporário, registrar o percurso atual com uma e cinco unidades, incluindo término automático, retorno pelo histórico e colunas reais dos downloads. Capturar telas de referência e contar ações.
- **Aceite** — evidência inicial com commit, falhas preexistentes e lista objetiva de diferenças. Executar apenas a caracterização pertinente. Nenhuma alteração funcional.

### [x] C02 — Organizar a interface compartilhada

- Trabalhar em `_ambiente.jinja`, `painel.jinja`, `infiltrometro.jinja`, `painel.css` e `tema.js`. Extrair componentes comuns apenas onde houver repetição. Manter `/painel`, `/painel/real` e `/painel/simulado`.
- Cabeçalho compacto com proj_infiltro, ícone e rótulo de ambiente sempre visíveis. Simulado verde (#08794F e #07573D), real azul (#175AC9 e #103F8D). Usar variáveis, ajustar contraste por tema e preservar a preferência claro/escuro na navegação.
- Uma ação dominante por estado, texto de 16–18 px, leituras de 24–32 px, cronômetro de 32–40 px e controles de pelo menos 48 px. Mirar contraste de 4,5:1 no texto normal e 3:1 em componentes e texto grande. Evitar depender de cor, hover ou animação.
- **Aceite** — distinguir ambientes sem cor, navegar por teclado com foco visível e testar os quatro pares ambiente × tema. Trocar de ambiente não encerra coleta nem transporta dados.

### [x] C03 — Mostrar a ESP e selecionar os infiltrômetros

- Definir em `devices/` uma interface pequena de consulta de disponibilidade por origem e gateway. Retornar ID, estado de presença, ocupação e instante da última confirmação, quando existentes. Consumir a mesma regra na página e na validação de início. Usar o módulo de gateway para fornecer o cenário simulado.
- Cenário de demonstração sugerido — ESP-01 com cinco disponíveis e um offline. ESP-02 com três disponíveis como cenário alternativo. Apenas uma ESP por campanha. Permitir simular também zero disponíveis e um ocupado. Quantidades configuráveis.
- No real, aguardar inventário ou sinal periódico acordado com a equipe. Enquanto faltar descoberta, mostrar **Aguardando equipamento** e preservar a abertura manual existente em **Configuração manual**, com aviso de presença não confirmada. Não tratar cadastro, ensaio aberto ou leitura antiga como descoberta. Não gerar medições fictícias no ambiente real.
- Refatorar `_selecao.jinja`, `_gateways.jinja`, `_unidades.jinja`, `controls.js` e a adaptação em `selecao.py` conforme necessário. Se houver uma ESP elegível, escolhê-la. Se houver várias, pedir escolha explícita. Exibir cartões com checkbox, ID e estado. Pré-marcar somente disponíveis online e livres. Offline e ocupado ficam visíveis, bloqueados e com motivo.
- Exibir **5 selecionados de 6**, **Selecionar disponíveis**, **Limpar** e **Atualizar**. Derivar quantidade dos IDs. Depois de uma edição manual, preservar exclusões e avisar sobre novidades sem adicioná-las. Se um selecionado cair, avisar e pedir revisão. Ao trocar ESP, descartar seleção anterior e ignorar respostas atrasadas.
- **Aceite** — selecionar somente INF-02 e INF-05, atualizar e iniciar exatamente esses IDs. Cobrir zero, um, cinco e mais de cinco, troca de ESP e conflito. Nenhuma quantidade fixa na regra de negócio.

### [x] C04 — Iniciar sem preencher formulários

- Mostrar **Novo ensaio** no topo quando não houver coleta ativa no contexto. Sugerir nome com data e hora local, editável e válido no servidor. Manter identificadores internos independentes do nome.
- Recolher configurações avançadas. Na simulação, manter as opções existentes de 5, 10 e 20 leituras, envio imediato e temporizado. Sugerir 20 temporizadas para permitir uma demonstração. Não impor esses limites à coleta real.
- Enviar os IDs selecionados explicitamente. Preservar compatibilidade com os campos antigos. Revalidar origem, ESP, disponibilidade e ocupação no servidor, usando o controle de concorrência de `ExperimentManager`. Preservar a exceção manual para presença desconhecida. Bloquear duplo clique, tratar 409 sem perder a seleção e não deixar abertura parcial silenciosa.
- Direcionar para a campanha efetivamente iniciada, inclusive com uma unidade. Na simulação assíncrona, mostrar **Iniciando** até a confirmação. Evitar escolher a campanha mais recente por posição.
- **Aceite** — início padrão em um toque, sem digitar. Duas abas concorrentes não duplicam ensaios. Nome inválido e conflito aparecem junto ao controle, sem exibir JSON cru.

### [x] C05 — Acompanhar a campanha e encerrar com segurança

- Recolher a configuração durante a coleta. Mostrar resumo, total de registros, instrumentos comunicando, última atualização e cartões clicáveis. Distinguir **Aguardando primeira leitura**, **Recebendo**, **Sem comunicação** e **Falha de leitura**. Diferenciar perda do servidor de perda de um sensor.
- Calcular a duração visual a partir do estado temporal do servidor. Preservar o tempo de cada instrumento. Reabrir a página ou mudar de tela não reinicia a coleta. Manter a campanha selecionada ao voltar.
- Em `controls.js` e `dashboard/api.py`, conferir o alcance do encerramento. A rota por gateway atual encerra todos os ativos da ESP. Vincular a ação à campanha exibida e validar a identidade sob lock, evitando que uma aba antiga encerre uma campanha nova. Preservar a rota antiga para clientes existentes.
- Confirmar com ESP e número de ensaios afetados. Na simulação temporizada, coordenar cancelamento do trabalho correspondente e encerramento idempotente. Esperar confirmação do servidor. Tratar término automático, cancelamento do diálogo, erro e repetição.
- **Aceite** — recarregar durante a coleta, interromper uma simulação e deixar outra terminar naturalmente. Ambas chegam ao resumo correto. Uma página desatualizada não encerra outra campanha.

### [x] C06 — Entregar o CSV bruto geral e a tela final

| Arquivo | Contrato |
|---|---|
| Individual bruto | Reutilizar `GET /api/ensaios/<id>/csv?formato=bruto` com o conteúdo original. |
| Individual simplificado | Preservar `GET /api/ensaios/<id>/csv` e suas três colunas. |
| Geral simplificado | Preservar `GET /api/campanhas/<id>/csv` com ID e três grandezas. |
| Geral bruto | Proposta aditiva `GET /api/campanhas/<id>/csv?formato=bruto`. Aceitar também `simplificado` explícito e recusar formato desconhecido com 400. |

- Implementar em `CsvExporter` com `snapshot_many` e leitura estrita. Gerar sob demanda a partir dos individuais. Não escrever um segundo conjunto persistente. Não montar CSV a partir da tabela do navegador.
- Preservar as colunas v0 abaixo e acrescentar o contexto disponível nos metadados. Confirmar o cabeçalho no contrato antes de implementar.

```text
recebido_em;infiltrometro_id;ensaio_id;sequencia;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa;nivel_mm;campanha_id;gateway_id;origem
```

- Preservar precisão textual, vazios, separador e codificação compatíveis com os arquivos atuais. Manter `nivel_mm` somente por compatibilidade, sem gerar valores. Não inferir origem física nem preencher metadados desconhecidos. Documentar a limitação da API v0 quando a origem é omitida.
- Seguir a ordenação determinística do exportador vigente, distinguir ensaios repetidos do mesmo ID e evitar tratar relógios independentes como um único eixo cronológico. Preservar acesso aos arquivos anteriores ao v0 sem migrá-los.
- Ao encerrar, promover **Baixar CSV bruto geral** acima da dobra. Abaixo, atalhos por instrumento, opções simplificadas, **Novo ensaio** e histórico. Nome sugerido para o novo arquivo — `simulado_campanha_<id>_geral_bruto.csv`. Em coleta ativa, identificar download como parcial. Sem leituras, explicar a ausência. Em erro de integridade, bloquear o consolidado incompleto e manter os individuais íntegros disponíveis.
- **Aceite** — comparar o arquivo baixado com cada bruto individual do mesmo corte por ensaio e sequência, incluindo texto e contagem. Testar chegadas intercaladas, reenvio, valor vazio, arquivo defeituoso, isolamento entre campanhas e formatos antigos. Cada linha persistida aparece exatamente uma vez.

### [x] C07 — Abrir um infiltrômetro e baixar imediatamente

- Em `infiltrometro.jinja`, `_historico.jinja`, `device-view.js` e `pages.py`, levar ID, campanha e ensaio corretos ao detalhe. Destacar **Baixar CSV bruto · INF-02** junto ao título, antes dos gráficos. Disponibilizar o simplificado como opção secundária.
- Alternar entre participantes sem sair da campanha. Se houver mais de um ensaio do mesmo instrumento, identificar horário e ensaio de cada arquivo. Não substituir o ensaio escolhido pelo último global. Manter histórico por origem e aviso de origem desconhecida.
- **Aceite** — dois toques da visão geral ao arquivo. Conferir o conteúdo baixado de dois instrumentos e de duas campanhas com o mesmo ID. Voltar mantém contexto e coleta.

### [x] C08 — Melhorar a leitura e limitar a renderização

- Preservar os dois SVG de pressão do ar e pressão da coluna de água em função do tempo. Usar legendas por ID, marcadores ou traços distinguíveis, unidades do contrato e alternativa tabular. Não interpolar lacunas, suavizar, calcular infiltração ou converter pressão em nível.
- Exibir as últimas leituras primeiro, com acesso às anteriores sob demanda. Limitar também o HTML inicial servido por Flask. Preservar a série completa acessível e a exportação integral. Se necessário, propor paginação aditiva para recuperar registros anteriores sem perder cursores.
- Reutilizar `chart.js`, `series.js`, `overview.js` e `device-view.js`. Invalidar respostas pendentes ao mudar origem, campanha ou instrumento. Evitar redesenho sem dados novos.
- **Aceite** — com 1.204 linhas, verificar abertura limitada, consulta ao histórico, atualização sem duplicação e download integral. Comparar tamanho do HTML inicial e tráfego sem novidades com C01.

### [x] C09 — Validar uso em campo e recuperação

- Executar o fluxo completo em 1280 × 800 e 390 × 844. Conferir zoom, teclado, foco no diálogo e retorno ao botão, áreas de toque, nomes extensos e mensagens legíveis. Evitar rolagem horizontal da página.
- Simular servidor indisponível, instrumento atrasado, retorno da conexão, troca rápida de ambiente, arquivo defeituoso e navegação para trás. Manter as últimas leituras identificadas como desatualizadas. Não apresentar sucesso sem confirmação.
- **Aceite** — cumprir as metas da seção 2 nos cenários aplicáveis. Registrar capturas de preparação, coleta, detalhe e encerramento, além da espera real. Distinguir avaliação em tela de validação física sob sol, que permanece futura.

### [x] C10 — Consolidar evidências e documentação

- Rodar a suíte completa em ambiente isolado com arquivos temporários, incluindo Playwright e Ruff. Verificar operação sem internet e ausência de requisições externas. Registrar comandos, versões, resultados, testes omitidos e motivos.
- Fechar README com tutorial curto ilustrado, formatos de CSV, identificação de origem, limitações e solução de falhas. Atualizar contrato de dados, integração, changelog, ADRs e fontes UML com SVG/PNG quando afetados.
- Produzir `docs/validation/plano-c/C10_RELATORIO_FINAL.md` com comparativo antes/depois de toques, digitação, tamanho inicial, integridade dos downloads e pendências. Vincular evidências sem dados reais.
- **Aceite** — fluxo reproduzível por outra pessoa, sem regressões abertas de integridade ou isolamento. Indicar separadamente B06, B07 e F01. Nenhuma declaração de prontidão física baseada nos mocks.

## 4. Regras de execução e economia de tokens

1. Seguir `CLAUDE.md`, especialmente §§ 6–9. Consultar apenas as skills pertinentes. Usar comunicação operacional breve e documentação técnica completa.
2. Corrigir comportamento compartilhado na interface de origem e verificar consumidores. Manter exceções específicas no componente responsável. Preservar Flask, Jinja, CSS, JS modular e SVG local. Sem CDN, framework novo, banco, login ou firmware.
3. Antes de cada mudança, caracterizar o comportamento afetado. Executar testes por impacto e Ruff quando aplicável. Mudanças visuais exigem navegador nos ambientes afetados e ambos os temas para CSS. Ampliar para consumidores, contratos e integridade conforme o risco. Suíte completa na C10 ou antecipada por mudança estrutural de alto risco ou regressão incerta.
4. Atualizar somente documentação afetada em cada entrega. Manter um registro incremental em `docs/validation/plano-c/PLANO_C_EXECUCAO.md` com etapa, commit-base, arquivos, comandos, resultado, falhas, risco e próximo passo. Evitar repetir logs e relatórios no chat.
5. Manter o histórico intacto. Não publicar, criar commits, executar push ou iniciar hardware sem autorização. Em conflito de requisitos, registrar a decisão necessária e avançar apenas nas partes independentes.
