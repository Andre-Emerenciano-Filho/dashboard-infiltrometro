# ADR-0008 — Recuperação de arquivos CSV incompletos

- **Status:** Aprovada (15/12/2026): recuperação com backup, logging e preservação dos registros íntegros. Implementação na A08, com testes de robustez na A14. Implementada (15/12/2026): linha confirmada é a que termina em quebra de linha; só uma cauda de até 4 KiB é removida, após backup.
- **Relacionados:** ADR-0004 e ADR-0010; A01 P-04 (sondagem P12), R02–R04

## Contexto

Cada medição é gravada com `write` + `flush` + `fsync` antes do 201. Uma queda de energia ou do processo **durante** o `write` pode deixar no fim do CSV uma linha incompleta, sem o terminador CRLF.

Nesse caso a A01 mostrou:

- o índice de sequências não é construído (`ValueError` ou `TypeError` em `_indice`);
- toda medição seguinte ao ensaio recebe 500, até intervenção manual;
- os outros ensaios não são afetados.

Como a confirmação só acontece depois do `fsync`, uma linha incompleta nunca foi confirmada ao gateway, que a reenviará (mesma `sequencia`).

O responsável exigiu:

- identificação segura da última linha incompleta;
- cópia do original;
- registro da ocorrência;
- preservação das medições íntegras;
- reconstrução do índice;
- tratamento de retransmissões e lacunas;
- isolamento por ensaio;
- nunca inventar medições;
- intervenção obrigatória diante de corrupção interna ou ambiguidade.

## Alternativas

1. **Bloquear sempre e exigir intervenção (comportamento atual).** Seguro, mas interrompe a coleta por uma situação esperada e inequívoca.
2. **Ignorar a linha incompleta só no índice, sem tocar no arquivo.** A próxima gravação seria concatenada à linha incompleta e corromperia a seguinte. Rejeitada.
3. **Recuperação conservadora da cauda:**
   - remove **apenas** a cauda incompleta inequívoca, depois de preservar uma cópia byte a byte do original;
   - qualquer outro defeito bloqueia o ensaio e exige intervenção.

## Decisão proposta

Adotar a alternativa 3.

### Quando roda

A primeira vez que o ensaio é acessado para escrita ou indexação depois de iniciar o processo. Roda sob o lock do ensaio, antes de qualquer gravação.

### Algoritmo

1. **Ler o arquivo em binário.** Se o tamanho for zero ou faltar o cabeçalho completo (sem CRLF após o cabeçalho), **bloquear** (caso C4).
2. **Cauda.** Se o arquivo terminar em `\r\n`, não há cauda incompleta: seguir para o passo 4. Senão, a cauda é a sequência de bytes depois do último `\r\n`.
3. **Classificar a cauda. Ela só é removível se todos os critérios abaixo valerem:**
   - **a)** está depois do último terminador e é o **único** trecho sem terminador;
   - **b)** decodifica como UTF-8 ou termina num ponto de corte compatível com escrita interrompida;
   - **c)** tem no máximo o comprimento de uma linha válida (limite configurável, por exemplo 4 KiB);
   - **d)** não contém `\r\n` interno.

   Atendidos os critérios:
   - copiar o arquivo **inteiro**, sem alteração, para `dados/_recuperacao/<ensaio_id>/<timestamp>.csv.orig`, com `fsync` do arquivo e do diretório;
   - escrever um relatório JSON ao lado, com ensaio, infiltrômetro, campanha, tamanho original, offset de corte, bytes removidos em hexadecimal, horário e versão;
   - truncar o arquivo original no offset do último `\r\n` (`os.ftruncate` + `fsync`);
   - registrar log `WARNING` com o contexto.
4. **Validar todas as linhas restantes:**
   - o número de colunas é igual ao do cabeçalho;
   - `sequencia` é inteiro ≥ 1;
   - `tempo_ms` é inteiro ≥ 0;
   - as pressões são números finitos;
   - o `infiltrometro_id` e o `ensaio_id` da linha batem com o arquivo;
   - não há sequência repetida com valores diferentes.

   Qualquer falha nessa validação é **corrupção interna**: **bloquear** (C3).
5. **Reconstruir o `SequenceIndex`** a partir das linhas íntegras. As lacunas resultantes, inclusive a da linha removida, ficam registradas e **nunca são preenchidas**.

### Retransmissão

A medição da linha removida nunca foi confirmada. Quando o gateway reenviar a mesma `sequencia`, ela é gravada normalmente (`gravada`, 201). Se uma sequência já íntegra for reenviada, a resposta é `duplicada` (R03).

### Bloqueio

- O ensaio fica marcado como "requer intervenção", apenas em memória e no log. Nenhum arquivo é alterado.
- As gravações nesse ensaio respondem **409** com o código `ensaio_requer_intervencao` (ADR-0010) e a mensagem indicando o arquivo.
- Os demais ensaios continuam normais (isolamento).
- As leituras e o download bruto do ensaio bloqueado continuam disponíveis para diagnóstico. Os exports simplificados e a inclusão no geral respondem com erro explícito, sem silenciar a exclusão.
- O operador resolve manualmente com o servidor parado, seguindo procedimento documentado (A15), e reinicia.

### Casos

| Caso | Situação | Ação |
|---|---|---|
| C1 | Arquivo termina em CRLF, linhas válidas | Nada a fazer |
| C2 | Cauda sem CRLF que atende aos critérios a–d | Copiar, relatar, truncar a cauda, reconstruir índice, registrar `WARNING` |
| C3 | Linha intermediária inválida (colunas, tipos, IDs ou conflito interno) | Bloquear e exigir intervenção |
| C4 | Cabeçalho ausente, incompleto ou diferente do formato conhecido | Bloquear |
| C5 | Cauda maior que o limite ou com bytes inválidos fora de um ponto de corte plausível | Bloquear (ambíguo) |
| C6 | Falha ao copiar ou truncar (I/O) | Não truncar; bloquear; `StorageError` registrado |

## Justificativa

- Trata automaticamente só o caso inequívoco e esperado, sem perder nenhuma medição confirmada. O original é preservado.
- Todos os outros casos exigem decisão humana, como determinado.

## Consequências

- Cria a pasta `dados/_recuperacao/`, ignorada pelo histórico.
- Um `.json` de relatório por ocorrência, para rastreabilidade científica.
- O procedimento manual de intervenção precisa ser documentado (A15).

## Riscos

- **Interpretar como incompleta uma linha completa sem CRLF**, escrita por ferramenta externa. Mitigação: os arquivos do sistema sempre terminam linhas com CRLF (`csv` padrão), e a cópia do original é preservada.
- **Truncar enquanto há snapshot em leitura.** Não ocorre: o snapshot lê só até `committed_size`, que exclui a cauda (ADR-0004).

## Testes necessários

- C1 a C6 com arquivos construídos em diretório temporário, incluindo:
  - corte no meio de um caractere UTF-8 multibyte;
  - corte logo após o separador;
  - arquivo vazio;
  - só o cabeçalho;
  - cabeçalho sem CRLF.
- Hash do `.orig` igual ao do original.
- Índice reconstruído e retransmissão da sequência removida → 201.
- Reenvio de sequência íntegra → `duplicada`.
- Outros ensaios não afetados.
- Falha de I/O na cópia (C6) não trunca.
- Linha incompleta nunca é exportada.
