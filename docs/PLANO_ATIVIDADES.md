# proj_infiltro — plano de refatoração e implementação

**Versão:** 1.0 | **Referência:** 15/12/2026 | **Ambiente:** Linux | **Fase:** MVP com dados simulados

Repositório: https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro

## 1. Objetivo e limites

Refatorar incrementalmente o painel existente (Flask/Python) em um monólito modular orientado a objetos, por funcionalidades. Receber de um único gateway N infiltrômetros com dois canais de pressão e tempo; identificar e separar dados; apresentar visão geral e individual; exportar CSV geral e por instrumento. Preservar os dados originais, histórico, deduplicação e coleta independente do navegador. A análise científica ocorre em outro software. Sem firmware, BD, login, CDN em execução, conversão, filtragem ou cálculos científicos no MVP.

Ler `CLAUDE.md` e `docs/SETUP_SKILLS.md` antes de executar. Não há cronograma em dias. Cada atividade começa quando as dependências estão satisfeitas, conforme o responsável for trabalhando. Os estados abaixo dizem respeito ao **novo plano de refatoração**, não negam funções já implementadas. Auditoria necessária para reaproveitar o que existe. Não iniciar integração física sem autorização.

## 2. Diagnóstico inicial (a confirmar no clone)

O README público consultado descreve `app.py`, `armazenamento.py`, `simulador.py`, `selecao.py`, `iniciar_painel.py`, `web/`, `tests/`, scripts Linux e Windows. Há Flask, Pytest, API v0, dados por instrumento, simulador, históricos e gráficos SVG locais. Há seleção de 1–4 equipamentos, nível opcional, persistência com sequência e reenvio. A documentação pública é evidência de intenção, não de testes executados neste levantamento. A auditoria deve descobrir o estado real e a presença/ausência do CSV geral antes de alterar qualquer coisa.

## 3. Quadro de acompanhamento

Estados: `[ ]` pendente, `[~]` em andamento, `[x]` concluído com evidência, `[!]` bloqueado. Atualizar o quadro e os registros ao final de cada etapa. Percentual de progresso, se útil: número de etapas MVP concluídas / 15 × 100; não representa horas ou complexidade. Estado inicial: 0/15 etapas auditadas/concluídas neste plano, sem afirmar que o software está 0% implementado.

| ID | Atividade | Dependências | Status |
|---|---|---|---|
| A01 | Auditoria e baseline | — | [x] aprovado pelo responsável em 15/12/2026 |
| A02 | Arquitetura, UML e decisões | A01 | [x] aprovada pelo responsável em 15/12/2026, com decisões registradas nos ADRs |
| A03 | Estrutura modular, ambiente e ferramentas | A02 | [x] aprovada pelo responsável em 15/12/2026 |
| A04 | Contrato de dados e compatibilidade | A02, A03 | [x] aceita pelo responsável ao autorizar a continuidade em 15/12/2026 |
| A05 | Gateway mockado único | A04 | [x] aceita pelo responsável em 15/12/2026 |
| A06 | Registro e identificação de equipamentos | A04 | [x] aceita pelo responsável em 15/12/2026 |
| A07 | Campanha e sessões de coleta | A06 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A08 | Persistência individual e histórico | A04, A07 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A09 | Recepção e distribuição | A05, A06, A07, A08 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A10 | Consolidação e CSV geral | A08, A09 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A11 | Exportações e API | A09, A10 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A12 | Dashboard geral | A11 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A13 | Dashboard individual | A11 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A14 | Integração, robustez e testes offline | A12, A13 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| A15 | Documentação, reprodução e entrega MVP | A14 | [x] concluída com evidência em 15/12/2026; aprovação por etapa dispensada pelo responsável |
| F01 | Integração física ESP32 | A15, aprovação e contrato hardware | [ ] fora do MVP |

A12 e A13 podem avançar em paralelo após API estável; A05 e A06 também. Se uma função existente já satisfaz critérios, comprová-la e reaproveitá-la em vez de reescrever. Documentação acompanha todas as etapas; A15 é revisão final, não início da documentação.

## 4. Execução detalhada e critérios de aceite

### A01 — Auditoria e baseline
- [x] Inspecionar branch, commit, `git status`, README, dependências, scripts, API, armazenamento, frontend e testes; mapear acoplamento e duplicação. (Evidência: `docs/validation/plano-a/A01_RELATORIO_AUDITORIA.md` §3, §5.)
- [x] Executar suíte existente em Linux/venv, simular 2+ instrumentos e testar downloads/histórico. Registrar comandos, resultados e lacunas; não assumir que testes passam. (Evidência: 55/55 aprovados; sondagens P01–P17 em `docs/validation/plano-a/evidencias_A01/`.)
- [x] Inventariar rotas, campos, arquivos, formatos legados, comportamento geral/individual e política de reenvio. Identificar itens a manter, mover, dividir ou descontinuar. (Evidência: relatório §3, §4, §10.)
- **Aceite:** diagnóstico em `docs/validation/baseline.md` e mapa de regressão com referência ao commit; alterações do usuário preservadas. Por decisão do responsável (15/12/2026), o entregável é `docs/validation/plano-a/A01_RELATORIO_AUDITORIA.md`, que cumpre os dois papéis.
- **Skills:** writing-plans, systematic-debugging se houver falha, proj_infiltro-docs.

### A02 — Arquitetura, UML e decisões
- [x] Definir fronteiras gateway, devices, experiment, distribution, storage, export, dashboard; composition root e dependências. Evidência: `docs/architecture.md` §3–§5 e ADR-0001 (proposta, aguardando aprovação).
- [x] Escrever UML de casos de uso (Operador, gateway; iniciar/encerrar, receber/identificar, listar, visualizar geral/individual e baixar CSV geral/individual) e sequência (início, ingestão em loop, validação, registro, gravação, consultas, encerramento/download, falhas). Manter fontes editáveis em `docs/uml/`. Evidência: fontes `.puml` e imagens SVG/PNG renderizadas localmente em 15/12/2026 (A02_RELATORIO_ARQUITETURA.md §5).
- [x] Definir ADRs sobre compatibilidade, fonte única CSV, campanha/sessão, registro automático vs seleção, controle geral/individual. Marcar decisões de hardware ainda abertas e hipóteses do mock. Evidência: `docs/adr/0001`–`0012`, todos com status Proposta.
- [x] Criar as fontes PlantUML `docs/uml/use_case.puml` e `docs/uml/sequence.puml` correspondentes aos diagramas existentes. Preservar os `.svg` e `.png` atuais até a substituição e mantê-los sincronizados com as respectivas fontes (determinação do responsável em 15/12/2026, registrada em `docs/agente/RELATORIO_IMPLANTACAO_AGENTE.md`). Evidência: fontes criadas e SVG/PNG regenerados a partir delas com `plantuml-1.2026.10.jar` (download autorizado pelo responsável em 15/12/2026); hashes no relatório A02 §5.
- **Aceite:** arquitetura e dois UML consistentes com requisitos, com fontes `.puml` versionadas e SVG/PNG sincronizados; decisões não confirmadas explicitadas; sem bloquear mocks desnecessariamente.
- **Skills:** writing-plans, requesting-code-review, proj_infiltro-docs.

### A03 — Estrutura modular, ambiente e ferramentas
- [x] Criar pacote app e composition root/factory, mover responsabilidades progressivamente, manter entrypoints e scripts compatíveis ou migrá-los com documentação/testes. Evidência: pacote `infiltro/` (ADR-0012), `create_app`, fachada `app.py`; `docs/validation/plano-a/A03_RELATORIO_ESTRUTURA.md`.
- [x] Centralizar configuração e logging; organizar testes por funcionalidade; configurar Ruff, `.gitignore` e `.editorconfig` conforme necessidade. Manter uma fonte coerente de dependências. Evidência: `infiltro/config.py`, `pyproject.toml` (só ferramentas), `requirements-dev.txt`, `.editorconfig`; testes novos em `tests/infiltro/`, antigos sem mudança (ADR-0012).
- **Aceite:** execução Linux reproduzível; testes de caracterização ainda passam (ou falhas de baseline estão rastreadas); sem dependências circulares, sem arquivos vazios artificiais.
- **Skills:** TDD, code review, verification-before-completion, proj_infiltro-docs.

### A04 — Contrato de dados e compatibilidade
- [x] Modelar medição imutável, três grandezas e metadados, validar tipos e campos sem tratamento científico. Preservar `tempo_ms`, pressões e IDs do contrato existente como ponto de partida, com unidades/referências provisórias. Evidência: `infiltro/core/measurement.py`, `GatewayReceiver`, `docs/data_contract.md`.
- [x] Retirar `nivel_mm` das novas coletas, não apagar dados legados; documentar migração/API versionada ou compatibilidade. Testar NaN/inf, campo ausente, ID malformado, tempo inválido, sequência e casos válidos. Evidência: testes feitos (`tests/core`, `tests/distribution`); compatibilidade v0 documentada; desde a A05 o `MockGateway` não envia `nivel_mm`; a simulação do painel ainda o gera até a A12/A13 (ADR-0009).
- **Aceite:** dicionário de dados e contrato versionado com exemplos, testes de entrada e compatibilidade; os valores de pressão não sofrem transformação.
- **Skills:** TDD, code review, verification-before-completion, proj_infiltro-docs.

### A05 — Gateway mockado único
- [x] Encapsular simulador em `MockGateway` ou equivalente e contrato de fronteira substituível. Utilizar a mesma API HTTP da futura ESP; não permitir fontes independentes direto na dashboard. Evidência: `infiltro/modules/gateway/` (`MockGateway`, `GatewayTransport`, `HttpTransport`, `InProcessTransport`); painel e linha de comando passam pelas rotas `/api`; `--sem-gateway` marcado obsoleto.
- [x] Gerar N configurável, IDs distintos, relógio/intervalo configurável, dados intercalados e cenários determinísticos; manter simulação em lote e em tempo real se já existentes. Simular reenvio, desconexão e atraso para testes. Evidência: `SyntheticSeries` com semente, `--total N`, relógio e pausa injetáveis, `FaultScenario`, `SimulationRunner`; `tests/gateway/` (41 testes).
- **Aceite:** 1, 2, 4 e 5+ instrumentos sem modificar código para cada um; payload conforme contrato; mock claramente identificado; nenhuma dependência de ESP real.
- **Skills:** TDD, verification-before-completion, proj_infiltro-docs.

### A06 — Registro e identificação de equipamentos
- [x] Implementar/refatorar `Device` e `DeviceManager`, gerenciar IDs, vínculo com gateway único e estado de conexão. Separar ID do gateway do ID do infiltrômetro; tratar desconhecidos segundo política A02 (registro automático ou seleção validada). Evidência: `infiltro/modules/devices/` (`Device`, `DeviceManager`, `connection_status`); registro automático ao abrir ensaio; IDs explícitos no painel; `tests/devices/`.
- [x] Isolar estado e diagnóstico por dispositivo; garantir que um equipamento ausente não afete os outros. Evidência: falha de leitura de um ensaio deixa só aquele infiltrômetro offline, com `diagnostico` e log (`test_falha_de_leitura_fica_isolada…`, `test_arquivo_ilegivel…`, `test_queda_de_um_equipamento…`).
- **Aceite:** IDs isolados, N dinâmico, sem mistura de instrumentos, logs contextualizados e testes.
- **Skills:** TDD, systematic-debugging, verification-before-completion.

### A07 — Campanha e sessões de coleta
- [x] Modelar campanha geral e sessões por instrumento com associação explícita, início/encerramento e histórico; preservar os controles existentes até decisão aprovada. Definir comportamento de nova coleta, reinício, pacote tardio e troca de campanha. Evidência: `infiltro/modules/experiment/` (`ExperimentManager`, `Campaign`, `Session`, `JsonCampaignStore`); painel, API e `MockGateway` abrem ensaios pelo gerente; `tests/experiment/`.
- [x] Não assumir tempo sincronizado entre instrumentos; rejeitar ou registrar pacotes de sessão incorreta conforme contrato. Evitar sobrescrita de ensaios. Evidência: a campanha não usa `tempo_ms`; pacote de ensaio de outro infiltrômetro, de outro gateway ou de ensaio encerrado recebe `409` (`test_pacote_tardio_ou_de_sessao_errada_e_recusado`); ensaio legado verificado por hash (`test_ensaio_legado_sem_campanha…`).
- **Aceite:** ciclo de vida testado, histórico preservado, gravações só em sessão válida; controles gerais/individuais documentados.
- **Skills:** TDD, code review, proj_infiltro-docs.

### A08 — Persistência individual e histórico
- [x] Encapsular armazenamento por equipamento/ensaio/campanha; manter legado acessível. Preservar escrita incremental e confirmação durável, tratamento de duplicata e conflito após reinício, isolamento de dados e bloqueios de escrita.
- [x] Especificar CSV de exportação individual com três grandezas; preservar metadados técnicos necessários no armazenamento/arquivo auxiliar. Proteger caminhos e testar falha de disco, reenvio concorrente e reinício.
- Evidência (15/12/2026): `infiltro/modules/storage/`, `tests/storage/` (17). Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** gravações corretas em diretório temporário de teste, sem perda silenciosa ou mistura; histórico legível; dados não dependem da página aberta.
- **Skills:** TDD, systematic-debugging, code review, verification-before-completion.

### A09 — Recepção e distribuição
- [x] Refatorar `GatewayReceiver` e `DataRouter` para validar estrutura, resolver ID/campanha, dirigir ao repositório e atualizar leitura para consumo da dashboard; manter HTTP separado da regra de negócio.
- [x] Integrar A05–A08 com testes de medições intercaladas, inválidas, equipamento desconhecido, duplicatas, conflitos, falha de I/O e encerramento concorrente. Não confirmar gravação que não aconteceu.
- Evidência (15/12/2026): `DataRouter`, `tests/distribution/test_data_router.py` (7). Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** mesma API para mock/futuro hardware; uma medição válida persistida uma única vez no instrumento correto; falhas isoladas e rastreáveis.
- **Skills:** TDD, systematic-debugging, code review, verification-before-completion.

### A10 — Consolidação e CSV geral
- [x] Consolidar todos os instrumentos da campanha, incluir `infiltrometro_id` e as três grandezas; preservar precisão e ordem documentada. Preferir gerar snapshot geral a partir dos CSVs individuais persistidos (ADR A02); materializar se necessário para download.
- [x] Se ambos forem mantidos fisicamente, implementar reconciliação e testes de falha parcial. Não duplicar linhas em reenvio, não interpolar, não misturar campanhas.
- Evidência (15/12/2026): `CsvExporter.general`, `tests/export/`. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** em snapshot comum, número de linhas geral = soma dos individuais; para cada ID, projeção geral = individual; testes de concorrência, histórico e campanha vazia.
- **Skills:** TDD, code review, verification-before-completion, proj_infiltro-docs.

### A11 — Exportações e API
- [x] Implementar/refatorar exportador geral e individual, rotas HTTP e controllers; preservar rotas antigas úteis ou documentar adaptação. Disponibilizar downloads independentes da visualização.
- [x] Definir nome de arquivo, MIME, delimitador/encoding (legado UTF-8 BOM e `;`), respostas para dados vazios/ID inválido/ausente e snapshot durante coleta; testar path traversal.
- Evidência (15/12/2026): rotas `/api/ensaios/<id>/csv` e `/api/campanhas/...`, `tests/export/`. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** downloads corretos no navegador e via API, históricos e arquivos não trocados; testes de integração e exemplos documentados.
- **Skills:** TDD, webapp-testing, verification-before-completion, proj_infiltro-docs.

### A12 — Dashboard geral
- [x] Exibir gateway, lista de N infiltrômetros, duas pressões, tempo e estados; comparação visual sem agregação científica ou transformação de valores. Disponibilizar download geral e navegação individual.
- [x] Modularizar JS (API, gráfico, lista, controles, inicialização); preservar SVG local ou equivalente leve, sem CDN.
- Evidência (15/12/2026): visão geral em `/painel`, `web/assets/js/`, `tests/dashboard/` e verificação no navegador. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** visão geral atualiza sem recarregar toda a página; instrumentos distintos e dados simulados identificados; download correto; estados vazio/erro/offline testados.
- **Skills:** frontend-design se necessário, webapp-testing, verification-before-completion, proj_infiltro-docs.

### A13 — Dashboard individual
- [x] Preservar seleção/troca de equipamento, duas pressões e tempo, histórico, tabela e gráficos; remover nível das novas visualizações; disponibilizar CSV individual.
- [x] Evitar que respostas assíncronas de um dispositivo substituam a visualização de outro; navegação não interrompe coleta.
- Evidência (15/12/2026): `/painel/infiltrometros/<id>` sem nível nas visões novas; verificação no navegador. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** alternar entre 2+ instrumentos sem mistura; CSV selecionado corresponde ao ID e sessão; nenhum efeito sobre outros instrumentos; teste de navegador.
- **Skills:** webapp-testing, frontend-design se necessário, verification-before-completion, proj_infiltro-docs.

### A14 — Integração, robustez e testes offline
- [x] Executar suíte unitária, integração Flask, Ruff e testes reais de navegador. Simular N=1, 2, 4 e 5+, envio intercalado, perda/reenvio, pacote inválido, reinício, falha de disco, dispositivo offline, downloads durante/ao fim, histórico e ausência de navegador.
- [x] Testar execução com internet desligada após instalação (ou ambiente de rede isolada verificável), assets locais e consistência geral × individuais. Medir desempenho apenas com procedimento documentado, sem meta arbitrária não acordada.
- [x] Revisar código, segurança local, dependências, logs e riscos; registrar falhas e corrigi-las sem regressões.
- Evidência (15/12/2026): `tests/integration/`, `security.py`, `--host`, execução com rede isolada. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** testes necessários aprovados e evidências registradas; lacunas de ambiente claramente bloqueadas; nenhuma alegação de teste físico.
- **Skills:** systematic-debugging, webapp-testing, requesting-code-review, verification-before-completion, proj_infiltro-docs.

### A15 — Documentação, reprodução e entrega MVP
- [x] Revisar README como documento central; atualizar arquitetura, contrato, fontes UML, ADRs, histórico de alterações, instruções Linux, limitações e referência BEST. Conferir exemplos e links.
- [x] Registrar procedimento de reprodução, versões, commit, testes e artefatos simulados em `docs/validation/`; confirmar autores, licença e metadados antes de `CITATION.cff` e eventual release/DOI. Não publicar automaticamente.
- [x] Reproduzir instalação e uso desde clone limpo quando viável; relatar o que foi/ não foi testado; preparar evidências para artigo (sem redigir resultados fictícios).
- Evidência (15/12/2026): README, contrato, arquitetura, ADRs, UML, CHANGELOG, reprodução em clone limpo. Detalhes em `docs/validation/plano-a/A08_A15_RELATORIO.md`.
- **Aceite:** documentação coerente com versão entregue, ambos os CSVs reproduzíveis, requisitos MVP verificados e pendências de hardware listadas; revisão do responsável.
- **Skills:** proj_infiltro-docs, requesting-code-review, verification-before-completion.

### F01 — Integração física (futura, não executar agora)
- Alinhar transporte e protocolo, modelo dos sensores, unidade e referência de pressão, frequência, sincronização, identificadores e controle de coleta com hardware. Criar adaptador da ESP principal na fronteira existente. Testar em campo com plano separado e aprovação. A análise científica dos dados continua externa. Não declarar validado até evidência física.

## 5. Matriz mínima de testes de aceite

| ID | Cenário | Resultado esperado |
|---|---|---|
| T01 | N=1,2,4,5+ | Todos reconhecidos e separados, sem limite fixo |
| T02 | Medições intercaladas | CSV geral contém todas; individual somente seu ID |
| T03 | Reenvio idêntico e conflito | Sem duplicação; conflito explicitado |
| T04 | Pacote estruturalmente inválido | Erro claro, sem gravação indevida |
| T05 | Queda de um instrumento | Outros continuam; estado/log coerente |
| T06 | Falha de I/O | Sem confirmação falsa; recuperação documentada |
| T07 | Coleta sem navegador e reinício | Dados persistidos preservados; reenvio seguro |
| T08 | Troca de instrumento e download | Visualização e arquivo correspondem ao ID |
| T09 | Download durante coleta | Snapshot consistente, CSV válido |
| T10 | Nova campanha / histórico | Sem sobrescrita e sem mistura |
| T11 | Offline após instalação | Dashboard, assets, mock e CSV funcionam localmente |
| T12 | Precisão e lacunas | Pressões/tempo preservados; nenhuma linha inventada |
| T13 | ID malicioso / sessão errada | Caminhos protegidos e associação validada |
| T14 | Campo nível legado | Novo fluxo sem nível; histórico anterior preservado |

## 6. Registro de execução (preencher ao final de cada atividade)

```text
Atividade: Axx
Data / branch / commit (ou working tree):
Status anterior → novo:
Skills usadas (e indisponíveis):
Arquivos alterados:
Decisões / ADRs:
Comandos executados e resultados reais:
Evidências (caminhos):
Regressões / riscos / bloqueios:
README e documentação atualizados:
Próxima atividade desbloqueada:
```

### Registro A01 (15/12/2026)

```text
Atividade: A01 — Auditoria e baseline
Data / branch / commit: 15/12/2026 / refactor/modular-architecture / 5171652 (código idêntico ao commit; .gitignore alterado na implantação do agente; docs/, .claude/ e CLAUDE.md não versionados)
Status anterior → novo: [ ] → [~] → [x] (relatório aprovado pelo responsável em 15/12/2026; adotado como baseline inicial do projeto)
Skills usadas (e indisponíveis): proj_infiltro-docs (invocada); writing-plans, systematic-debugging e verification-before-completion aplicadas como procedimento; brainstorming e requesting-code-review não necessárias (sem design nem código); webapp-testing não usada (Playwright adiado)
Arquivos alterados: docs/validation/plano-a/A01_RELATORIO_AUDITORIA.md (novo), docs/validation/plano-a/evidencias_A01/ (novo), docs/PLANO_ATIVIDADES.md (status A01). Nenhum código, teste, dependência ou UML alterado
Decisões / ADRs: nenhuma decisão tomada; 10 decisões recomendadas para a A02 (relatório §14)
Comandos executados e resultados reais: .venv/bin/python -m pytest -v → 55 passed em 7,63 s; .venv/bin/pytest --collect-only → 6 erros de importação (causa em §6.1); sondagem funcional P01–P17 com dados temporários
Evidências (caminhos): docs/validation/plano-a/evidencias_A01/
Regressões / riscos / bloqueios: nenhum bloqueio. Riscos principais: linha parcial bloqueia ensaio (P-04), CSV geral e campanha ausentes (P-01, P-03), segundo ensaio ativo via API (P-05)
README e documentação atualizados: README não alterado (determinação do responsável); lacunas listadas no relatório §11
Próxima atividade desbloqueada: A02 — Arquitetura, UML e decisões, após aprovação do relatório. Não iniciada
```

### Registro A02 (15/12/2026)

```text
Atividade: A02 — Arquitetura, UML e decisões técnicas
Data / branch / commit: 15/12/2026 / refactor/modular-architecture / 5171652 (sem commits; árvore suja apenas com documentação, README e .gitignore)
Status anterior → novo: [ ] → [~] (entregue para avaliação; aguarda aprovação do responsável)
Skills usadas (e indisponíveis): brainstorming, writing-plans, requesting-code-review, verification-before-completion e proj_infiltro-docs; caveman não usada em documentos
Arquivos alterados: docs/architecture.md, docs/adr/ (README + 0001–0012), docs/uml/use_case.puml, docs/uml/sequence.puml, docs/uml/README.md, docs/validation/plano-a/A02_RELATORIO_ARQUITETURA.md (novos ou atualizados); README.md (seção aditiva "Arquitetura Proposta"); docs/PLANO_ATIVIDADES.md. Nenhum código, teste ou dependência alterado
Decisões / ADRs: 12 ADRs em estado Proposta; nenhuma decisão aprovada ainda
Comandos executados e resultados reais: .venv/bin/python -m pytest -q → 55 passed em 10,59 s; suíte instrumentada (plugin temporário fora do repo) → nenhuma abertura de segundo ensaio ativo; verificação de links relativos → 56 verificados, 0 quebrados; git diff --name-only de código/testes/dependências → 0 arquivos
Evidências (caminhos): docs/validation/plano-a/A02_RELATORIO_ARQUITETURA.md
Regressões / riscos / bloqueios: nenhum bloqueio. UML renderizada localmente com plantuml-1.2026.10.jar (fora do repo); -checkonly sem erros
README e documentação atualizados: README com seção marcada como proposta; docs/uml/README.md com situação da renderização
Próxima atividade desbloqueada: A03, somente após aprovação expressa do responsável. Não iniciada
```

### Registro A03 (15/12/2026)

```text
Atividade: A03 — Estrutura modular, ambiente e ferramentas
Data / branch / commit: 15/12/2026 / refactor/modular-architecture / 5171652 (sem commits; árvore suja)
Status anterior → novo: [ ] → [~] (critérios atendidos; aguardando revisão do responsável)
Skills usadas: test-driven-development (testes novos antes do código), requesting-code-review (revisão própria do diff), verification-before-completion, proj_infiltro-docs
Arquivos alterados: infiltro/ (novo), app.py (fachada), iniciar_painel.py, web/templates/*.jinja (nomes de endpoint), pyproject.toml, requirements-dev.txt, .editorconfig, .gitignore, tests/infiltro/test_app_factory.py, README.md, docs/
Decisões / ADRs: aplicação de ADR-0001/0012 (pacote infiltro/ + fachadas) e passo inicial de ADR-0010 (500 JSON em /api)
Comandos executados e resultados reais: pytest puro, python -m pytest, de dentro de tests/ e ./testar.sh → 62 passed; ruff check . → 2 ocorrências anteriores à A03; servidor real e navegador com dados temporários → OK
Evidências (caminhos): docs/validation/plano-a/A03_RELATORIO_ESTRUTURA.md
Regressões / riscos / bloqueios: nenhuma regressão; 55 testes originais inalterados e aprovados
README e documentação atualizados: estrutura, tabela de código, comandos de teste e Ruff
Próxima atividade desbloqueada: A04, somente após autorização expressa. Não iniciada
```

### Registro A04 (15/12/2026)

```text
Atividade: A04 — Contrato de dados e compatibilidade
Data / branch / commit: 15/12/2026 / refactor/modular-architecture / 5171652 (sem commits; árvore suja)
Status anterior → novo: [ ] → [~] (critérios atendidos; aguardando revisão do responsável). A02 e A03 aprovadas pelo responsável em 15/12/2026
Skills usadas: test-driven-development, requesting-code-review (revisão própria do diff), verification-before-completion, proj_infiltro-docs
Arquivos alterados: infiltro/core/, infiltro/modules/distribution/, infiltro/modules/dashboard/{api,errors}.py, armazenamento.py (import dos IDs), tests/test_gateway.py (B007 autorizado), tests/core/, tests/distribution/, tests/infiltro/test_api_contract_v0.py, docs/data_contract.md, docs/adr/, README.md
Decisões / ADRs: ADRs 0001–0012 aprovados; ordem do CSV geral ajustada no ADR-0005
Comandos executados e resultados reais: .venv/bin/pytest -q → 136 passed; ruff check . → 1 ocorrência (B905, mantida para A08)
Evidências (caminhos): docs/validation/plano-a/A04_RELATORIO_CONTRATO.md
Regressões / riscos / bloqueios: nenhuma regressão; lacunas de caracterização da A03 registradas no relatório
README e documentação atualizados: contrato, estrutura, testes e status
Próxima atividade desbloqueada: A05, somente após autorização expressa. Não iniciada
```

### Registro A05 (15/12/2026)

```text
Atividade: A05 — Gateway mockado único
Data / branch / commit: 15/12/2026 / main / 831e215 (sem commits; árvore suja)
Status anterior → novo: [ ] → [~] (critérios atendidos; aguardando revisão do responsável). A04 aceita pelo responsável ao pedir a continuidade das atividades
Skills usadas: test-driven-development (testes escritos antes do código), verification-before-completion, proj_infiltro-docs
Arquivos alterados: infiltro/modules/gateway/ (novo), infiltro/config.py, infiltro/modules/dashboard/{pages,runtime,simulation}.py, simulador.py, iniciar_painel.py, tests/gateway/ (novo), README.md, docs/data_contract.md, docs/adr/0002, Plano_Infiltrometros.xlsx
Decisões / ADRs: ADR-0002 implementada com ressalvas (InProcessTransport via cliente WSGI até a A09; painel com séries legadas até a A12/A13)
Comandos executados e resultados reais: .venv/bin/pytest -q → 177 passed; ruff check . → 1 ocorrência (B905, mantida para A08); CLI --total 6 contra servidor real; limite e cancelamento do painel; página INF-06 no navegador sem erros
Evidências (caminhos): docs/validation/plano-a/A05_RELATORIO_GATEWAY.md
Regressões / riscos / bloqueios: nenhuma regressão; ponta a ponta com DataRouter pendente da A09
README e documentação atualizados: simulador, estrutura, testes, contrato, ADR-0002 e status
Próxima atividade desbloqueada: A06, somente após autorização expressa. Não iniciada
```

### Registro A06 (15/12/2026)

```text
Atividade: A06 — Registro e identificação de equipamentos
Data / branch / commit: 15/12/2026 / main / 831e215 (sem commits; árvore suja, inclui a A05)
Status anterior → novo: [ ] → [~] (critérios atendidos; aguardando revisão do responsável). A05 aceita pelo responsável em 15/12/2026
Skills usadas: test-driven-development (testes antes do código), verification-before-completion, proj_infiltro-docs; webapp-testing aplicado manualmente pelo navegador do app
Arquivos alterados: infiltro/modules/devices/ (novo), armazenamento.py (resumos delegados, método cauda), infiltro/modules/dashboard/{api,pages,runtime,simulation}.py, web/templates/_selecao.jinja, tests/devices/ (novo), README.md, docs/adr/0006, Plano_Infiltrometros.xlsx
Decisões / ADRs: ADR-0006 implementada com ressalvas (registro ao abrir ensaio até existir campanha na A07)
Comandos executados e resultados reais: .venv/bin/pytest -q → 217 passed; ruff check . → All checks passed (B905 saiu com o código movido); navegador: simulação com IDs INF-10, INF-2 e SOLO_A listados em ordem natural, sem erros no console
Evidências (caminhos): docs/validation/plano-a/A06_RELATORIO_DISPOSITIVOS.md
Regressões / riscos / bloqueios: nenhuma regressão; ordenação das listas passou de lexicográfica para natural (igual para INF-01..INF-99)
README e documentação atualizados: IDs, estrutura, online/offline, testes, Ruff, ADR-0006 e status
Próxima atividade desbloqueada: A07, somente após autorização expressa. Não iniciada
```

### Registro A07 (15/12/2026)

```text
Atividade: A07 — Campanha e sessões de coleta
Data / branch / commit: 15/12/2026 / main / 831e215 (sem commits; árvore suja, inclui A05 e A06)
Status anterior → novo: [ ] → [~] (critérios atendidos; aguardando revisão do responsável). A06 aceita pelo responsável em 15/12/2026
Skills usadas: test-driven-development (testes escritos antes do código), verification-before-completion, requesting-code-review (autorrevisão do diff), proj_infiltro-docs; webapp-testing aplicado manualmente pelo navegador do app
Arquivos alterados: infiltro/modules/experiment/ (novo), infiltro/core/exceptions.py (ConflictError), armazenamento.py (campanha_id nos ensaios novos, historico ignora pastas _), infiltro/modules/dashboard/{api,pages,runtime,errors}.py, infiltro/modules/gateway/mock_gateway.py (desfaz aberturas se uma for recusada), tests/experiment/ (novo; 31 testes), tests/devices/test_device_routes.py (ajuste: ignora arquivos de campanha ao contar pastas), README.md, docs/data_contract.md, docs/adr/0003, 0006 e 0007, Plano_Infiltrometros.xlsx
Decisões / ADRs: ADR-0003 e ADR-0007 implementadas com ressalvas (arquivo _campanha-<id>.json na raiz de dados; campanha encerra com o último ensaio; sem mistura de origem)
Comandos executados e resultados reais: .venv/bin/pytest -q → 248 passed; ruff check . → All checks passed; servidor real: 2 execuções do simulador → 2 campanhas distintas, painel abriu campanha, 2º ensaio e simulação sobre ocupado → 409, botão Encerrar no navegador encerrou ensaios e campanha, sem erros no console
Evidências (caminhos): docs/validation/plano-a/A07_RELATORIO_CAMPANHAS.md
Regressões / riscos / bloqueios: primeira versão (subpasta dados/_campanhas/) quebrou 2 testes originais (dados/ só com pastas de equipamento; ordem dos IDs na mensagem 409); resolvido no código, sem alterar os testes originais; um teste da A06 foi ajustado para ignorar arquivos; riscos no relatório
README e documentação atualizados: campanha, 409, estrutura, testes, contrato, ADR-0003, 0006 e 0007, status
Próxima atividade desbloqueada: A08, somente após autorização expressa. Não iniciada
```

### Registro A07 a A15 — conclusão (15/12/2026)

```text
Atividade: A08–A15 (e encerramento da A07)
Data / branch: 15/12/2026 / main
Status anterior → novo: A07 [~] → [x]; A08–A15 [ ] → [x]. O responsável dispensou a aprovação por etapa em 15/12/2026
Skills usadas: test-driven-development, verification-before-completion, proj_infiltro-docs, xlsx; revisão do diff feita pelo próprio agente (sem subagente revisor); webapp-testing aplicado pelo navegador embutido (Playwright não instalado)
Arquivos / decisões / comandos / resultados: docs/validation/plano-a/A08_A15_RELATORIO.md
Falhas e correções: docs/validation/plano-a/REGISTRO_FALHAS_A08_A15.md
Regressões / riscos / bloqueios: mudanças visíveis no CHANGELOG; nada validado em hardware
Pendências do responsável: licença, autores, CITATION.cff, decisões de hardware (seção 7)
Próxima atividade: F01, somente com aprovação expressa. Não iniciada
```

### Registro — planilha de acompanhamento (15/12/2026)

```text
Pedido do responsável: adequar Plano_Infiltrometros.xlsx aos padrões da refatoração.
Mudança: abas Resumo (etapas A01–A15/F01, dependências, status, progresso por fórmula), Tarefas (36 itens deste plano), Testes de aceite (T01–T14), Decisões (ADRs 0001–0012). O plano diário de 7 dias foi mantido como aba "Plano diário (legado)", sem apagar conteúdo.
Fonte de verdade: este arquivo (PLANO_ATIVIDADES.md); a planilha o espelha e deve ser atualizada junto.
Verificação: LibreOffice recalculou 146 fórmulas sem erros; progresso geral 29% (10,5 de 36 tarefas).
Original recuperável pelo Git (commit dfe4dec).
```

## 7. Pendências de decisão

Protocolo físico/HTTP final, unidade e referência de cada pressão, frequência de envio, sincronização de relógios, início/fim geral ou individual, política de registro de instrumentos, formato final dos exports e manutenção física simultânea ou geração do geral sob demanda. Usar propostas reversíveis no MVP e registrar aprovação antes de decisões incompatíveis. Não inventar resultados nem alterar dados reais.
