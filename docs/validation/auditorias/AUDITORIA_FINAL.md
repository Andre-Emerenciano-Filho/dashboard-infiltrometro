# Auditoria final antes do envio ao GitHub (16/12/2026)

Base `fb88f60`, branch `main`. Somente dados simulados. Linux 7.0, Python 3.12.3.

## O que este envio reúne

| Rodada | Relatório |
|---|---|
| Auditoria pós-Plano C (13 correções) e manutenção corretiva (9 pendências) | [AUDITORIA_POS_PLANO_C.md](AUDITORIA_POS_PLANO_C.md) |
| Plano D, D01–D10 (JSON → CSV, emulador da ESP, guia) | [RELATORIO_PLANO_D.md](../plano-d/RELATORIO_PLANO_D.md) |
| Esta auditoria geral e a organização dos arquivos | este documento |

## Verificações

| Item | Resultado |
|---|---|
| Suíte completa sem rede, com navegador | **468 passed**, nenhum pulado |
| `ruff check .` | sem apontamentos |
| Links relativos dos documentos | conferidos, nenhum quebrado |
| Segredos, credenciais, e-mail pessoal | nenhum encontrado nos arquivos versionados |
| `dados/`, `.venv/`, caches, configurações pessoais | ignorados pelo Git |
| XSS, injeção de fórmula em CSV, caminhos, limites de entrada, escrita e concorrência (um processo) | revisão independente sem defeito encontrado |
| Dependências fixadas × ambiente | conferem |

## Organização

- README: trechos desatualizados corrigidos (seleção por cartões, contagem de testes, modo ESP, documentos, limitações); parágrafo fora do lugar movido para **Uso do painel**.
- O histórico metodológico saiu do README para [REGISTRO_METODOLOGICO.md](../plano-a/REGISTRO_METODOLOGICO.md).
- Novo índice [docs/README.md](../../README.md); `Plano_Infiltrometros.xlsx` movida para `docs/`.
- Código e caminhos citados pelo `CLAUDE.md` não foram movidos.

## Achados desta auditoria

| Achado | Gravidade | Situação |
|---|---|---|
| Dois servidores na mesma pasta `dados/` (por exemplo, um segundo em outra porta) não se coordenam e podem marcar um ensaio para intervenção | Média | **Aberto.** Aviso no README; uma trava de arquivo é a correção proposta |
| Iniciadores `.cmd` com fim de linha LF | Baixa | Corrigido (`.gitattributes`); não testado no Windows |
| Caminhos `/home/andre/...` em um relatório e dois registros antigos, já versionados | Baixa | Mantidos como evidência |
| Sem arquivo `LICENSE` | — | Depende da decisão dos autores; sem ele, o código não está liberado para reuso |

## Pendências e prontidão

As do [relatório do Plano D](../plano-d/RELATORIO_PLANO_D.md#pendências). **B06** não executado, **B07** parcial, **F01** não iniciado. Pronto para bancada pelo lado do servidor depois das definições de hardware; **não** pronto para campo.
