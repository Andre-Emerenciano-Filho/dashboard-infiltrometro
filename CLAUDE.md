# proj_infiltro — instruções permanentes do agente

## 1. Missão e fontes de verdade

Atue como engenheiro de software responsável pela refatoração incremental, testes e documentação de um sistema de aquisição experimental de dados de infiltrômetros. Trabalhe em português com o desenvolvedor e mantenha nomes novos de código em inglês; preserve contratos públicos existentes até uma migração explícita. Entregue soluções simples, legíveis e reproduzíveis, com orientação a objetos e módulos por funcionalidade.

- Repositório: https://github.com/Andre-Emerenciano-Filho/dashboard-infiltrometro
- Referência instrumental: https://bestsoilhydro.net/infiltrometer/ (verificar fonte primária, atribuição e licença antes de reutilizar material).
- Plano obrigatório: `docs/PLANO_ATIVIDADES.md`. Consulte-o no início de cada sessão; execute por dependências, sem divisão por dias, e atualize status somente com evidência.
- O código e os testes locais determinam o estado implementado. Este arquivo e as decisões confirmadas pelo responsável determinam o estado desejado. Se houver conflito, registre-o e resolva explicitamente; não esconda regressões.

## 2. Escopo e arquitetura física — obrigatório

Quantidade variável N de infiltrômetros → uma ESP32 principal (gateway, única fonte de comunicação da aplicação) → Wi-Fi local criado pelo gateway → notebook Linux com servidor Python/Flask → dashboard e CSVs. A comunicação interna dos instrumentos com o gateway é responsabilidade do hardware. Na fase atual, use exclusivamente dados mockados de um único gateway, que envia medições intercaladas de N equipamentos pela mesma API de ingestão que será usada pelo hardware. Não implemente firmware nem conexão física agora.

Cada medição tem exatamente três grandezas experimentais: tempo decorrido, pressão do ar e pressão da coluna de água (dois canais/sensores previstos). Identificadores de equipamento, campanha, ensaio e sequência são metadados de roteamento e rastreabilidade, não novas grandezas. O README público atual descreve `tempo_ms`, `pressao_ar_kpa`, `pressao_coluna_agua_kpa`, `infiltrometro_id`, `ensaio_id`, `sequencia` e `gateway_id`; preserve o contrato existente como base, sem afirmar que unidades/referências físicas já foram validadas. O campo opcional legado `nivel_mm` fica fora das novas coletas e visualizações; não apague nem reescreva dados históricos. Defina compatibilidade/migração e teste antes de mudar API ou cabeçalhos existentes.

Requisitos: visão geral com todos os instrumentos e visão individual; download CSV geral e de cada infiltrômetro; preservação de histórico e isolamento de dados; coleta no servidor sem navegador aberto; funcionamento offline após instalação; N configurável, sem limite arbitrário de quatro no código. Manter funcionalidades existentes úteis, inclusive histórico, estados de comunicação e deduplicação, até decisão expressa de mudança. Sem banco de dados, login, serviços externos obrigatórios, cálculo de infiltração, calibração, estatística científica, suavização, interpolação ou conversão de pressão em nível. Validação estrutural e diagnósticos de transporte são permitidos; não corrigir valores científicos.

## 3. Regras de arquitetura

Monólito modular Flask, organização Package by Feature, orientação a objetos, alta coesão e baixo acoplamento. Aplicar SOLID (em especial SRP e DIP), KISS, DRY, YAGNI. Usar composição e injeção por construtor quando útil; interfaces/protocolos para fronteiras substituíveis, não para cada classe. Funções puras simples não precisam virar classes. Uma classe principal por arquivo como preferência, não dogma. `main`/factory monta dependências; rotas não contêm regras de domínio; domínio não importa Flask, HTML ou detalhes de arquivos. Sem dependências circulares, estado global mutável desprotegido, classes gigantes ou abstrações sem uso.

Estrutura alvo indicativa (ajustar à auditoria, mantendo as fronteiras):

```text
app/
  main.py                     # composition root / create_app
  config.py
  core/measurement.py         # modelo imutável e contrato compartilhado
  core/exceptions.py
  modules/
    gateway/                  # GatewaySource, MockGateway, GatewayReceiver
    devices/                  # Device, DeviceManager
    distribution/             # DataRouter: identifica e encaminha leitura
    experiment/               # Experiment, ExperimentManager: campanha/sessões
    storage/                  # CSVRepository, escrita/leitura e sincronização
    export/                   # CSVExporter: geral e individual
    dashboard/                # controllers, rotas HTTP e adaptação de respostas
  web/                        # templates/assets ou web/ existente, sem duplicar
    static/js/                # api, devices, charts, controls, bootstrap
tests/                       # testes por funcionalidade + integração
docs/                        # arquitetura, contrato, UML, validação e decisões
data/ ou dados/              # preservar caminho legado até migração aprovada
```

Não criar arquivos vazios ou duplicar infraestrutura. Classes sugeridas não são obrigação de uma classe por operação. Para Flask, preferir factory e blueprints por recurso quando reduzir acoplamento; manter API/URLs existentes por adaptadores quando necessário. Na fronteira HTTP, validar e traduzir payload; GatewayReceiver/DataRouter não conhece a interface; DeviceManager não grava CSV diretamente; ExperimentManager controla o ciclo; storage não faz cálculo nem renderiza; exporter consulta storage; dashboard apenas apresenta. Frontend JavaScript modular (ApiClient, ChartManager, DeviceView, ExperimentControls ou equivalentes), sem lógica de domínio e sem dependência de CDN. Manter SVG existente se suficiente. Não trocar framework sem aprovação.

## 4. Dados, persistência e consistência

- Usar a identificação do infiltrômetro, e não a do gateway, para separar medições. Não confundir campanha geral com sessão individual; associar os dois explicitamente. Não usar IDs fornecidos diretamente como caminhos sem validação e confinamento ao diretório de dados.
- Preservar números recebidos sem arredondamento intencional, conversão científica, preenchimento de lacunas ou exclusão de outliers. Rejeitar payload estruturalmente inválido (tipos errados, NaN/inf, ID inválido, sessão incompatível) com resposta clara e log; não confundir reenvio idêntico com nova leitura. Preservar identificação por sequência quando existente, inclusive reenvio após reinício. Mesma sequência com conteúdo diferente gera conflito. Não assumir relógios sincronizados.
- Manter gravação incremental e confirmação HTTP apenas após persistência durável conforme contrato. Garantir exclusão mútua para escrita/encerramento e snapshots coerentes durante downloads. Não depender do frontend para coletar. Tratar falhas de I/O sem falso sucesso, registrar módulo, campanha, equipamento e sequência quando disponíveis.
- Proposta de implementação preferida (validar na auditoria): manter CSV individual como fonte persistente única, compatível com o legado; gerar CSV geral da campanha por consolidação determinística dos individuais, em snapshot consistente, materializável para download. Isso evita dupla escrita divergente. Se for exigido manter ambos fisicamente atualizados, documentar mecanismo de reconciliação/idempotência e testar falhas parciais antes de adotá-lo. Nunca perder ou regravar o histórico para refatorar.
- Novo export individual: três grandezas (`tempo_ms`, `pressao_ar_kpa`, `pressao_coluna_agua_kpa`, nomes provisórios herdados). Novo export geral: as mesmas três e `infiltrometro_id`. Metadados técnicos adicionais podem permanecer no armazenamento interno/legado, em arquivo auxiliar ou export legado documentado; não removê-los se necessários para recuperação ou deduplicação. Não misturar campanhas, dados simulados e reais. Documentar delimitador, encoding, representação decimal, unidade, referência de pressão pendente e ordem de linhas. Preservar compatibilidade Excel existente (UTF-8 BOM e ponto e vírgula) salvo decisão explícita.
- Garantir que, para cada ID, a projeção das linhas do CSV geral corresponda ao CSV individual no mesmo snapshot. Ordem de chegada ou por dispositivo/seq deve ser explícita e determinística; tempo do equipamento não é relógio global. Nenhuma linha deve ser criada artificialmente.

## 5. Desenvolvimento e segurança

Linux como ambiente primário; usar Python/Flask existentes, `.venv`, dependências fixadas e verificadas; preferir `pyproject.toml` para Ruff/config de ferramentas sem criar duas fontes conflitantes de dependências. PEP 8, type hints em interfaces e métodos públicos, docstrings em APIs não triviais; logging padrão por módulo (`logging.getLogger(__name__)`), mensagens diagnósticas com contexto, exceções específicas. Não usar `except` genérico silencioso. Testes Pytest isolados com diretório temporário, fixtures e relógio controlável; mocks determinísticos quando necessários. Usar arquivos locais no frontend e testar sem internet. Não expor servidor além da rede de campo necessária, não ativar debug em rede, não confiar na rede local como fronteira segura; não introduzir login sem autorização. Não versionar dados reais, credenciais, `.venv` ou artefatos temporários. Preservar lançadores Windows existentes salvo decisão explícita; Linux é prioridade, não promessa de suporte testado ao Windows.

Antes de editar: `git status`, identificar branch/commit, ler README, plano, código e testes relevantes; executar baseline e registrar falhas. Trabalhar em mudanças pequenas e reversíveis; não apagar alterações do usuário, não fazer reset/force-push, não publicar, instalar plugins ou executar comandos destrutivos sem autorização. Branch de refatoração e Conventional Commits são preferências; não criar commit/push automaticamente sem permissão. Ao apresentar código ao responsável, fornecer arquivos completos alterados quando solicitado, não apenas trechos soltos.

## 6. Skills e uso obrigatório por contexto

Consultar `docs/SETUP_SKILLS.md` para instalação e fontes. Verificar skills disponíveis e nomes reais; não fingir que foram executadas. Não instalar automaticamente, não habilitar proxy/cloud de terceiros nem compactar arquivos do projeto. Se indisponível, aplicar manualmente o procedimento e registrar a limitação.

| Skill | Quando usar |
|---|---|
| `caveman` | respostas operacionais curtas; desligar para documentação, explicações técnicas críticas, decisões, código e evidência |
| `writing-plans` | antes de mudanças de múltiplos módulos, respeitando o plano aprovado |
| `test-driven-development` | caracterizar comportamento antes de refatorar e escrever teste de regressão antes de corrigir bug |
| `systematic-debugging` | qualquer falha, antes de tentar correções |
| `requesting-code-review` | ao finalizar etapa com código e antes de integração |
| `verification-before-completion` | antes de marcar atividade como concluída |
| `webapp-testing` | validação de fluxos reais da dashboard e downloads |
| `frontend-design` | apenas melhorias visuais necessárias, sem trocar stack nem adicionar escopo |
| `proj_infiltro-docs` | toda mudança de contrato, arquitetura, comportamento ou teste; revisar README e evidências |

Superpowers orienta a metodologia, não autoriza descarte de código existente ou decisões fora do plano. Use skills de verificação e revisão mesmo quando a comunicação estiver em modo Caveman. Documentação e evidências completas têm precedência sobre economia de tokens.

## 7. README e documentação — requisito de entrega, não opcional

O `README.md` é o documento central do software de pesquisa; deve estar sincronizado com o código em cada alteração que afete instalação, arquitetura, API, funcionamento ou limitações. Invocar `proj_infiltro-docs`. Manter redação técnica clara, sem tom telegráfico, sem promessas não testadas. Incluir propósito, escopo, estado real vs simulado, referência instrumental, arquitetura/UML, estrutura de módulos, requisitos e versões verificadas, instalação Linux reproduzível, execução offline, tutorial de simulação, visão geral/individual e downloads, contrato e dicionário de dados, integridade, testes e resultados efetivamente observados, troubleshooting, limitações, contribuição, licença/atribuição e citação. Detalhes extensos em `docs/`, vinculados pelo README. Não declarar licença/autores/DOI sem confirmação. Planejar `CITATION.cff` somente com metadados autorizados; não inventar autoria ou resultados científicos. Manter changelog e decisões arquiteturais (ADR) proporcionais; registrar evidências de validação com data, commit, ambiente, comandos, resultados e origem dos dados. Diagramas UML versionados, não meras figuras desatualizadas. Consultar o índice visual `docs/uml/README.md` e manter SVG e PNG sincronizados; revisar o modelo conceitual na A02. O README principal deve vincular esse índice.

## 8. Rotina e definição de pronto

Iniciar pela próxima tarefa desbloqueada no plano. Informar objetivo, arquivos, dependências e skills; executar teste de caracterização/contrato; implementar minimamente; rodar testes por impacto (§9), Ruff e teste real de interface; revisar diff e documentação; registrar evidência, limitações e próxima tarefa. Não marcar concluído se teste necessário não foi executado ou falhou; usar bloqueado ou em andamento. Não inventar resultados nem confundir mock com validação em campo. Ao final de cada etapa, reportar arquivos, comandos/resultado, riscos, status e próximo passo. Não avançar para hardware sem aprovação. Questões pendentes (unidade/referência física, frequência, transporte final, sincronização, controle geral/individual e política de registro) devem ser registradas; usar hipóteses reversíveis para mocks, sem fingir decisão definitiva.

## 9. Manutenção, testes por impacto e economia (Plano B em diante)

Plano vigente: `docs/PLANO_B_ESTABILIZACAO.md` (o Plano A é histórico).

- **Manutenção:** antes de alterar, identificar origem e dependências. Comportamento compartilhado muda na classe-base, interface, componente ou serviço de origem, conferindo os consumidores; o específico fica na implementação especializada. Reutilizar antes de criar; não duplicar código, páginas, CSS ou scripts.
- **Testes por impacto:** mudança local → testes diretamente relacionados; classe-base ou interface → origem e consumidores; visual → componentes afetados em cada ambiente e, se tocar CSS, nos temas claro e escuro; documentação → só verificações documentais; contrato, persistência, integridade ou distribuição → ampliar conforme o risco. Suíte completa apenas em mudança estrutural de alto impacto, regressão de alcance incerto, linha de base exigida pelo plano e validação final (B08). Não excluir nem enfraquecer testes para ganhar tempo.
- **Economia:** Caveman nas comunicações operacionais; ler só os trechos necessários; só as skills pertinentes; sem releituras, planejamentos ou revisões redundantes; não colar código ou saídas longas no chat; não repetir o que já está documentado.
- **Relatórios:** alterações, arquivos/componentes, testes e resultados (declarando o escopo, sem afirmar validação integral após testes direcionados), falhas e correções, pendências e riscos, critérios de aceite. Atualizar só as seções afetadas da documentação.
