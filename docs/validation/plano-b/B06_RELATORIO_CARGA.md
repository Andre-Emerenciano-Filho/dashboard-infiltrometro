# B06 — Coleta prolongada e carga

> ⚠️ **NÃO EXECUTADA.** A coleta de uma hora não pode ser feita neste momento (decisão do responsável em 15/12/2026). A execução simulada iniciada com 5 e 12 instrumentos foi interrompida antes do fim e **não gerou resultado**. O critério de aceite não está comprovado.

## O que está pronto

`tools/load_test.py`: servidor real em processo próprio, 1 leitura por segundo por instrumento, atraso, transmissão e confirmação perdidas, lacunas provocadas, queda do servidor no meio, Chrome fechado e reaberto, downloads durante a gravação e comparação entre emitido, confirmado, gravado, exportado e mostrado na tela.

## Ensaio curto (verifica só a ferramenta)

12 instrumentos por **60 segundos**, dados simulados: 720 leituras emitidas e confirmadas, 13 duplicadas reconhecidas, servidor 6,2 s fora, `POST` mediano de 2,0 ms (p95 2,9), memória do servidor de 41 a 43 MiB, todas as verificações verdadeiras. [Saída](evidencias_B06/ensaio_curto_12x60s.json).

Não serve como evidência de estabilidade prolongada: não há lacunas provocadas (a primeira ocorre aos 997 s) nem crescimento de arquivo ou memória relevante.

## Para concluir

1. Acordar com a equipe duração e frequência (hoje supostas: 1 h e 1 Hz).
2. Rodar, com o notebook ligado por pouco mais de uma hora:

```bash
.venv/bin/python tools/load_test.py --instruments 5 --seconds 3600 --out docs/validation/plano-b/evidencias_B06/carga_5.json
```

```bash
.venv/bin/python tools/load_test.py --instruments 12 --seconds 3600 --out docs/validation/plano-b/evidencias_B06/carga_12.json
```
