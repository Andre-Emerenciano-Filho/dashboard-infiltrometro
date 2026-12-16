# Skills do Claude Code — instalação e operação

Pesquisa de fontes: 15/12/2026. Instalação não executada. Revisar o código e a licença dos plugins, fixar versão/commit revisado quando possível e registrar versão efetivamente usada. Não conceder permissões amplas nem instalar proxy, roteamento cloud ou compactação automática de arquivos. O objetivo é usar skills, não mudar o transporte de dados da equipe.

## Fontes e seleção

| Fonte | Skills recomendadas | Uso |
|---|---|---|
| [Caveman](https://github.com/JuliusBrussee/caveman) | `caveman` | comunicação operacional concisa, sem alterar documentação |
| [Superpowers](https://github.com/obra/superpowers) | `brainstorming`, `writing-plans`, `test-driven-development`, `systematic-debugging`, `requesting-code-review`, `verification-before-completion` | levantamento de requisitos e alternativas, planejamento incremental, testes, depuração, revisão, evidência |
| [Anthropic Skills](https://github.com/anthropics/skills) | `webapp-testing`, `frontend-design` | testes no navegador (Playwright), qualidade visual quando necessário |
| Local `.claude/skills/proj_infiltro-docs/SKILL.md` | `proj_infiltro-docs` | README, rastreabilidade científica, documentação por etapa |

## Instalação sugerida

Dentro do Claude Code, após revisar as fontes e autorizar instalação:

```text
/plugin marketplace add JuliusBrussee/caveman
/plugin install caveman@caveman
/plugin install superpowers@claude-plugins-official
```

Superpowers também documenta a alternativa (não instalar as duas):

```text
/plugin marketplace add obra/superpowers-marketplace
/plugin install superpowers@superpowers-marketplace
```

O plugin Caveman pode ativar o modo automaticamente. Use apenas a funcionalidade de voz/estilo, se disponível; não habilite proxy, cloud, compressão de arquivos ou outras funções. Para reduzir superfície de execução, preferir copiar apenas o diretório de skill `caveman` revisado (com seus arquivos de apoio) para `.claude/skills/caveman/` a partir da fonte upstream, se a versão disponibilizar essa modalidade. Não usar instaladores remotos por pipe direto ao shell. Use `/caveman off` para documentação; confirme nomes/comandos na versão instalada (plugins podem usar namespace). O modo conciso nunca deve afetar evidência ou código.

Para as duas skills da Anthropic, a opção seletiva é clonar o repositório em uma pasta temporária, revisar `SKILL.md`, arquivos auxiliares e licenças e copiar somente `skills/webapp-testing` e `skills/frontend-design` para `.claude/skills/`. Alternativamente o repositório oficial documenta o plugin de exemplos (inclui outras skills, não é obrigatório):

```text
/plugin marketplace add anthropics/skills
/plugin install example-skills@anthropic-agent-skills
```

Confirmar a existência e localização das skills na versão escolhida; não instalar o conjunto inteiro se as duas forem suficientes. Playwright e navegador são dependências de desenvolvimento, não do software em campo. A skill local já vem no pacote; não é necessário instalar plugin para ela.

## Verificação

1. Abrir nova sessão na raiz do projeto após copiar arquivos e instalar o que foi autorizado.
2. Conferir `/help` e lista de skills/plugins (nomes podem ter prefixo); invocar a skill apropriada pelo nome ou pelo comando mostrado. Usar `/doctor` se disponível para diagnóstico.
3. Registrar origem, commit/versão, data, escopo e eventuais hooks em `docs/agente/skills-lock.md` (sem segredos). Se uma skill não carregar, registrar e seguir procedimento manual em vez de fingir uso.
4. Antes de editar documentação, desligar Caveman e invocar `proj_infiltro-docs`. Para bug: systematic-debugging → teste de regressão → correção → verification-before-completion. Para interface: webapp-testing → evidências → revisão. Para alteração complexa: writing-plans → TDD → revisão → verificação.

Referências: [Claude Code — Skills](https://code.claude.com/docs/en/skills), [Claude Code — CLAUDE.md](https://code.claude.com/docs/en/memory), [CFF](https://citation-file-format.github.io/), [GitHub — CITATION](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files), [FAIR para software de pesquisa](https://guides.library.cmu.edu/researchdatamanagement/FAIR_software).
