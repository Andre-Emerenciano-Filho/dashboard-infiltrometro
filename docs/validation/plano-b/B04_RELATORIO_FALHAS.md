# B04 — Recuperação de falhas e diagnóstico

- **Data:** 15/12/2026. **Base:** `48506f2` com as mudanças da B01–B04 (sem commit). Linux, Python 3.12.3, dados simulados em pasta temporária.

## Situações verificadas (`tests/integration/test_falhas_b04.py`, 11 casos)

| Situação | Resultado |
|---|---|
| Reinício do servidor e cópia da pasta `dados/` | Ensaios seguem ativos; reenvio responde `duplicada` |
| Queda abrupta (`SIGKILL`) com cliente tentando enviar | Nada confirmado se perde; o envio falha enquanto o servidor está fora e é aceito na volta, sem duplicar |
| Linha cortada no fim do arquivo | Removida com cópia em `dados/_recuperacao`; o reenvio completa |
| Valor ilegível (`abc`, `nan`, `inf`) | Marcado como “⚠ ilegível”, fora dos gráficos; arquivo intacto |
| Metadados ilegíveis (JSON quebrado, não objeto, bytes inválidos) | Painel continua; o ensaio aparece em “requerem intervenção” e recusa leituras (`409`) |
| Falha de `fsync` (disco cheio) | `503`, nada gravado, outro instrumento segue, reenvio aceito |

Desconexão de um instrumento e interrupção do gateway: cobertas pelos testes de estado online/offline e de reenvio já existentes (`test_device_manager`, `test_fluxo_a14`).

## Falhas encontradas e corrigidas

| Falha | Correção |
|---|---|
| Um arquivo de metadados ilegível derrubava o painel inteiro e as listas da API (`500`) | `describe` tolera o defeito e o isola no ensaio |
| Um ensaio com linha defeituosa parava a visão geral de todos (`409`) | A visão geral segue, marcando o defeituoso; a exportação geral continua recusando, para não omitir dados |
| `nan`/`inf` no arquivo geravam JSON inválido | Devolvidos como o texto gravado |
| Coluna a mais numa linha gerava `500` | Fica só no arquivo |
| F6 (complemento): o valor ilegível não era identificado na tela | Marca na tabela, nos indicadores e aviso com a causa |
| Filtro de exibição quebrava ensaio antigo sem colunas de pressão (achado pela suíte completa) | Coluna ausente vira “—” |

## Operação

- **Retomar:** reenviar pelo gateway; repetidas não duplicam. **Ensaio defeituoso:** encerrar pela página dele e iniciar outro. **Backup:** com o servidor parado, copiar `dados/`.
- **Log:** `dados/_logs/painel.log`, rotativo (1 MiB + 5), com ensaio, instrumento e campanha nas falhas de integridade.

## Testes

Suíte completa: 335 passed (mudança no armazenamento). Ruff sem ocorrências.

## Limites

- Metadados ilegíveis perdem o vínculo com a campanha: o CSV geral daquela campanha não inclui o ensaio; o painel o lista como defeituoso.
- Arquivo alterado com o servidor em execução é marcado pelo valor na tela, mas o aviso por ensaio só surge após reiniciar.
- Queda de energia do notebook não foi testada.
