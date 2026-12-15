# Registro de skills instaladas (skills-lock)

Registro exigido por `docs/SETUP_SKILLS.md`, seção "Verificação". Instalação autorizada pelo responsável em 15/12/2026 (oito skills; `brainstorming` autorizada em seguida, no mesmo dia).

## Método

Instalação seletiva, sem plugins, hooks, instaladores remotos, proxy, cloud ou compressão de arquivos. Cada repositório foi clonado (`git clone --depth 1`) numa pasta temporária fora do projeto; os diretórios das skills foram revisados (SKILL.md, arquivos auxiliares e scripts) e copiados sem modificação para `.claude/skills/`. O arquivo de licença do repositório de origem foi copiado junto com cada skill quando a skill não trazia o seu.

## Skills

| Skill | Origem | Commit | Data do commit | Licença | Arquivos copiados |
|---|---|---|---|---|---|
| `caveman` | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) `skills/caveman` | `c5fea1e0b4f1a619f1c92f0ca5faa78d746bff97` | 2026-12-08 | Apache-2.0 (`LICENSE`, `NOTICE` copiados) | `SKILL.md`, `README.md` |
| `brainstorming` | [obra/superpowers](https://github.com/obra/superpowers) `skills/brainstorming` | `522986dabe61efd8bee711a6ffe30df679cf6195` | 2026-12-11 | MIT (`LICENSE` copiado) | `SKILL.md`, `builder-check-prompt.md` (sem `visual-companion.md` e sem `scripts/`) |
| `writing-plans` | [obra/superpowers](https://github.com/obra/superpowers) `skills/writing-plans` | `522986dabe61efd8bee711a6ffe30df679cf6195` | 2026-12-11 | MIT (`LICENSE` copiado) | `SKILL.md` |
| `test-driven-development` | obra/superpowers `skills/test-driven-development` | idem | idem | MIT | `SKILL.md`, `writing-good-tests.md` |
| `systematic-debugging` | obra/superpowers `skills/systematic-debugging` | idem | idem | MIT | `SKILL.md`, documentos de apoio, `condition-based-waiting-example.ts`, `find-polluter.sh` |
| `requesting-code-review` | obra/superpowers `skills/requesting-code-review` | idem | idem | MIT | `SKILL.md`, `code-reviewer.md` |
| `verification-before-completion` | obra/superpowers `skills/verification-before-completion` | idem | idem | MIT | `SKILL.md` |
| `webapp-testing` | [anthropics/skills](https://github.com/anthropics/skills) `skills/webapp-testing` | `c82f95bc9d46711013adb11f692bcd915f559ce0` | 2026-12-04 | Apache-2.0 (`LICENSE.txt` da própria skill) | `SKILL.md`, `scripts/with_server.py`, `examples/*.py` |
| `frontend-design` | anthropics/skills `skills/frontend-design` | idem | idem | Apache-2.0 (`LICENSE.txt` da própria skill) | `SKILL.md` |
| `proj_infiltro-docs` | local, pacote do projeto | — | — | — | `SKILL.md` |

## Revisão de segurança

- Nenhuma skill declara hooks ou `allowed-tools` no frontmatter.
- Nenhuma referência a `curl`, `wget`, `sudo`, `pip install` ou `npx` nos arquivos copiados. As únicas URLs são `http://localhost:5173` em exemplos do `webapp-testing`.
- `find-polluter.sh` executa `npm test` por arquivo; não se aplica a este projeto Python e não deve ser usado sem adaptação.
- `with_server.py` inicia servidores com `shell=True` a partir de argumentos dados por quem o executa; usar apenas com comandos do próprio projeto.

## Limitações conhecidas

- `brainstorming`: o "visual companion" (`visual-companion.md` e `scripts/`) não foi instalado. Ele exige Node.js, que não está instalado, sobe um servidor HTTP local e carrega uma imagem de `primeradiant.com`, o que contraria o funcionamento offline. O `SKILL.md` só usa o companion se o usuário aceitar a oferta; sem ele, a skill funciona em modo texto. A "builder check" usa subagente; sem autorização para subagentes, a própria sessão faz a leitura do documento, como o `SKILL.md` prevê.
- As skills do Superpowers citam outras skills do mesmo pacote que não foram instaladas (`executing-plans`, `subagent-driven-development`, `using-git-worktrees`) e usam o prefixo `superpowers:`, que não existe numa instalação local. Nesses pontos, seguir o procedimento manualmente.
- `writing-plans` sugere salvar planos em `docs/superpowers/plans/`. O plano obrigatório do projeto continua sendo `docs/PLANO_ATIVIDADES.md`.
- `webapp-testing` depende de Playwright, que ainda não está instalado no ambiente do projeto (dependência só de desenvolvimento).
- O `caveman` original é ativado por comando ou pedido de brevidade; conforme `CLAUDE.md`, deve ficar desligado para documentação, decisões, código e evidências.
- Disponibilidade verificada em 15/12/2026: as dez skills aparecem na lista de skills da sessão do Claude Code aberta na raiz do projeto. Isso confirma que podem ser chamadas, não que cada uma já foi exercitada numa tarefa real.
- Playwright adiado por decisão do responsável até a etapa de testes da interface web.
