# A02 — Relatório de arquitetura, UML e decisões técnicas

- **Atividade:** A02 — Arquitetura, UML e decisões técnicas (`docs/PLANO_ATIVIDADES.md`)
- **Autorização:** dada pelo responsável em 15/12/2026, exclusivamente para a A02, junto com a aprovação da A01.
- **Data de execução:** 15/12/2026
- **Status:** [~] entregue para avaliação; aguarda aprovação do responsável.
- **Natureza:** atividade exclusivamente documental. Nenhum código-fonte, teste ou dependência foi alterado.

## 1. Ambiente e estado do repositório

| Item | Valor |
|---|---|
| Branch | `refactor/modular-architecture` |
| Commit base | `517165261208aadc35213c5e5eb4a3c8c4191882` (sem commits novos) |
| Estado da árvore | Sujo: `.gitignore` e `README.md` modificados; `.claude/`, `CLAUDE.md` e `docs/` não versionados |
| Sistema | Linux 7.0.0-44-generic |
| Python | 3.12.3 (`.venv`), com as dependências de `requirements.txt` inalteradas desde a A01 |
| Dados | Nenhum dado real. Nenhum diretório `dados/` no repositório |

## 2. Skills utilizadas

| Skill | Uso nesta atividade |
|---|---|
| `brainstorming` | Levantamento e comparação de alternativas, registradas na seção "Alternativas" de cada ADR e em `architecture.md` §3.3. Sem commits automáticos, conforme a decisão do responsável |
| `writing-plans` | Plano de migração em etapas (`architecture.md` §8), alinhado às atividades A03–A15 do plano |
| `requesting-code-review` | Revisão própria do diff documental: confirmação de que só documentação mudou e de que nada não implementado é apresentado como pronto |
| `verification-before-completion` | Verificações da seção 6, executadas antes de declarar a entrega |
| `proj_infiltro-docs` | Separação entre estado implementado e proposto, ADRs, UML marcada como proposta e atualização do README sem reescrita |

A skill `caveman` não foi usada nos documentos. O `CLAUDE.md` prevaleceu sobre as skills em todos os pontos.

## 3. Entregas

| Arquivo | Tipo | Conteúdo |
|---|---|---|
| `docs/architecture.md` | Novo | Arquitetura proposta completa: premissas, estado atual, estilo, colisão `app.py` × `app/`, estrutura de diretórios, fichas dos módulos, fluxos, mapeamentos, preservação dos 55 testes, plano de migração e pendências |
| `docs/adr/README.md` | Novo | Índice dos ADRs |
| `docs/adr/0001` a `0012` | Novos | 12 ADRs, cada um com Contexto, Alternativas, Decisão proposta, Justificativa, Consequências, Riscos, Testes necessários e Status (Proposta) |
| `docs/uml/use_case.puml` | Novo | Fonte PlantUML do diagrama de casos de uso (arquitetura proposta) |
| `docs/uml/sequence.puml` | Novo | Fonte PlantUML do diagrama de sequência (arquitetura proposta) |
| `docs/uml/use_case.svg/png` e `sequence.svg/png` | Substituídos | Renderizados a partir das fontes `.puml` com o PlantUML local (seção 5) |
| `docs/uml/README.md` | Atualizado | Índice com fontes, comandos de renderização e conteúdo de cada diagrama |
| `README.md` | Atualizado (aditivo, 28 linhas) | Seção "Arquitetura Proposta (em avaliação)" com aviso explícito de proposta, links e resumo, mais a entrada no índice. Nenhuma outra seção foi alterada |
| `docs/validation/plano-a/A02_RELATORIO_ARQUITETURA.md` | Novo | Este relatório |
| `docs/PLANO_ATIVIDADES.md` | A atualizar | A01 marcada como concluída e A02 como em andamento. A edição foi submetida à confirmação de permissão do ambiente |

### ADRs

| Nº | Título |
|---|---|
| 0001 | Monólito modular organizado por funcionalidade |
| 0002 | Gateway centralizado e fonte simulada |
| 0003 | Campanhas e ensaios |
| 0004 | Fonte persistente única e consolidação CSV |
| 0005 | Formatos de armazenamento e exportação |
| 0006 | Registro dinâmico de infiltrômetros |
| 0007 | Um ensaio ativo por infiltrômetro |
| 0008 | Recuperação de arquivos CSV incompletos |
| 0009 | Compatibilidade com dados legados e retirada de `nivel_mm` |
| 0010 | Tratamento de erros e logging |
| 0011 | Fronteira de rede e funcionamento offline |
| 0012 | Estratégia de refatoração incremental |

## 4. Critérios de aceite

| Critério (determinação do responsável, item 12) | Situação | Evidência |
|---|---|---|
| Arquitetura modular documentada | Atendido | `architecture.md` §3 e §5; ADR-0001 |
| Estrutura de diretórios proposta | Atendido | `architecture.md` §4 |
| Responsabilidades e dependências | Atendido | `architecture.md` §5.1 (direção das dependências) e §5.2 (ficha por módulo: responsabilidade, classes, dependências, entradas e saídas, origem, testes e etapa) |
| Estratégia de migração | Atendido | `architecture.md` §8; ADR-0012 |
| UML com fontes PlantUML | Atendido | `use_case.puml` e `sequence.puml` |
| UML com imagens atualizadas | Atendido | SVG/PNG gerados das fontes `.puml` (seção 5) |
| ADRs | Atendido | 12 ADRs em `docs/adr/` |
| Mapeamento requisitos × problemas da A01 × módulos | Atendido | `architecture.md` §7.1 e §7.2 |
| Estratégia de preservação dos 55 testes | Atendido | `architecture.md` §7.4; ADR-0012; evidência da seção 6.3 |
| Estratégia de proteção de R01–R20 | Atendido | `architecture.md` §7.3 |
| README atualizado | Atendido | Seção nova, marcada como proposta |
| Relatório da A02 | Atendido | Este documento |
| Plano atualizado | Pendente de confirmação | Edição submetida à confirmação de permissão |

### Determinações específicas (itens 1 a 11)

1. **Estratégia incremental:** ADR-0012 e `architecture.md` §8. Sem reescrita integral. Uma única interface justificada (`GatewayTransport`).
2. **Campanha × ensaio:** ADR-0003. O ID único é o vínculo explícito entre campanha, ensaio, infiltrômetro e gateway. O histórico sem campanha é preservado sem reescrita. O ensaio ativo único vale pela API e pelo painel (ADR-0007).
3. **Fonte de dados:** ADR-0002 (ESP única, `MockGateway`, N dinâmico) e ADR-0006 (registro automático de IDs válidos vinculado à campanha). O contrato v0 é preservado.
4. **Persistência e exportação:** ADR-0004 (CSV individual como fonte única, CSV geral por consolidação, snapshot por `committed_size`) e ADR-0005 (formatos simplificados, export bruto preservado, valores copiados como texto).
5. **CSV incompleto:** ADR-0008 (política proposta; a implementação é posterior).
6. **`nivel_mm`:** ADR-0009.
7. **Organização do código:** `architecture.md` §3.3, §4 e §5; ADR-0012 (colisão `app.py` × `app/`, pacote `infiltro/` com fachadas).
8. **UML:** fontes escritas, marcadas como proposta e renderizadas localmente (seção 5).
9. **ADRs:** 12, todos com status "Proposta".
10. **Documentação:** entregue conforme a seção 3.
11. **Skills:** conforme a seção 2.

## 5. Renderização UML

**Autorização.** O ambiente não tinha renderizador PlantUML. O responsável autorizou em 15/12/2026 o download do jar oficial para uma pasta fora do repositório. O Java já estava instalado.

| Item | Valor |
|---|---|
| Ferramenta | `plantuml-1.2026.10.jar` (GitHub oficial do PlantUML, release v1.2026.10), em `~/ferramentas/plantuml/`, fora do Git |
| Tamanho e SHA-256 | 28 037 129 bytes; `e9bc9e6b2eb715e8c0c929f3dcb5fc1923be13f37599b09c293c66d354e88686` |
| Java | OpenJDK 21.0.13.1 |
| Layout | Smetana (interno) no diagrama de casos de uso, declarado na fonte; Graphviz não instalado nem usado |
| Serviço externo | Nenhum |

**Comandos executados** (todos com código de saída 0):

```bash
J=~/ferramentas/plantuml/plantuml-1.2026.10.jar
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -checkonly docs/uml/use_case.puml docs/uml/sequence.puml
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -tsvg docs/uml/use_case.puml docs/uml/sequence.puml
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -tpng -Sdpi=150 docs/uml/use_case.puml docs/uml/sequence.puml
```

**Observações:**

- A primeira renderização do PNG de sequência foi cortada em 4096 px, o limite padrão do PlantUML. A renderização final usa `PLANTUML_LIMIT_SIZE=12000`.
- Na revisão visual, o caso de uso de consolidação foi renomeado para "Obter snapshot consistente (consolidação no CSV geral)", porque o download individual usa o snapshot mas não consolida.
- As imagens anteriores à A02 foram substituídas. Uma cópia ficou apenas no diretório temporário da sessão, fora do repositório.

**Correspondência fonte–imagem** (SHA-256 ao fim da A02):

| Arquivo | Dimensões | SHA-256 |
|---|---|---|
| `use_case.puml` | — | `6058f33821f468617ec0d22f3d5508b58fde815a376ebcd04273dcaca87ea98b` |
| `use_case.svg` | — | `68394082672646f3bd9eb25c16e496364fbc061c55e76696ad3d33af69fdc334` |
| `use_case.png` | 2843 × 2121 px | `7b35f7e6a7f9934c72e29a93668f32e7af3d2541d715c53c03c74413f6c9b587` |
| `sequence.puml` | — | `7156f191848f20999e2f188a3614c350817fd5ef602d94d6a31f0e936edffb6c` |
| `sequence.svg` | — | `a88095e5030ec11584f9cdf8143456e4feab5aeaf7e80eeb8b6e910b9d221ecd` |
| `sequence.png` | 4065 × 4855 px | `cfc74c80f780dd0a9000c00d86c415509f22d555f8e2bdc8e52cf91c8f2b4e72` |

## 6. Verificações executadas (15/12/2026)

### 6.1 Código-fonte inalterado

```text
$ git diff --stat
 .gitignore |  7 +++++++
 README.md  | 28 ++++++++++++++++++++++++++++
 2 files changed, 35 insertions(+)

$ git diff --name-only -- '*.py' web tests windows '*.sh' requirements.txt | wc -l
0
```

- A alteração no `.gitignore` é de etapa anterior, autorizada, e só acrescenta entradas.
- Nenhum arquivo Python, template, asset, teste, lançador ou dependência foi alterado.

### 6.2 Suíte de testes

```text
$ .venv/bin/python -m pytest -q
55 passed in 10.59s
```

O resultado é igual à linha de base da A01 (55/55). O tempo maior que os 7,6 s da A01 é variação do ambiente e não foi investigado.

### 6.3 Impacto do ADR-0007 nos testes existentes

A suíte foi executada com um plugin pytest temporário, no diretório de rascunho e fora do repositório. O plugin registrava toda abertura de um segundo ensaio ativo para o mesmo infiltrômetro.

| Medida | Resultado |
|---|---|
| Ocorrências de segundo ensaio ativo (`SEGUNDO_ATIVO`) | `{}` (nenhuma) |
| Testes | 55 passed |

Conclusão: tornar a regra de ensaio ativo único obrigatória também na API não quebra nenhum dos testes atuais.

### 6.4 Links relativos

Foi executado um script de verificação sobre `README.md`, `docs/architecture.md`, `docs/uml/README.md`, `docs/adr/*.md` e `docs/validation/*.md`.

- Todos os links relativos resolvem para arquivos existentes, depois da criação deste relatório.
- As âncoras internas do README (fragmentos `#...`) não foram verificadas automaticamente. A âncora da seção nova segue o padrão de slug do GitHub para títulos com emoji, mas **não foi conferida no GitHub**.

## 7. Restrições respeitadas

- Arquitetura não implementada. Nenhuma refatoração.
- Nenhuma correção dos problemas da A01.
- Testes existentes e dependências inalterados.
- Node.js e Playwright não instalados.
- Nenhum hardware real utilizado. Nenhum banco de dados introduzido.
- Nenhum commit ou push.
- Não houve avanço para a A03.

## 8. Pendências para o responsável

1. **Aprovar, ajustar ou rejeitar** a arquitetura e cada ADR. Pontos que pedem decisão explícita:
   - o nome do pacote `infiltro/` × `app/` (ADR-0012);
   - a mudança do 201 para 409 na API para um segundo ensaio ativo (ADR-0007);
   - a campanha implícita para a API v0 (ADR-0003);
   - a ordem das linhas do CSV geral (ADR-0005);
   - o código 503 para falhas de I/O (ADR-0010);
   - a opção `--host` (ADR-0011);
   - a política de recuperação de CSV incompleto (ADR-0008).
2. **Questões técnicas abertas** (`architecture.md` §9), que dependem de hardware ou de decisão de domínio:
   - unidades e referência das pressões;
   - frequência de envio;
   - transporte final;
   - como a ESP obtém a campanha e os ensaios;
   - política de registro de infiltrômetros.

**Próxima atividade (A03):** só será iniciada após aprovação expressa do responsável.
