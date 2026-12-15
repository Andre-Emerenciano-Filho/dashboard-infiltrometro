# ADR-0012 — Estratégia de refatoração incremental

- **Status:** Aprovada (15/12/2026): pacote `infiltro/` com a fachada `app.py`. Aplicada desde a A03.
- **Relacionados:** ADR-0001; A01 §10 (R01–R20) e §13; `docs/architecture.md` §3.3, §7.4 e §8

## Contexto

Situação atual:

- o software funciona e tem 55 testes aprovados (baseline da A01, aprovada em 15/12/2026);
- os problemas são estruturais ou de requisitos ausentes, não do núcleo de integridade;
- o `CLAUDE.md` proíbe reescrita integral e exige preservar contratos, histórico e funcionalidades úteis.

Há também uma colisão de nomes. Criar um pacote `app/` ao lado de `app.py` faz o Python importar o **pacote** em vez do módulo, sem aviso. Isso quebraria `iniciar_painel.py` (`from app import app`) e os 6 arquivos de teste.

## Alternativas

1. **Reescrita em paralelo e troca única.** Alto risco e regressões difíceis de localizar. Proibida pelo `CLAUDE.md`.
2. **Pacote `app/` e remoção de `app.py` no mesmo passo.** Aderência literal à estrutura indicativa, mas exige que o primeiro passo mova toda a superfície de `app.py` para `app/__init__.py` de uma vez. Ainda funcionaria com os testes, porque `import app` passaria a importar o pacote.
3. **Pacote `infiltro/` com fachadas na raiz** (`app.py`, `armazenamento.py`, `simulador.py`, `selecao.py`), que reexportam a superfície atual e delegam ao pacote. A migração é feita módulo a módulo.

## Decisão proposta

Adotar a alternativa 3. A alternativa 2 fica registrada como opção, se o responsável preferir o nome `app/`.

### Regras da migração

1. **Passos pequenos e reversíveis**, um por etapa do plano (`architecture.md` §8). A suíte completa roda ao fim de cada passo, e a contagem não pode cair abaixo de 55.
2. **Caracterizar antes de mover.** Cada comportamento R01–R20 sem teste ganha teste antes de ser movido. Os testes novos ficam em `tests/<modulo>/`.
3. **Testes atuais intocados de A03 a A07.** Depois disso, só migrações 1:1 aprovadas, com registro (teste antigo → novo).
4. **Fachadas preservam:**
   - `app.app`, `app.dados` (inclusive via `monkeypatch`, por meio de um *provider* que lê `sys.modules["app"].dados`), `app.simulacoes` e `app.INFILTROMETROS`;
   - `armazenamento.EnsaiosCSV`, com todos os métodos usados (`criar`, `ler`, `consultar`, `historico`, `infiltrometros`, `infiltrometro`, `gateways`, `receber`, `lacunas`, `encerrar`, `registrar`, `_cauda`, `_arquivo`), e `armazenamento.agora` como relógio substituível;
   - as constantes do contrato;
   - `simulador.*` (funções e CLI);
   - `selecao.*`.
5. **Remoção de fachadas:** só depois que nenhum teste, lançador ou documento depender delas, e com aprovação. O prazo previsto é a A15, mas pode não ocorrer no MVP.
6. **URLs e contrato v0 inalterados.** Rotas novas são aditivas.
7. **Dados:** nenhum CSV histórico é movido ou regravado. Arquivos novos (campanhas, recuperação) ficam em subpastas com prefixo `_`.
8. **Execução de testes:** `pyproject.toml` (A03) com `[tool.pytest.ini_options] pythonpath = ["."]` e `testpaths = ["tests"]`. Isso corrige a coleta pelo executável `pytest` (A01 §6.1) sem mudar os testes.
9. **Ferramentas:** Ruff configurado no `pyproject.toml`. As dependências continuam só no `requirements.txt`, e as de desenvolvimento podem ir para um `requirements-dev.txt` se o responsável aprovar.
10. **Revisão:** cada etapa termina com revisão do diff (skill `requesting-code-review`, feita na própria sessão), verificação (`verification-before-completion`) e documentação (`proj_infiltro-docs`).

## Justificativa

- Permite migrar uma funcionalidade por vez com a suíte verde.
- Preserva os lançadores Linux e Windows e os imports.
- Evita a armadilha da colisão `app.py` × `app/`.

## Consequências

- Durante a migração há duas portas de entrada (fachada e pacote). A documentação indica que o código novo deve usar `infiltro.*`.
- O nome do pacote difere do exemplo do `CLAUDE.md`. A divergência é registrada aqui; a estrutura interna segue a do `CLAUDE.md`.

## Riscos

- **Fachadas viram permanentes.** Mitigação: lista de dependentes mantida em `architecture.md` e revisada na A15.
- **O provider de `app.dados` esconder o estado.** Mitigação: só a fachada usa o provider. O código novo recebe as dependências por construtor.

## Testes necessários

- 55/55 ao fim de cada passo.
- `pytest` e `python -m pytest` coletam o mesmo número de testes, de qualquer diretório.
- Teste de fumaça dos lançadores: `iniciar_painel.py --help` e o servidor sobe em porta efêmera.
- Teste de arquitetura sem dependências circulares (ADR-0001).
- `monkeypatch` de `app.dados` e de `armazenamento.agora` continuam efetivos (já coberto pelos testes atuais).
