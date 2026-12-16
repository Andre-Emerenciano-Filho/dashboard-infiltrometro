# C10 — Relatório final do Plano C

- **Data:** 15/12/2026. **Base:** `66ec552` (Plano B), com as mudanças do Plano C **sem commit** (árvore suja: 23 arquivos alterados e os novos listados no [registro](PLANO_C_EXECUCAO.md)).
- **Ambiente:** Ubuntu Linux, Python 3.12.3 (`.venv`), Flask 3.1.3, pytest 9.2.0, Playwright 1.66.0 com Google Chrome 159.0.8154.58, Ruff 0.17.7, PlantUML 1.2026.10 (local, fora do repositório). Nenhuma dependência nova.
- **Dados:** somente simulados, gerados pelos testes em diretórios temporários. Nenhum dado real foi usado ou versionado. Nada foi validado com a ESP ou com infiltrômetros.

## 1. Suíte completa sem internet

```bash
unshare -rn sh -c 'ip link set lo up && .venv/bin/python -m pytest -q -p no:cacheprovider -rfE'
.venv/bin/ruff check .
```

`unshare -rn` cria um espaço de rede só com a interface local: qualquer acesso externo falharia. O frontend não referencia endereços externos (busca por `http(s)://` em `web/`: só o link local de `web/index.html`).

| Rodada | Resultado |
|---|---|
| 1 (antes da correção do `test_c08`) | 386 passed, 1 failed (`test_c08_abertura_limitada_com_1204_linhas`, intermitente; ver § 4) |
| 2 (com o PlantUML renderizando ao mesmo tempo) | 386 passed, 1 failed (`test_lancador_inicia_e_encerra_simulacoes_no_ctrl_c`: o lançador não saiu em 10 s após Ctrl+C) |
| 3 | 386 passed, 1 failed (nome não registrado: a saída foi filtrada sem `-rf`) |
| 4 a 7 | **387 passed** (≈ 2 min cada) |
| 8 e 9 (depois das correções da revisão, § 4.1) | **389 passed** |

Ruff: sem ocorrências. Nenhum teste foi omitido ou pulado. Os 389 incluem 26 de navegador (antes do Plano C: 341 no total).

## 2. Antes e depois (dados simulados, Chrome)

| Tarefa | Antes (C01) | Depois |
|---|---|---|
| Iniciar simulação com cinco infiltrômetros | Rolar até o formulário (1774 px em 1280 × 800) e digitar 38 caracteres | **1 toque**, 0 caracteres; botão visível sem rolar (≤ 757 px) |
| Escolher só `INF-02` e `INF-05` | Digitar os IDs | Limpar e marcar 2 cartões |
| Iniciar com mais de quatro | Só digitando | Cartões, sem limite fixo (testado com 1, 5 e 8) |
| Encerrar | 1 clique, sem confirmação, pelo gateway | 2 toques (botão e confirmação), preso à campanha |
| Bruto geral depois de encerrar | Não existia | 1 toque no topo da coleta encerrada; 3 desde a coleta ativa |
| Bruto de um infiltrômetro | 2 cliques com rolagem | 2 toques sem rolagem (cartão e botão no topo) |
| HTML inicial com 1.204 linhas | 128,1 KiB (individual), 126,5 KiB (ensaio) | 12,1 KiB e 10,5 KiB |
| Página antiga encerra a coleta seguinte | Sim (risco 1 da C01) | Não: `ja_encerrada`, a nova continua ativa |

## 3. Integridade dos downloads

Verificado por teste automatizado (`tests/export/test_general_raw.py`, `test_c06_*` no navegador):

- o bruto geral tem exatamente as linhas dos brutos individuais da campanha, uma vez cada, com o mesmo texto por coluna; chegadas intercaladas e fora de ordem, reenvio idêntico (não regravado), `nivel_mm` legado e valor vazio preservados;
- campanhas não se misturam; o mesmo infiltrômetro em dois ensaios da campanha aparece ensaio a ensaio;
- ensaio defeituoso bloqueia o consolidado (`409`) e os individuais dos demais continuam disponíveis; a tela da coleta diz qual infiltrômetro bloqueia;
- `formato` desconhecido: `400`; simplificado sem mudança de texto em relação ao Plano B;
- abertura limitada da tabela não limita o download (1.204 linhas no CSV).

## 4. Falhas, riscos e limites

- **`test_c08` intermitente (corrigido no teste):** a carga inicial vem em duas fatias e o teste começava a contar as consultas antes da segunda. O comportamento da página estava correto.
- **Ctrl+C do lançador (rodada 2):** não reproduzido em três execuções isoladas do arquivo nem nas quatro rodadas completas seguintes; o lançador e o encerramento das simulações (`cancel_all`) não mudaram no Plano C. Hipótese: atraso por CPU ocupada (renderização simultânea). Causa não confirmada; manter em observação.
- **Rodada 3:** uma falha cujo nome não foi registrado. Não se repetiu nas quatro rodadas seguintes.
- Presença dos infiltrômetros só existe na simulação; no real, o início continua pela configuração manual.
- Celular emulado no Chrome; sol forte, luvas e aparelhos físicos não foram testados.
- Os textos e o fluxo mudaram para quem já usava o painel (por exemplo, iniciar leva à tela da coleta).

### 4.1 Revisão de código

Revisão independente do diff (somente leitura). Sem problemas críticos. Corrigidos, com teste:

| Achado | Correção |
|---|---|
| Uma simulação em tempo real que falhasse no envio deixava os ensaios abertos e a ESP ocupada | O trabalho em segundo plano encerra os ensaios que abriu ao terminar, com ou sem erro (`test_falha_no_envio_da_simulacao_encerra_os_ensaios`) |
| Iniciar pelos cartões numa ESP com coleta ativa juntava os ensaios à coleta da outra aba, descartando o nome; a página da coleta não mostrava os novos | `409` “A ESP-01 já tem a coleta … em andamento”; a página da coleta recarrega se surgir participante novo pela API ou pela configuração manual (`test_novo_inicio_nao_entra_na_coleta_ativa_da_mesma_esp`) |
| No bruto geral, as linhas de cada ensaio saíam ordenadas por `tempo_ms`, e não na ordem de chegada do bruto individual | Ordem de chegada dentro do ensaio; o teste compara a projeção linha a linha, com chegadas fora de ordem |
| Colunas do bruto repetidas no exportador | Reutiliza `storage.schema.COLUMNS` |
| Se o POST iniciasse a coleta e a página seguinte falhasse, o formulário dizia “Não iniciado” | O redirecionamento conta como início |

Registrados, sem correção: o registro de uma campanha cujo início falhou fica no histórico, vazio e encerrado; um encerramento entre a abertura dos ensaios e o início do envio faz o envio terminar com `409` (sem dano aos dados); a rota antiga de simulação valida a ESP pelo inventário simulado; a mensagem “já encerrada” some porque a página navega em seguida.

## 5. Pendências fora do Plano C

| Item | Situação |
|---|---|
| **B06** — coleta prolongada e carga | Não executada (Plano B). Nada no Plano C a substitui |
| **B07** — acordo com a equipe da ESP | Pendente. Inclui agora como a ESP informará a presença dos infiltrômetros (cartões do ambiente real) |
| **F01** — integração física | Não iniciada; depende de autorização. Nenhuma prontidão física é declarada com base nos mocks |

## 6. Reprodução por outra pessoa

Instalação conforme o README; depois, `./abrir-painel.sh` (ou `.venv/bin/python iniciar_painel.py`), abrir **Simulação de ensaio** e seguir o [tutorial](../../../README.md#tutorial-uma-simulação-com-cinco-infiltrômetros). Os comandos da § 1 repetem a verificação.
