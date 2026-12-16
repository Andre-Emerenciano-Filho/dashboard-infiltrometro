# B02 — Ambientes real e simulado

- **Data:** 15/12/2026. **Base:** `main`, `48506f2`, árvore com as mudanças da B01 e B02 (sem commit).
- **Ambiente:** Linux, Python 3.12.3, Google Chrome 159 via Playwright 1.66.0, dados temporários.

## Alterações

| Componente | Mudança |
|---|---|
| `dashboard/environments.py` | Rótulos, títulos, origem de cada ambiente e estado da coleta |
| `DeviceManager` | Filtro opcional por origem, na fonte dos resumos |
| Rotas | `/painel` e `/painel/real` (real), `/painel/simulado`; `?origem=` aditivo em três rotas da API |
| Templates | `_ambiente.jinja` (cabeçalho com ícone, rótulo e troca) e `_historico.jinja` compartilhados; nenhuma página duplicada |
| `painel.css` | O ambiente só troca variáveis, em claro e escuro |
| JavaScript | Os módulos passam o filtro de origem; avisos de falha com texto e símbolo |

## Testes

- Direcionados (`tests/` sem `browser/`): 221 passed. Ruff sem ocorrências.
- `tests/browser/test_e2e.py`: 6 passed (roteiro de aceite, simulação em tempo real com a tela real aberta, formulários, troca rápida e voltar, tema × ambiente, janela estreita, foco, servidor indisponível, sem pedido externo). Passos 1 a 4 do roteiro automatizados; o passo 5 (distinguir sem as cores) é atendido pelos títulos, rótulos, ícones e controles distintos, conferidos nas capturas.
- Capturas em 1280 × 800: [real, aguardando](evidencias_B02/real_aguardando.png) · [simulado, cinco instrumentos](evidencias_B02/simulado_cinco.png). A tela azul é estado de espera, sem validação física.

## Mudanças em testes anteriores (requisito novo)

Dados simulados passaram a `/painel/simulado`: `test_gateway.py` e `test_infiltrometros.py` consultam essa rota (e conferem que o painel real não os mostra); `test_selecao_equipamentos.py` espera o redirecionamento para ela.

## Falhas e correções

| Falha | Correção |
|---|---|
| Quatro testes esperavam dados simulados em `/painel` | Atualizados, como acima |
| Teste novo achava “INF-05” no texto de exemplo do formulário | Passou a procurar o link do instrumento |
| Teste de navegador esperava a visão geral após simular um só equipamento (o formulário abre o ensaio) | Teste navega até a visão geral |

## Pendências e riscos

- A API grava `equipamento` quando `origem` é omitida e isso vale como confirmada (decisão repassada em 15/12/2026).
- Conferência “no notebook” feita em Chrome sem interface nas larguras de 1280 e 390 px; falta o olhar humano antes da apresentação.
- O navegador pede `/favicon.ico` e recebe 404 (sem efeito).

## Aceite

- [x] Roteiro passa na aplicação local.
- [x] Duas capturas, uma por ambiente, no mesmo tamanho.

## Ocorrência: mudanças não apareciam no painel (15/12/2026)

- **Cenário:** painel aberto pelo responsável em `127.0.0.1:5000`, sem as versões azul e verde.
- **Causa confirmada:** processo iniciado às 21:16, antes da B02; o Flask mantém em memória o código e os templates, e o `iniciar_painel.py` reaproveitava esse servidor. `/painel` devolvia a página antiga, sem `data-ambiente`.
- **Correção:** o servidor informa em `/` a versão do código que carregou; o lançador recusa um servidor de versão diferente e diz como encerrá-lo.
- **Reteste:** `tests/integration/test_servidor_antigo.py`; suíte sem navegador: 332 passed; Ruff sem ocorrências. **Falta** reiniciar o processo antigo na máquina do responsável.
