# B08 — Relatório das implementações do Plano B

- **Data:** 15/12/2026. **Base:** `main`, `48506f2`, com as mudanças do Plano B **não commitadas**.
- **Ambiente:** Linux, Python 3.12.3, Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7, Playwright 1.66.0, Google Chrome 159. Todos os dados são simulados.

> ⚠️ **Ponto em destaque: a coleta prolongada (B06) não foi executada.** Não há evidência de estabilidade em coleta longa nem sob carga; só um ensaio de 60 s que verifica a ferramenta. [Detalhes](B06_RELATORIO_CARGA.md).

## Situação

| ID | Atividade | Situação | Relatório |
|---|---|---|---|
| B01 | Linha de base e origem dos dados | Concluída | [B01](B01_RELATORIO_ORIGEM.md) |
| B02 | Ambientes real (azul) e simulado (verde) | Concluída | [B02](B02_RELATORIO_AMBIENTES.md) |
| B03 | Atualização incremental | Concluída | [B03](B03_RELATORIO_INCREMENTAL.md) |
| B04 | Recuperação de falhas | Concluída | [B04](B04_RELATORIO_FALHAS.md) |
| B05 | Testes no navegador | Concluída | [B05](B05_RELATORIO_NAVEGADOR.md) |
| **B06** | **Coleta prolongada e carga** | **Não executada** | [B06](B06_RELATORIO_CARGA.md) |
| B07 | Contrato de integração | Parcial: falta acordar com a equipe de ESP/LoRa | [B07](B07_RELATORIO_CONTRATO.md) |
| B08 | Revisão e versão de referência | Parcial: sem commit de referência; depende também da B06 | este |

## O que foi implementado

- **Dois ambientes:** `/painel` (coleta real, azul) e `/painel/simulado` (verde), mesmas páginas e componentes, sem mistura de dados.
- **Atualização incremental:** a consulta sem novidades caiu de 2,4 MiB para 1 KiB (5 × 3.600 leituras).
- **Falhas:** corrigidos a queda do painel inteiro por um metadado ilegível e a parada da visão geral por uma linha defeituosa; valores ilegíveis são marcados na tela; log rotativo.
- **Lançador:** recusa um servidor de versão anterior (causa das telas antigas observadas pelo responsável).
- **Testes e ferramentas:** testes de navegador sem acesso externo e `tools/load_test.py`.
- **Documentos:** README, contrato de dados, proposta de contrato de integração, ADRs 0013 e 0014, UML e changelog.

## Verificação final

Cópia limpa da árvore de trabalho, `./preparar.sh`, `requirements-dev.txt`, rede isolada (`unshare -rn`): **341 passed**, nenhum pulado; Ruff sem ocorrências. Não é um clone de um commit, porque ainda não há commit do Plano B.

## Pendências

| Pendência | Quem |
|---|---|
| Executar a B06 | Responsável (quando houver condição) |
| Acordar unidades, referências, relógio, frequência, IDs e sequência | Equipe de ESP/LoRa |
| Autorizar commit e push; registrar o commit de referência | Responsável |
| Licença, autoria e atribuição BEST | Autores |
| Aprovar os ADRs 0013 e 0014 | Responsável |
| Teste com o equipamento (F01) | Fora do Plano B |

**Versão proposta:** `0.2.0-rc1` após o commit, sem publicação automática; `0.2.0` só depois da B06.

**Riscos:** comportamento em coleta longa desconhecido; nada validado com hardware; a página de um ensaio ainda carrega a tabela inteira na abertura; origem omitida na API conta como equipamento.
