# ADR-0004 — Fonte persistente única e consolidação CSV

- **Status:** Aprovada (15/12/2026). Implementação na A08 e na A10. Implementada (15/12/2026): um lock por ensaio e CSV geral gerado sob demanda, sem cache materializado.
- **Relacionados:** ADR-0003, ADR-0005 e ADR-0008; A01 P-01, P-10, R02, R03 e R17; plano A08 e A10

## Contexto

Cada medição é gravada uma vez, no CSV do seu ensaio, com `fsync` antes da confirmação (R02). Não existe CSV geral (P-01).

O `CLAUDE.md` e o responsável pedem:

- o CSV individual como fonte persistente;
- o geral obtido por consolidação, sem dupla gravação persistente da mesma medição;
- snapshot consistente durante downloads feitos em paralelo à coleta.

A A01 mostrou ainda um lock global único, que serializa toda a I/O, e consultas que releem todos os arquivos (P-10).

## Alternativas

1. **Dupla gravação** (individual + geral a cada medição). Cria duas fontes que podem divergir após uma falha parcial e exige reconciliação. Rejeitada pelo `CLAUDE.md`, salvo necessidade comprovada.
2. **CSV geral gerado sob demanda a partir dos individuais da campanha, sob um lock global.** É simples, mas bloqueia a ingestão durante a leitura.
3. **CSV geral sob demanda, com snapshot por tamanho confirmado.** Os locks dos ensaios são adquiridos em ordem determinística, cada um registra o fim da última linha completa (`committed_size`), os locks são liberados e os arquivos são lidos até esses tamanhos.
4. **Geral materializado em cache, atualizado de forma incremental.** É uma otimização prematura (YAGNI) e reintroduz estado derivado.

## Decisão proposta

Adotar a alternativa 3, com lock **por ensaio** no lugar do lock global.

- **Gravação:** `MeasurementRepository.write` adquire só o lock do ensaio. As gravações em ensaios diferentes deixam de se bloquear. A confirmação continua só após `flush` + `fsync`.
- **Snapshot individual:** sob o lock do ensaio, como hoje (P10 da A01: nenhuma inconsistência em 200 downloads concorrentes).
- **Snapshot geral** (`snapshot_many`):
  1. adquire os locks dos ensaios da campanha em ordem crescente de `ensaio_id`, o que evita *deadlock*;
  2. registra `committed_size` de cada arquivo;
  3. libera os locks;
  4. lê cada arquivo até o tamanho registrado.

  Os arquivos são *append-only* e a única mutação permitida, a remoção de uma cauda incompleta (ADR-0008), acontece só **depois** do último byte íntegro. Por isso o prefixo lido é imutável e o resultado é um corte consistente.
- **Materialização:** o download do geral é gerado em memória por requisição. Um arquivo temporário só será usado se uma medição documentada (A14) mostrar necessidade. Nenhuma cópia persistente do geral fica em `dados/`.
- **Consultas da dashboard:** o resumo por ensaio (quantidade de linhas, última leitura) é mantido em cache indexado por `(caminho, tamanho, mtime)`. Isso evita reler arquivos sem mudança e não muda nenhum dado.

## Justificativa

- Uma só fonte de verdade, sem reconciliação.
- O corte consistente atende a T02 ("número de linhas do geral = soma dos individuais no mesmo snapshot") e a T09.
- O lock por ensaio reduz a contenção apontada em P-10.

## Consequências

- O CSV geral não existe em disco. Ele é sempre derivado, e o seu conteúdo depende só dos individuais.
- A integridade continua dependendo do `fsync` por linha. O custo de I/O por medição não muda.

## Riscos

- **Ordem de locks quebrada por código futuro.** Mitigação: só `snapshot_many` adquire múltiplos locks, com teste.
- **Leitura de arquivo truncado por um operador durante a leitura.** Fora do modelo: a operação manual nos dados exige o servidor parado (já documentado no README).
- **Cache de resumo desatualizado.** Mitigação: a chave inclui tamanho e `mtime`, com teste de invalidação.

## Testes necessários

- T02: para cada ID, a projeção do geral é igual ao individual no mesmo snapshot.
- Soma de linhas.
- T09: downloads gerais concorrentes com ingestão contínua em 3+ ensaios, sempre com CSV válido e sem linha parcial.
- Ausência de *deadlock* com aberturas e encerramentos concorrentes.
- Gravações em ensaios diferentes realmente paralelas, verificadas com um repositório instrumentado.
- Invalidação do cache.
- Testes atuais de concorrência (`test_envios_simultaneos…`, `test_duplicatas_concorrentes…`).
