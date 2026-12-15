# Diagramas UML — proj_infiltro

> ⚠️ **Arquitetura proposta (A02, 15/12/2026). Não representa a implementação atual.** Os diagramas descrevem a arquitetura alvo documentada em [`../architecture.md`](../architecture.md) e nos [ADRs](../adr/README.md). Todas as decisões estão em estado de proposta até a aprovação do responsável. O comportamento implementado hoje está descrito no [README principal](../../README.md) e na [auditoria A01](../validation/A01_RELATORIO_AUDITORIA.md).

## Fontes e imagens

| Diagrama | Fonte versionada (PlantUML) | Imagens |
|---|---|---|
| Casos de uso | [`use_case.puml`](use_case.puml) | [`use_case.svg`](use_case.svg) · [`use_case.png`](use_case.png) |
| Sequência | [`sequence.puml`](sequence.puml) | [`sequence.svg`](sequence.svg) · [`sequence.png`](sequence.png) |

A fonte de verdade de cada diagrama é o arquivo `.puml`. SVG e PNG são derivados dele e devem ser regenerados sempre que a fonte mudar.

### Renderização (15/12/2026)

As imagens SVG e PNG foram geradas a partir das fontes `.puml` com o PlantUML oficial, executado localmente sem serviço externo:

- **Ferramenta:** `plantuml-1.2026.10.jar`, baixado do GitHub oficial do PlantUML para `~/ferramentas/plantuml/`, fora do repositório (SHA-256 `e9bc9e6b2eb715e8c0c929f3dcb5fc1923be13f37599b09c293c66d354e88686`).
- **Java:** OpenJDK 21.0.13.1.
- **Layout:** o diagrama de casos de uso usa o layout interno Smetana (`!pragma layout smetana` na fonte), sem Graphviz. O de sequência não depende de Graphviz.

```bash
J=~/ferramentas/plantuml/plantuml-1.2026.10.jar
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -checkonly docs/uml/use_case.puml docs/uml/sequence.puml
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -tsvg docs/uml/use_case.puml docs/uml/sequence.puml
java -DPLANTUML_LIMIT_SIZE=12000 -jar "$J" -tpng -Sdpi=150 docs/uml/use_case.puml docs/uml/sequence.puml
```

`PLANTUML_LIMIT_SIZE` é necessário porque o PNG de sequência (4065 × 4855 px) passa do limite padrão de 4096 px, que cortaria o fim do diagrama. As imagens anteriores à A02 foram substituídas; uma cópia foi mantida apenas fora do repositório, no diretório temporário da sessão.

## Casos de uso

![Diagrama de casos de uso (arquitetura proposta)](use_case.svg)

A fonte `use_case.puml` representa:

- **Atores.** O Operador e a ESP32 principal (gateway). O `MockGateway` especializa o gateway e é a única fonte de dados na fase atual. Os infiltrômetros não são atores do servidor, porque não se comunicam diretamente com ele.
- **Campanhas e ensaios.**
  - Início e encerramento de campanha. Encerrar a campanha inclui encerrar os ensaios.
  - Início e encerramento de ensaio, incluindo a verificação de ensaio ativo único e o registro automático de ID válido.
  - Simulação com N infiltrômetros.
- **Ingestão.** O envio de medição inclui identificação, validação estrutural, deduplicação por sequência e persistência no CSV individual com `fsync` antes da confirmação (ACK). Dois casos estendem esse fluxo:
  - rejeição com erro (400, 404, 409, 415 e 503);
  - recuperação de cauda incompleta ou bloqueio do ensaio.
- **Visualização e exportação.**
  - Visão geral e visão individual.
  - Histórico, inclusive de dados legados.
  - Downloads do CSV individual simplificado, do CSV geral da campanha e do CSV bruto. Os dois primeiros incluem a consolidação em snapshot consistente.

## Sequência

![Diagrama de sequência (arquitetura proposta)](sequence.svg)

A fonte `sequence.puml` cobre seis momentos:

- **Início da campanha,** com conflito quando já há ensaio ativo para o infiltrômetro.
- **Descoberta dos ensaios ativos pelo gateway.**
- **Coleta intercalada de N infiltrômetros,** com todos os ramos de resposta:
  - payload inválido → 400;
  - ensaio inexistente ou vínculo incompatível → 404 ou 409;
  - ensaio que requer intervenção → 409;
  - reenvio idêntico → 200 `duplicada`, sem nova linha;
  - mesma sequência com valores diferentes → 409;
  - falha de I/O → 503, com reenvio seguro;
  - gravação durável → 201 `gravada`.
- **Visualização geral e individual.**
- **Downloads durante a coleta,** com o snapshot consistente do ADR-0004.
- **Encerramento da campanha,** após o qual uma leitura tardia recebe 409.

A coleta não depende do navegador.

Os nomes de rotas novas, como `/painel/campanhas` e `/api/campanhas/<id>/csv`, são **propostas**. As rotas existentes não mudam.

## Notas de modelagem

- Não há processamento científico das medições: sem cálculo, conversão, arredondamento ou interpolação.
- Nomes de colunas e unidades são provisórios até a definição do hardware.
- O campo legado `nivel_mm` não aparece nas visualizações nem nas exportações simplificadas propostas (ADR-0009).
- Ao renderizar, manter SVG e PNG sincronizados com a fonte. O PNG deve ser gerado em resolução adequada para leitura.
