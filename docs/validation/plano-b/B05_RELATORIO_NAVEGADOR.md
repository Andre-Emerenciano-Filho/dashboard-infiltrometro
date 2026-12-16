# B05 — Automação no navegador

- **Data:** 15/12/2026. **Base:** `48506f2` com as mudanças da B01–B05 (sem commit).
- **Versões:** Linux, Python 3.12.3, Playwright 1.66.0 (`requirements-dev.txt`, com `greenlet` 3.5.6), Google Chrome 159 instalado no sistema (`channel="chrome"`, sem baixar navegador).
- **Como repetir:** `.venv/bin/pytest -q tests/browser`. Sem Playwright ou sem Chrome, os testes são pulados.

## Cobertura (`tests/browser/test_e2e.py`): 9 passed

Roteiro da B02; formulário que falhou na F5; downloads por clique com conferência de nome e conteúdo; campanha sem leituras; troca rápida de ambiente, voltar e recarregar; temas claro e escuro nos dois ambientes; janela de 390 px e foco por teclado; servidor indisponível; série incremental de 1.204 linhas; valor ilegível.

Todos os testes rodam com **pedidos fora do servidor local bloqueados**; qualquer tentativa externa ou erro de JavaScript falha o teste.

## Limites

Um só navegador (Chrome) e sistema (Linux); sem leitor de tela; a conferência visual é a das capturas da B02.
