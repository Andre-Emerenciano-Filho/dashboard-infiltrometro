# ADR-0010 — Tratamento de erros e logging

- **Status:** Aprovada (15/12/2026): 503 para falha temporária de armazenamento e 500 para erros inesperados. Na A03 entrou o 500 em JSON na API; na A04, o 400 centralizado com log. Implementada (15/12/2026). Desvios: o `400` não leva `codigo`, para preservar o corpo v0; o arquivo de log rotativo opcional não foi implementado (o log vai para o terminal).
- **Relacionados:** ADR-0008; A01 P-06 (sondagens P11, P17); plano A03, A09

## Contexto

A A01 levantou quatro problemas:

- validações respondem 400 e vínculos 409 em JSON, mas nenhuma rejeição é registrada em log;
- falhas de I/O e erros inesperados respondem 500 em **HTML** (página padrão do Flask), sem o contexto da medição;
- há um único `logging.exception` no logger raiz;
- não há configuração de logging.

O `CLAUDE.md` exige:

- resposta clara e log para payload inválido;
- nenhum falso sucesso;
- log com módulo, campanha, equipamento e sequência;
- `logging.getLogger(__name__)`;
- exceções específicas;
- nenhum `except` genérico silencioso.

## Alternativas

1. **Manter como está e acrescentar logs pontuais.** Continua inconsistente entre rotas.
2. **Hierarquia de exceções no `core`, mapeada para HTTP num único lugar (`dashboard.errors`), com log estruturado por campos.**
3. **Biblioteca externa de logging estruturado.** Dependência nova sem necessidade comprovada (YAGNI).

## Decisão proposta

Adotar a alternativa 2, só com a biblioteca padrão.

### Exceções e mapeamento para HTTP

| Exceção (`infiltro.core.exceptions`) | Quando | HTTP | `codigo` | Nível de log |
|---|---|---|---|---|
| `ValidationError` | Estrutura, tipo, NaN/inf, ID ou campo inválido | 400 | `payload_invalido` | `WARNING` |
| (Content-Type) | Não é JSON | 415 | `tipo_de_conteudo` | `WARNING` |
| `NotFoundError` | Ensaio, campanha, infiltrômetro ou gateway inexistente | 404 | `inexistente` | `INFO` |
| `ConflictError` (`Conflito`) | Vínculo errado, ensaio encerrado, sequência com outros valores, ensaio ativo existente, formato legado | 409 | `conflito` (com subcódigo) | `WARNING` |
| `SessionIntegrityError` | Ensaio bloqueado pela política do ADR-0008 | 409 | `ensaio_requer_intervencao` | `ERROR` (primeira ocorrência) e `WARNING` (seguintes) |
| `StorageError` | Falha de I/O ao gravar (permissão, disco cheio, `fsync`) | 503 | `falha_de_armazenamento` | `ERROR` com traceback |
| Qualquer outra | Erro de programação | 500 | `erro_interno` | `ERROR` com traceback |

### Formato e semântica das respostas

- **Corpo de erro da API** (`/api/...`), sempre em JSON: `{"erro": "<mensagem em português>", "codigo": "<código>"}`, mais os campos de contexto já conhecidos (`ensaio_id`, `sequencia`).
- **Compatibilidade:** o campo `erro` já existe e é mantido; o campo `codigo` é aditivo.
- **Rotas de páginas (`/painel...`):** continuam em HTML, com página de erro simples e local.
- **Resposta 503 para I/O:** indica falha **transitória** e sem gravação. Como o reenvio da mesma `sequencia` é idempotente (R03), o gateway pode tentar de novo com segurança.

### Logging

- **Loggers:** cada módulo usa `logging.getLogger(__name__)`.
- **Configuração:** `create_app` configura o logging uma vez. Saída padrão no console e, opcionalmente, em arquivo rotativo `dados/_logs/servidor.log`, configurável e fora do Git.
- **Contexto:** campos passados via `extra` (`campanha_id`, `ensaio_id`, `infiltrometro_id`, `gateway_id`, `sequencia`, `resultado`), com um formato que os inclui quando presentes.
- **Rejeições:** toda rejeição (400, 409, 415, 503) gera **uma** linha de log com motivo e contexto, sem o payload inteiro. Isso evita logs enormes e não há dados confidenciais envolvidos.
- **Sucessos:** gravações bem-sucedidas são logadas em `DEBUG`. Em produção o nível padrão é `INFO`, para não gerar uma linha por medição.

### Regras de código

- Sem `except Exception` silencioso.
- A thread do `SimulationRunner` captura `Exception` só para registrar com `logging.exception` e marcar a execução como falha. Esse é o comportamento atual, agora com estado consultável.

## Justificativa

- Uma tabela única de mapeamento, sem dependências novas.
- O diagnóstico em campo passa a ter contexto.
- A semântica de reenvio fica clara para o hardware.

## Consequências

- Clientes que esperavam 500 em I/O passam a receber 503. Hoje não há cliente real; o simulador trata qualquer `4xx`/`5xx` como erro.
- O `_enviar` do mock passa a reenviar também em 503, com limite de tentativas.
- O README e o contrato documentam os códigos.

## Riscos

- **Log de rejeições em massa (payload repetido inválido) encher o disco.** Mitigação: arquivo rotativo com tamanho máximo. A agregação fica para depois, se medida como necessária.

## Testes necessários

- Cada exceção → status, `codigo` e corpo JSON.
- 503 sem linha gravada e com log `ERROR` contendo `ensaio_id` e `sequencia` (`caplog`).
- Rejeição 400 gera um `WARNING` com o motivo.
- Erro inesperado → 500 JSON em `/api` e HTML em `/painel`.
- Nenhum log contém o payload completo.
