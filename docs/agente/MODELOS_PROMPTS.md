# proj_infiltro — modelos de prompts para o Claude Code

**Versão:** 1.0 | **Data:** 15/12/2026 | **Referência:** `docs/PLANO_ATIVIDADES.md`, versão 1.0

Repositório: https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro

## Como utilizar

Salve este arquivo em `docs/agente/MODELOS_PROMPTS.md`. Abra o Claude Code na raiz do repositório. Copie somente o prompt correspondente à atividade que deseja executar. Cada bloco é autossuficiente como instrução de trabalho, mas pressupõe acesso ao `CLAUDE.md`, ao plano e ao código local. A numeração e as dependências seguem o plano original; não há divisão por dias. A05 e A06 podem avançar independentemente após A04; A12 e A13 após A11. Não inicie F01 sem autorização expressa.

Os prompts não substituem os requisitos e critérios de aceite dos documentos originais. O plano é a referência de acompanhamento; este arquivo é um roteiro operacional. Se houver alteração aprovada no plano, revise também os prompts correspondentes.

## Índice

| ID | Atividade | Dependências |
|---|---|---|
| A01 | Auditoria e baseline | — |
| A02 | Arquitetura, UML e decisões | A01 |
| A03 | Estrutura modular, ambiente e ferramentas | A02 |
| A04 | Contrato de dados e compatibilidade | A02, A03 |
| A05 | Gateway mockado único | A04 |
| A06 | Registro e identificação de equipamentos | A04 |
| A07 | Campanha e sessões de coleta | A06 |
| A08 | Persistência individual e histórico | A04, A07 |
| A09 | Recepção e distribuição | A05, A06, A07, A08 |
| A10 | Consolidação e CSV geral | A08, A09 |
| A11 | Exportações e API | A09, A10 |
| A12 | Dashboard geral | A11 |
| A13 | Dashboard individual | A11 |
| A14 | Integração, robustez e testes offline | A12, A13 |
| A15 | Documentação, reprodução e entrega MVP | A14 |
| F01 | Integração física ESP32 (futura) | A15, aprovação e contrato hardware |

## Prompt inicial — preparação de uma nova sessão

Use ao iniciar o trabalho em um novo contexto ou retomar após uma interrupção.

```text
Você está trabalhando no proj_infiltro, repositório https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro.
Leia integralmente CLAUDE.md, docs/PLANO_ATIVIDADES.md e docs/SETUP_SKILLS.md. Consulte os ADRs e registros de validação existentes. Inspecione git status, branch e commit, sem apagar alterações locais. Identifique a próxima atividade desbloqueada e as evidências de conclusão das dependências. Verifique as skills realmente disponíveis, sem instalar nada automaticamente.
Resuma o estado atual, as pendências, a próxima atividade recomendada e os riscos. Não altere código nem inicie uma atividade ainda. Aguarde minha indicação da etapa a executar.
Use caveman somente na comunicação operacional; mantenha precisão técnica e documentação completa.
```

## A01 — Auditoria e baseline

**Dependências:** nenhuma. **Skills:** `writing-plans`, `systematic-debugging` (se necessário), `proj_infiltro-docs`, `verification-before-completion`.

```text
Execute exclusivamente A01 — Auditoria e baseline do proj_infiltro.
Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md e docs/SETUP_SKILLS.md. Confira git status, branch e commit; preserve alterações locais. Use writing-plans para organizar a auditoria, systematic-debugging para investigar falhas e proj_infiltro-docs para os registros. Use verification-before-completion antes de concluir; se alguma skill estiver indisponível, registre e aplique o procedimento manualmente.
Inspecione o código, dependências, scripts, README, API, simulador, frontend, persistência, testes e histórico. Mapeie responsabilidades, acoplamento, duplicações, estado global, limite de equipamentos, contratos e política de reenvio. Classifique o que deve ser mantido, movido, dividido ou descontinuado, com justificativa. Verifique se existe CSV geral e se os CSVs individuais e históricos funcionam.
Execute a suíte existente em Linux/venv e faça uma simulação com pelo menos dois instrumentos usando dados temporários, sem interferir nos dados reais. Registre comandos, versões, resultados e lacunas. Não refatore código nesta etapa nem esconda falhas preexistentes.
Entregue docs/validation/baseline.md com referência ao commit e mapa de regressão das funções existentes. Atualize o README apenas se necessário para distinguir fatos observados de alegações não verificadas. Atualize o status do plano somente com evidência. Relate arquivos, testes, bloqueios e próxima etapa; encerre sem iniciar A02.
```

## A02 — Arquitetura, UML e decisões

**Dependências:** A01. **Skills:** `writing-plans`, `requesting-code-review`, `proj_infiltro-docs`, `verification-before-completion`.

```text
Execute exclusivamente A02. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md e a baseline A01. Confirme a conclusão da dependência e preserve a árvore de trabalho. Use writing-plans, requesting-code-review, proj_infiltro-docs e verification-before-completion; registre skills indisponíveis.
Defina a arquitetura alvo como monólito modular Python/Flask orientado a objetos, por funcionalidades: gateway, devices, experiment, distribution, storage, export e dashboard. Especifique classes, fronteiras, direção das dependências e composition root, evitando abstrações artificiais. Preserve tecnologias e funcionalidades existentes úteis.
Elabore docs/architecture.md e fontes UML editáveis em docs/uml/: use_case.puml e sequence.puml. Casos de uso: Operador e ESP principal, receber/identificar medições, listar, visualizar geral/individual, baixar CSV geral/individual, iniciar/encerrar coleta. Sequência: campanha, ingestão em loop, validação, identificação, persistência, consultas, download e falhas. Represente uma única fonte central e N instrumentos; não represente comunicação direta entre cada instrumento e a dashboard.
Crie ADRs proporcionais sobre compatibilidade, fonte única de persistência/consolidação, campanha/sessão, identificação e controles de coleta. Diferencie decisões aprovadas, propostas e pendências de hardware. Use hipóteses reversíveis para os mocks; não decida mudanças incompatíveis sem aprovação.
Revise consistência entre UML, arquitetura e critérios do plano; valide a sintaxe dos diagramas se houver ferramenta disponível, ou registre a limitação. Atualize README e status com evidência, relate decisões e encerre sem implementar A03.
```

## A03 — Estrutura modular, ambiente e ferramentas

**Dependências:** A02. **Skills:** `test-driven-development`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A03. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, baseline e arquitetura aprovada. Verifique dependências e git status; preserve alterações locais. Use test-driven-development, requesting-code-review, verification-before-completion e proj_infiltro-docs (registre indisponibilidade).
Organize incrementalmente o pacote app e o composition root/factory Flask, preservando entrypoints, rotas e scripts úteis existentes. Mova responsabilidades por funcionalidade, não por mera quantidade de arquivos. Centralize configurações e logging por módulo. Não crie módulos vazios, serviços desnecessários nem duas implementações concorrentes.
Configure o ambiente Linux reproduzível com venv, dependências coerentes, Ruff, .gitignore e .editorconfig conforme necessidade. Preserve lançadores legados sem prometer suporte não testado. Use testes de caracterização antes das movimentações.
Execute testes relevantes e a suíte de regressão, confira imports, ausência de dependências circulares e execução a partir da raiz. Revise o diff. Atualize o README com comandos efetivamente verificados, árvore de diretórios e referências arquiteturais; registre evidências e limitações. Marque A03 concluída apenas conforme os critérios do plano e encerre sem iniciar A04. Não faça commit, push ou instalação não autorizada.
```

## A04 — Contrato de dados e compatibilidade

**Dependências:** A02 e A03. **Skills:** `test-driven-development`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A04. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md e ADRs de contrato. Verifique dependências, estado Git e contrato real existente. Use test-driven-development, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre skills indisponíveis.
Modele uma Measurement imutável, contendo três grandezas: tempo decorrido, pressão do ar e pressão da coluna de água. Preserve como base tempo_ms, pressao_ar_kpa e pressao_coluna_agua_kpa, e metadados existentes como infiltrometro_id, ensaio_id, sequencia e gateway_id; confirme nomes no código antes de editar. Unidades/referências físicas ainda dependem de validação do hardware. Não realize conversão, arredondamento, filtragem ou cálculo científico.
Implemente validação estrutural de campos, tipos, valores finitos, tempo, IDs e sequência, sem impor limites científicos não acordados. Retire nivel_mm das novas coletas sem apagar dados legados; preserve compatibilidade ou documente migração/versionamento conforme ADR aprovado.
Escreva testes para entradas válidas, campos ausentes, tipos inválidos, NaN/inf, IDs malformados, tempo inválido, sequência e legado. Documente exemplos de payload, dicionário de dados, metadados, unidades provisórias e respostas de erro em docs/data_contract.md. Atualize README, execute testes, revise diff e registre resultados. Atualize status somente com evidência e encerre sem iniciar A05/A06.
```

## A05 — Gateway mockado único

**Dependências:** A04. **Skills:** `test-driven-development`, `verification-before-completion`, `proj_infiltro-docs`; `systematic-debugging` quando houver falhas.

```text
Execute exclusivamente A05. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md e docs/data_contract.md; confira dependências e git status. Use test-driven-development, verification-before-completion e proj_infiltro-docs; use systematic-debugging se ocorrer erro. Registre skills indisponíveis.
Refatore o simulador existente para representar uma única ESP principal (MockGateway), fonte central de N infiltrômetros. Utilize o mesmo contrato de ingestão HTTP previsto para o hardware, reaproveitando a API disponível; não crie simuladores que enviem dados diretamente à interface. Se a integração completa depender de A09, teste a fronteira/payload agora e registre o teste ponta a ponta pendente.
Permita configurar quantidade de equipamentos, IDs, frequência/intervalo e cenários determinísticos com relógio controlável e seed quando útil. Gere medições intercaladas com apenas as três grandezas e os metadados contratuais. Mantenha simulação em lote e tempo real quando já existentes. Simule atraso, reenvio e desconexão sem depender de ESP física.
Teste N=1, 2, 4 e pelo menos 5, identificação correta, payload válido, repetibilidade e cenários de falha. Documente comando de execução Linux e deixe claro que os dados são simulados. Atualize README e evidências, confira critérios de aceite e encerre sem avançar para outra etapa.
```

## A06 — Registro e identificação de equipamentos

**Dependências:** A04. **Skills:** `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A06. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md e ADRs de identificação. Confira dependências e git status. Use test-driven-development, systematic-debugging quando necessário, verification-before-completion e proj_infiltro-docs; registre indisponibilidade.
Implemente ou refatore Device e DeviceManager, com responsabilidade de identificar, registrar, consultar e listar infiltrômetros e controlar seus estados de comunicação. Mantenha um único gateway lógico, distinguindo gateway_id de infiltrometro_id. Siga a política de registro/seleção aprovada em A02; se ainda pendente, mantenha o comportamento legado ou hipótese reversível documentada, sem quebra de contrato.
Não fixe o número de equipamentos em quatro; suporte N configurável sem misturar estado ou dados. Uma falha ou ausência de um instrumento não deve apagar nem bloquear os demais. Valide IDs conforme A04; não use IDs externos como caminhos sem proteção. Não grave CSV diretamente no DeviceManager.
Teste identificação de múltiplos dispositivos, desconhecidos, IDs inválidos, duplicação de registro, isolamento de estado e queda de um instrumento. Revise logs com contexto e testes de regressão. Atualize documentação/README afetados, registre evidências e status e encerre sem iniciar A07.
```

## A07 — Campanha e sessões de coleta

**Dependências:** A06. **Skills:** `test-driven-development`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A07. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e ADRs. Confira dependência, Git e comportamento existente. Use test-driven-development, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre skills indisponíveis.
Modele a campanha geral e as sessões/ensaios por infiltrômetro com associação explícita. Implemente ou refatore Experiment e ExperimentManager para controlar início, estado, encerramento e associação correta das medições. Preserve controles atuais até decisão aprovada sobre início/fim geral ou individual. Não presuma sincronização dos relógios dos instrumentos. A coleta deve ser independente do navegador.
Defina comportamento para nova campanha, reinício, encerramento concorrente e pacote tardio ou de sessão errada. Evite sobrescrita de histórico e identifique corretamente cada ensaio. Não implemente nesta etapa o armazenamento completo de A08; teste o ciclo com dependências controladas e registre integrações pendentes.
Teste transições válidas/inválidas, associação entre campanha e sessões, isolamento, encerramento e reinício. Documente políticas, hipóteses e riscos, atualize README, execute testes e revise o diff. Registre evidências e status; encerre sem iniciar A08.
```

## A08 — Persistência individual e histórico

**Dependências:** A04 e A07. **Skills:** `test-driven-development`, `systematic-debugging`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A08. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e ADR de persistência. Confirme dependências e git status. Use test-driven-development, systematic-debugging em falhas, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre indisponibilidade.
Refatore o armazenamento CSV em um repositório encapsulado, isolado por equipamento/ensaio/campanha. Preserve dados e formatos legados, escrita incremental, metadados essenciais, deduplicação por sequência e detecção de conflito. O reenvio idêntico não pode duplicar linhas, inclusive após reinício. Garanta sincronização de escrita e encerramento; não confirme persistência que falhou.
Mantenha separação entre armazenamento interno e export individual com as três grandezas. Preserve os metadados técnicos necessários à recuperação. Proteja caminhos, não use dados reais nos testes e não sobrescreva arquivos históricos. Preserve valores de pressão e tempo sem tratamento.
Teste com diretório temporário: mistura de instrumentos, duplicata/conflito, concorrência, reinício, falha de I/O, histórico e encerramento. Verifique recuperação e ausência de falso sucesso. Documente estrutura dos arquivos, integridade e limitações; atualize README, registre testes e status, revise diff e encerre sem iniciar A09.
```

## A09 — Recepção e distribuição

**Dependências:** A05, A06, A07 e A08. **Skills:** `test-driven-development`, `systematic-debugging`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A09. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e ADRs; confira todas as dependências e git status. Use test-driven-development, systematic-debugging se necessário, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre skills indisponíveis.
Integre GatewayReceiver e DataRouter ao gateway mockado, DeviceManager, ExperimentManager e repositório individual. Separe a rota Flask da regra de negócio. Receba pela fronteira HTTP central, valide estruturalmente, resolva gateway/instrumento/campanha/ensaio, encaminhe e confirme somente após persistência conforme contrato. Atualize a fonte de leitura da dashboard sem duplicar lógica. Não calcule nem trate cientificamente os valores.
Teste integração com medições intercaladas de vários instrumentos, pacote inválido, ID desconhecido, duplicata, conflito, falha de I/O, encerramento concorrente e coleta sem navegador. Garanta que uma falha não misture dados nem interrompa desnecessariamente outros equipamentos. Preserve API e códigos de resposta úteis ou siga migração aprovada.
Execute testes relevantes, revise dependências entre módulos e registre exemplos de requisições/respostas, logs e resultados observados. Atualize README e contrato se afetados. Marque status conforme evidências e encerre sem implementar A10.
```

## A10 — Consolidação e CSV geral

**Dependências:** A08 e A09. **Skills:** `test-driven-development`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A10. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e ADR de persistência. Verifique dependências e Git. Use test-driven-development, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre skills indisponíveis.
Implemente o CSV geral de uma campanha, contendo infiltrometro_id e as mesmas três grandezas do export individual. Siga o ADR aprovado: preferencialmente derive um snapshot consistente dos CSVs individuais persistidos, materializando quando necessário, para evitar dupla gravação divergente. Se a estratégia aprovada exigir dois arquivos físicos atualizados, implemente reconciliação e recuperação de falha parcial. Não use tempo individual como relógio global nem invente linhas para preencher lacunas.
Preserve precisão, ordenação determinística documentada, separação de campanhas e compatibilidade de formato. Não faça agregação estatística, soma de pressões, interpolação ou filtragem.
Teste campanha vazia, histórico, escrita concorrente, duplicatas e N equipamentos. Em um snapshot comum, verifique que o total de linhas gerais equivale à soma das individuais e que a projeção por ID corresponde ao individual, na ordem definida ou pela identidade das medições. Registre a estratégia e evidências, atualize README/contrato, revise diff e encerre sem iniciar A11.
```

## A11 — Exportações e API

**Dependências:** A09 e A10. **Skills:** `test-driven-development`, `webapp-testing`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A11. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e ADRs. Verifique dependências, rotas existentes e Git. Use test-driven-development, webapp-testing quando houver interface disponível, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre limitações.
Implemente ou refatore CSVExporter, controllers e rotas Flask para disponibilizar CSV geral e individual por campanha/ensaio, independentemente da página selecionada. Preserve URLs legadas úteis ou documente migração aprovada. Exponha API consistente para listar e consultar instrumentos/medições/estados/histórico necessários à dashboard, sem colocar regras de domínio nas rotas.
Defina nomes de arquivos, MIME, Content-Disposition, delimitador, encoding (legado UTF-8 BOM e ponto e vírgula), respostas de ID inválido/ausente, dados vazios e downloads durante a coleta. Use snapshots coerentes e proteja caminhos contra traversal. O geral deve incluir o ID de origem; o individual deve conter somente as três grandezas no novo formato.
Teste via Flask client e, se disponível, navegador: downloads gerais e individuais, históricos, IDs inválidos, arquivo correto e consistência durante coleta. Documente endpoints e exemplos reais de uso. Atualize README, execute regressões, revise diff, registre evidências e status e encerre sem iniciar A12/A13.
```

## A12 — Dashboard geral

**Dependências:** A11. **Skills:** `webapp-testing`, `frontend-design` (quando necessário), `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A12. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, arquitetura e API. Confira dependências e git status. Use webapp-testing, frontend-design somente se necessário, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre skills indisponíveis.
Refatore a visão geral existente para exibir um gateway, N infiltrômetros, identificação, duas pressões, tempo e estados de comunicação/coleta. Apresente comparação visual dos valores brutos sem agregação científica ou tratamento. Disponibilize download geral e acesso às visões individuais. Preserve aparência e recursos úteis; não redesenhe tudo sem justificativa.
Modularize JavaScript por responsabilidades (API, lista de dispositivos, gráficos, controles e inicialização), usando classes quando houver estado/comportamento. Preserve SVG local ou solução leve existente, sem CDN ou novo framework. A interface não deve iniciar a aquisição apenas por estar aberta.
Teste com navegador e mock: atualização sem recarregar toda a página, N variáveis, dados distintos, indicação de simulação, estado vazio, erro/offline e download correto. Se o navegador não estiver disponível, documente bloqueio; não declare teste realizado. Atualize README com uso e evidências reais, revise diff, registre status e encerre sem iniciar A13/A14.
```

## A13 — Dashboard individual

**Dependências:** A11. **Skills:** `webapp-testing`, `frontend-design` (quando necessário), `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A13. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, arquitetura e API. Confira dependências, Git e funcionalidade individual existente. Use webapp-testing, frontend-design somente se necessário, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre indisponibilidade.
Preserve e refatore seleção e troca de infiltrômetros, leituras das duas pressões, tempo, histórico, tabelas e gráficos individuais. Remova nivel_mm das novas visualizações sem apagar histórico legado. Garanta que o CSV baixado corresponda ao equipamento e ensaio selecionados, e que o acesso individual não dependa de a coleta estar parada.
Separe responsabilidades JavaScript, reutilize componentes comuns da visão geral quando útil e não duplique a lógica de API. Proteja a troca rápida de equipamento contra respostas assíncronas antigas, atualizações atrasadas e mistura de estado. A navegação não pode interromper a coleta de nenhum dispositivo.
Teste com navegador e pelo menos dois instrumentos: troca rápida, estados vazios/erro, histórico, gráficos, download individual e continuidade da aquisição. Quando A12 já existir, teste a transição geral↔individual. Registre resultados reais e limitações. Atualize README, revise diff e status, encerre sem iniciar A14.
```

## A14 — Integração, robustez e testes offline

**Dependências:** A12 e A13. **Skills:** `systematic-debugging`, `test-driven-development`, `webapp-testing`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Execute exclusivamente A14. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md (incluindo matriz T01–T14), docs/SETUP_SKILLS.md, ADRs e evidências anteriores. Confirme dependências e Git. Use systematic-debugging antes de corrigir falhas, test-driven-development para regressões, webapp-testing, requesting-code-review, verification-before-completion e proj_infiltro-docs; registre indisponibilidade.
Execute a suíte unitária, integração Flask, Ruff e testes de navegador em Linux. Teste N=1,2,4,5+, medições intercaladas, perda/reenvio, conflito, pacote inválido, reinício, falha de I/O, equipamento offline, histórico, downloads durante/ao fim e coleta sem navegador. Valide preservação de valores, ausência de mistura, consistência do geral com individuais e proteção dos caminhos. Use dados temporários simulados.
Verifique execução offline após instalação em ambiente realmente desconectado/isolado quando possível: assets, dashboard, mock e exportações. Se a condição não for verificável, registre a limitação. Meça desempenho somente com procedimento e ambiente documentados, sem fabricar metas ou resultados. Revise segurança local, dependências, logs e acoplamento; corrija falhas com testes de regressão, sem ampliar escopo.
Produza relatório em docs/validation/ com matriz de cenários, comandos, versões, commit, resultados, falhas e riscos. Atualize README e plano; não marque concluído se houver teste obrigatório falho ou não executado. Nenhuma validação física deve ser alegada. Encerre sem iniciar A15.
```

## A15 — Documentação, reprodução e entrega MVP

**Dependências:** A14. **Skills:** `proj_infiltro-docs`, `requesting-code-review`, `verification-before-completion`.

```text
Execute exclusivamente A15. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, ADRs, UML, contrato, código e evidências de todas as etapas. Confira dependências e Git. Desative Caveman para toda documentação; use proj_infiltro-docs, requesting-code-review e verification-before-completion, registrando indisponibilidade.
Revise o README como documento técnico central do software de pesquisa. Garanta contexto e objetivo, referência BEST, escopo, arquitetura e UML, estrutura de módulos, tecnologias/versões verificadas, instalação Linux reproduzível, execução offline, tutorial de simulação, visão geral e individual, contrato/dicionário de dados, CSVs, integridade, testes reais, troubleshooting, limitações, contribuição, referências e atribuição/licença conforme confirmação. Vincule detalhes a docs/; sincronize CHANGELOG, ADRs e diagramas com o código.
Reproduza instalação e uso a partir de clone limpo quando viável e autorizado, sem modificar arquivos reais. Registre commit, ambiente, comandos, procedimentos, dados simulados e resultados observados. Prepare evidências úteis à metodologia, resultados e discussão do futuro artigo; não invente resultados, autoria, licença, DOI ou validação de hardware. Crie CITATION.cff somente quando os metadados forem confirmados.
Verifique downloads gerais/individuais, critérios de aceite de todas as etapas e lista de pendências. Atualize plano e relatório de entrega, identifique lacunas e solicite revisão do responsável. Não publique, faça push ou inicie F01 automaticamente.
```

## F01 — Integração física ESP32 (somente futura)

**Dependências:** A15 concluída, autorização expressa e contrato de hardware aprovado. **Skills:** `writing-plans`, `test-driven-development`, `systematic-debugging`, `webapp-testing`, `requesting-code-review`, `verification-before-completion`, `proj_infiltro-docs`.

```text
Prepare F01 somente se houver autorização explícita do responsável. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, contrato e evidências do MVP. Se A15, autorização ou contrato de hardware aprovado estiverem ausentes, não implemente nem teste integração física; liste os bloqueios e encerre.
Use writing-plans para elaborar um plano de integração separado. Alinhe transporte/protocolo, unidade e referência das pressões, identificação de gateway/instrumentos, frequência, relógios, sessões, início/fim e reenvio. A topologia permanece N infiltrômetros → ESP principal → Wi-Fi local → notebook. Não implemente firmware ou altere hardware sem escopo autorizado.
Quando os pré-requisitos estiverem satisfeitos, implemente apenas o adaptador da ESP principal na fronteira já existente; mantenha o mock para regressão. Preserve distribuição, persistência e interface tanto quanto possível; teste contratos antes de modificar comportamento. Use test-driven-development, systematic-debugging para falhas, webapp-testing, revisão e verification-before-completion.
Execute os testes físicos autorizados com protocolo e evidências separados dos simulados. Registre hardware, firmware/versão, ambiente, procedimentos, resultados reais, perda/reenvio, consistência CSV e limitações. Não realize cálculos científicos nem alegue desempenho ou validação sem dados. Atualize README, contrato, UML, ADRs e plano com proj_infiltro-docs. Não publique nem avance para atividades externas ao escopo.
```

## Prompt auxiliar — corrigir um erro sem ampliar a etapa

```text
Leia CLAUDE.md, o plano e as evidências da atividade em andamento. Investigue o erro [descreva o sintoma e inclua logs/comandos]. Use systematic-debugging: reproduza, identifique o módulo e a causa raiz, formule hipótese e teste-a antes de alterar código. Use test-driven-development para criar teste de regressão que falhe antes da correção quando viável. Faça a menor correção compatível com a arquitetura, preserve contratos e outros módulos. Execute testes relevantes e regressão; revise o diff e use verification-before-completion. Atualize documentação e registro com proj_infiltro-docs. Não avance para outra atividade; relate o que foi efetivamente verificado e o que continua bloqueado.
```

## Prompt auxiliar — retomar ou revisar uma atividade

```text
Revise a atividade [Axx] do plano sem iniciar a seguinte. Leia CLAUDE.md, docs/PLANO_ATIVIDADES.md, docs/SETUP_SKILLS.md, git status/diff e registros de evidência. Compare cada critério de aceite com código e testes observados. Use requesting-code-review e verification-before-completion; execute os testes faltantes quando viável. Com proj_infiltro-docs, confira README, contrato, diagramas e registros afetados. Classifique cada critério como verificado, falho ou não executado, com evidência. Não marque concluído se restar critério obrigatório não atendido. Não corrija problemas fora do escopo nem faça commit/push sem autorização. Apresente a decisão de status e a próxima ação recomendada.
```

## Padrão de encerramento de cada atividade

O agente deve atualizar o registro de execução do plano e entregar ao responsável um resumo contendo:

- ID e status da atividade, dependências verificadas e referência do Git (commit ou working tree).
- Arquivos modificados e responsabilidades alteradas; decisões e ADRs.
- Skills efetivamente usadas e alternativas manuais, quando indisponíveis.
- Comandos executados, resultados reais e caminhos para evidências.
- Critérios de aceite verificados, não executados ou falhos, com justificativa.
- Alterações no README e documentação associada; limitações e riscos remanescentes.
- Próxima atividade desbloqueada, sem executá-la automaticamente.

Para todas as atividades: Caveman apenas em comunicações operacionais; não reduzir a qualidade do código, README, documentação técnica, evidências ou explicações críticas. Não marcar uma etapa como pronta por mera conclusão da escrita. Não alterar o repositório remoto, publicar, instalar plugins ou executar ações destrutivas sem autorização.
