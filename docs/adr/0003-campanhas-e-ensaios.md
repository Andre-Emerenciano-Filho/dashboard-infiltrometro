# ADR-0003 — Campanhas e ensaios

- **Status:** Aprovada (15/12/2026), com a compatibilidade da API v0 preservada. Implementada na A07 (15/12/2026), com as ressalvas abaixo.
- **Ressalvas da implementação (A07):**
  - O arquivo da campanha ficou em `dados/_campanha-<campanha_id>.json` (raiz da pasta de dados), e não em `dados/_campanhas/`. Uma subpasta seria listada como se fosse um infiltrômetro por código e testes existentes que assumem que `dados/` só contém pastas de equipamentos. O prefixo `_` continua inválido em ID de infiltrômetro. O histórico já ignora diretórios iniciados por `_`.
  - A campanha encerra sozinha quando o último ensaio ativo dela é encerrado (decisão da implementação, reversível), além de encerrar pelo botão do gateway. Encerrar um ensaio que não é o último não encerra a campanha.
  - Uma campanha ativa por gateway não mistura origem: abrir ensaio `equipamento` com campanha `simulado` ativa (ou o inverso) no mesmo gateway recebe `409`.
  - Sem `gateway_id` na API v0, cada abertura cria a própria campanha implícita (`criada_por: "api_v0"`).
  - A campanha guarda `gateway_id` e `origem`; o metadado `campanha_id` entra só nos ensaios novos. O `.json` de ensaios antigos não é tocado.
  - `GET /api/gateways/<id>` ganhou o campo aditivo `campanha_ativa` (`null` quando não há) e `POST /api/ensaios` ganhou `campanha_id` na resposta.
  - Pendente: a gravação dos metadados ainda passa pelo `EnsaiosCSV` (adaptador `CsvSessionStore`); a A08 o encapsula.
- **Relacionados:** ADR-0004, ADR-0007 e ADR-0009; A01 P-03; plano A07 e A10

## Contexto

Hoje existe só o **ensaio**, uma sessão de um infiltrômetro guardada em `dados/<infiltrometro_id>/<ensaio_id>.csv` + `.json`.

Os ensaios abertos juntos pelo painel compartilham apenas o nome e o gateway. Não há identificador que os agrupe, e por isso não dá para consolidar "a coleta" num CSV geral de forma determinística (P-03).

O responsável determinou:

- dois conceitos distintos, campanha e ensaio;
- identificador único para a campanha;
- preservação dos ensaios históricos sem campanha;
- nenhuma regravação de CSV histórico.

## Alternativas

1. **Campanha como diretório** (`dados/<campanha>/<infiltrometro>/<ensaio>.csv`). Exige mover os arquivos existentes ou manter dois layouts. Contraria "não regravar histórico".
2. **Campanha como metadado:** arquivo `dados/_campanhas/<campanha_id>.json` e campo `campanha_id` no `.json` dos ensaios **novos**. O layout dos CSVs não muda.
3. **Inferir a campanha** pelo nome e horário. É ambíguo e não determinístico.

## Decisão proposta

Adotar a alternativa 2.

### Modelo

- `Campaign(campanha_id: UUID, nome, gateway_id, origem: simulado|equipamento, criada_em, encerrada_em | None, criada_por: painel|api_v0)`.
- `Session(ensaio_id: UUID, infiltrometro_id, campanha_id: UUID | None, gateway_id | None, origem, nome, criado_em, encerrado: bool)`.

### Vínculos

- Uma campanha pertence a um gateway e agrupa 0 ou mais ensaios.
- Um ensaio pertence a exatamente um infiltrômetro, a no máximo uma campanha (`None` para o histórico) e ao gateway da campanha.
- Na campanha, cada infiltrômetro tem no máximo um ensaio ativo (ADR-0007).

### Regras

- **Uma campanha ativa por gateway.** Com uma única ESP, isso equivale a uma campanha ativa no sistema, sem fixar esse número no código.
- **Ensaio aberto pelo painel:** sempre numa campanha, criada ali ou já ativa.
- **Ensaio aberto pela API v0** (`POST /api/ensaios`, contrato preservado, sem campo novo obrigatório):
  - com `gateway_id` e campanha ativa nesse gateway, o ensaio entra nela;
  - sem campanha ativa, ou sem `gateway_id`, cria-se uma **campanha implícita** (`criada_por: "api_v0"`, nome derivado do primeiro ensaio);
  - com `gateway_id` e sem campanha ativa, a campanha implícita fica ativa e os ensaios seguintes do mesmo gateway entram nela.
- **Encerrar a campanha:** encerra todos os seus ensaios ativos. Isso substitui, com o mesmo efeito, o "encerrar os N ensaios do gateway" (R12). Encerrar um ensaio individual não encerra a campanha.
- **Ensaios históricos sem `campanha_id`:**
  - continuam no histórico e na visão individual;
  - aparecem num agrupamento de apresentação "Sem campanha (histórico)", sem arquivo novo;
  - não entram em nenhum CSV geral;
  - nenhum `.json` existente é reescrito para receber campanha.
- **Escrita de metadados:** `_campanhas/<id>.json` é escrito de forma atômica (arquivo temporário, `fsync` e `os.replace`). O encerramento é registrado no próprio JSON (`encerrada_em`) com a mesma técnica.

## Justificativa

- Não move nem reescreve dados.
- O layout atual (R08) e o contrato v0 (R01) continuam válidos.
- O vínculo explícito permite o CSV geral determinístico (ADR-0004).

## Consequências

- O `ExperimentManager` concentra o ciclo de vida.
- `GET /api/gateways/<id>` continua informando `ensaios_ativos` e pode ganhar `campanha_ativa` (campo aditivo).
- A campanha implícita resolve a API v0 sem exigir mudança da ESP.

## Riscos

- **Campanhas implícitas proliferarem se a ESP abrir ensaios sem `gateway_id`.** Mitigação: registrar em log e exibir no painel. A decisão final depende do contrato de hardware (pendência).
- **Corrida entre "abrir ensaio" e "encerrar campanha".** Mitigação: um lock do `ExperimentManager` para as operações de ciclo de vida.
- **Pasta `_campanhas` confundida com infiltrômetro.** Mitigação: o prefixo `_` é inválido em ID, e o histórico ignora diretórios iniciados por `_`, com teste.

## Testes necessários

- Abrir uma campanha com 1, 2 e 5+ instrumentos.
- API v0 com e sem `gateway_id`, com e sem campanha ativa.
- Ensaio legado sem campanha: visível no histórico, fora do CSV geral, arquivos com o mesmo hash antes e depois.
- Encerrar a campanha encerra os ensaios ativos e é idempotente.
- Nova campanha não mistura dados com a anterior (T10).
- Concorrência entre abertura e encerramento.
