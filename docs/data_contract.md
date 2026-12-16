# Contrato de dados — `v0-provisorio`

- **Situação:** contrato em uso, formalizado na A04 e atualizado na A15 (15/12/2026).
- **Implementação:**
  - modelo `infiltro.core.measurement.Measurement`;
  - validação estrutural em `infiltro.modules.distribution.gateway_receiver.GatewayReceiver`;
  - formatos de ID em `infiltro.core.identifiers`.
- **Decisões relacionadas:** ADR-0005 (formatos), ADR-0009 (legado e `nivel_mm`) e ADR-0010 (erros).

> ⚠️ **Nomes, unidades, referências de pressão, frequência e transporte são provisórios** até a definição do hardware. Nada aqui foi validado com o equipamento real; todos os dados atuais vêm do simulador.

## 1. Grandezas e metadados

Cada medição tem **exatamente três grandezas experimentais**. Os outros campos são metadados de roteamento e rastreabilidade.

| Campo | Papel | Tipo JSON | Regra estrutural | Unidade (provisória) |
|---|---|---|---|---|
| `tempo_ms` | Grandeza | inteiro | ≥ 0. `true`/`false` e decimais são recusados | ms desde o início da coleta, no relógio do equipamento (não é relógio global) |
| `pressao_ar_kpa` | Grandeza | número | Finito; `NaN`, `±inf`, texto, booleano e inteiros fora do intervalo de `float` são recusados | kPa. Referência (absoluta ou manométrica) **a confirmar** |
| `pressao_coluna_agua_kpa` | Grandeza | número | Igual a `pressao_ar_kpa` | kPa. Referência **a confirmar** |
| `infiltrometro_id` | Metadado | texto | `[A-Za-z0-9][A-Za-z0-9_-]{0,31}`; não pode começar por `_` | — |
| `ensaio_id` | Metadado | texto (UUID) | Valor devolvido por `POST /api/ensaios` | — |
| `sequencia` | Metadado | inteiro | ≥ 1. Identifica retransmissões e lacunas | — |
| `gateway_id` | Metadado (opcional) | texto | Mesmo formato do `infiltrometro_id`. Se vier, deve ser o gateway do ensaio (senão `409`) | — |
| `nivel_mm` | **Legado** (opcional) | número ou `null` | Finito e ≥ 0 | mm. Fora das novas coletas e visualizações (seção 4) |

Campos extras e obrigatórios ausentes são recusados.

Não há limites físicos de faixa. Por exemplo, pressões negativas ou muito grandes são estruturalmente válidas, porque não existe faixa acordada para elas.

## 2. Preservação dos valores

- Os números das pressões são gravados com a representação `repr` do `float` do Python, sem arredondamento.
  - Um **inteiro** é aceito e gravado como `float`: `101` vira `101.0`. Esse é o comportamento v0, mantido por compatibilidade.
  - Exemplos verificados em teste: `101.30000000000001`, `1e-07`, `-0.0`, `5e-324` e `1.7976931348623157e+308`.
- Nenhum valor é convertido, filtrado, interpolado ou preenchido.
- Lacunas de `sequencia` são contadas e nunca preenchidas.

## 3. Payloads

### `POST /api/ensaios`

```json
{"infiltrometro_id": "INF-01", "nome": "Parcela A", "origem": "simulado", "gateway_id": "ESP-01"}
```

Só `infiltrometro_id` é obrigatório. As regras dos opcionais são:

- `nome`: 1 a 80 caracteres imprimíveis, numa linha;
- `origem`: `simulado` ou `equipamento` (padrão `equipamento`).

Em caso de sucesso, a resposta é `201`:

```json
{"ensaio_id": "<uuid>", "infiltrometro_id": "INF-01", "gateway_id": "ESP-01", "estado": "ativo",
 "campanha_id": "<uuid>"}
```

`campanha_id` é aditivo (A07). Com `gateway_id` e campanha ativa nesse gateway, o ensaio entra nela; caso contrário uma **campanha implícita** é criada (`criada_por: "api_v0"`), uma por abertura quando não há `gateway_id`. Um gateway não mistura `simulado` e `equipamento` numa campanha ativa.

Um infiltrômetro que já tem ensaio ativo (de qualquer origem ou campanha) **não ganha outro**: a resposta é `409` com `{"erro": "Encerre antes o ensaio ativo de INF-01 (INF-01: <ensaio_id ativo>)."}`. Isso substitui o `201` anterior para esse caso (decisão do responsável em 15/12/2026, ADR-0007). `POST /api/ensaios/<id>/encerrar` continua idempotente; ao encerrar o último ensaio ativo de uma campanha, a campanha também é encerrada. `GET /api/gateways/<id>` ganhou `campanha_ativa` (objeto com `campanha_id`, `nome`, `gateway_id`, `origem`, `criada_em`, `criada_por`, `encerrada_em`, ou `null`).

Metadados da campanha ficam em `dados/_campanha-<campanha_id>.json`, gravados de forma atômica. O `campanha_id` é gravado no `.json` dos ensaios **novos**; os ensaios anteriores à A07 não são reescritos e aparecem sem campanha.

### `POST /api/medicoes`

Exige `Content-Type: application/json`; caso contrário, responde `415`.

```json
{"infiltrometro_id": "INF-01", "ensaio_id": "f28133ce-0ee8-4ac6-9c16-9961cd150bc0",
 "sequencia": 2, "tempo_ms": 1008, "pressao_ar_kpa": 101.28, "pressao_coluna_agua_kpa": 0.975,
 "gateway_id": "ESP-01"}
```

| Situação | Status | Corpo |
|---|---|---|
| Nova sequência gravada com `fsync` | `201` | `resultado: "gravada"`, `recebido_em`, `sequencias_ausentes` e os IDs |
| Reenvio idêntico (inclusive após reinício) | `200` | `resultado: "duplicada"`, sem nova linha |
| Mesma sequência com outros valores; ensaio encerrado; infiltrômetro ou gateway diferente do ensaio | `409` | `{"erro": "..."}` |
| Ensaio inexistente | `404` | `{"erro": "Ensaio ou rota inexistente."}` |
| Estrutura inválida | `400` | `{"erro": "<motivo>"}`, também registrado em log `WARNING` com infiltrômetro, ensaio e sequência, sem o payload completo |
| `POST` de página de outra origem | `403` | `codigo: "origem_recusada"` |
| Corpo acima de 64 KiB | `413` | `codigo: "corpo_muito_grande"` |
| Falha ao gravar em disco | `503` | `codigo: "falha_de_armazenamento"`; nada foi confirmado, reenvie |
| Erro inesperado | `500` | `{"erro": "Erro interno do servidor.", "codigo": "erro_interno"}` |

Os corpos de `404` e `409` ganharam o campo `codigo` (`inexistente`, `conflito`, `ensaio_requer_intervencao`). O `400` continua com o corpo v0, só `erro`.

Um corpo que não se deixa ler como JSON (sintaxe, vazio, `null` ou aninhamento excessivo) recebe `400` com “O corpo não é um JSON válido; envie um objeto.” (Plano D). Antes, o aninhamento excessivo respondia `500`.

Perfil recomendado para novos emissores: os sete campos mais `gateway_id`, sem `nivel_mm`; `sequencia` e `tempo_ms` em 32 bits sem sinal. O servidor não impõe limite superior (ver o relatório do Plano D, P1). Detalhes para o firmware: [guia da ESP32](integracao/GUIA_INTEGRACAO_ESP32.md).

As mensagens de `400` do v0 foram preservadas, por exemplo `"tempo_ms deve ser um inteiro não negativo."`. Quando há mais de um erro no payload, a verificação segue esta ordem e a resposta informa o primeiro encontrado:

1. campos;
2. `infiltrometro_id`;
3. `ensaio_id`;
4. `gateway_id`;
5. `sequencia`;
6. `tempo_ms`;
7. pressões;
8. `nivel_mm`.

## 4. `nivel_mm` e compatibilidade (ADR-0009)

- **Contrato v0:** continua aceitando `nivel_mm` opcional, para não quebrar clientes. Se o campo vier, é gravado na coluna existente; se não vier, a coluna fica vazia.
- **Novas coletas:** não devem enviar `nivel_mm`. Desde a B01, nenhuma simulação (painel ou linha de comando, inclusive `--sem-gateway`) o envia. Só a função legada `leitura_simulada`, usada por testes de compatibilidade, ainda o gera.
- **Contrato v1, sem o campo:** depende do contrato de hardware e não existe ainda.
- **Dados históricos:** nunca são apagados nem regravados. O formato anterior ao v0 (`dados/<ensaio_id>.csv` com `sequencia;tempo_ms;nivel_mm`) continua legível e baixável, e recusa novas medições.

## 5. Arquivo persistido (CSV individual)

| Item | Valor |
|---|---|
| Caminho | `dados/<infiltrometro_id>/<ensaio_id>.csv`, com metadados em `<ensaio_id>.json` e marcador `<ensaio_id>.encerrado` |
| Codificação | UTF-8 com BOM |
| Separador e decimal | `;` e ponto decimal |
| Fim de linha | CRLF |
| Colunas | `recebido_em;infiltrometro_id;ensaio_id;sequencia;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa;nivel_mm` |
| Ordem das linhas | Ordem de chegada |
| `recebido_em` | Horário local do servidor, ISO 8601 com fuso |
| `gateway_id` | Fica no `.json`, não no CSV |

Uma linha só está gravada quando termina em CRLF. Se o arquivo terminar numa linha incompleta, o servidor copia o original para `dados/_recuperacao/<ensaio_id>/` (com relatório `.json`) e retira apenas esse trecho (até 4 KiB). Qualquer outro defeito deixa o arquivo como está e o ensaio passa a recusar gravações (ADR-0008).

## 6. Exportações (ADR-0005)

| Arquivo | Rota | Colunas | Ordem |
|---|---|---|---|
| `<infiltrometro>_<ensaio>_simplificado.csv` | `GET /api/ensaios/<id>/csv` | `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` | `tempo_ms`, `sequencia` |
| `campanha_<id>_geral.csv` | `GET /api/campanhas/<id>/csv` (ou `?formato=simplificado`) | `infiltrometro_id` e as três acima | infiltrômetro (ordem natural), ensaio (data de criação), `tempo_ms`, `sequencia` |
| bruto individual (`<id>.csv`) | `GET /api/ensaios/<id>/csv?formato=bruto` | as gravadas | chegada |
| `<prefixo>_campanha_<id>_geral_bruto.csv` (C06) | `GET /api/campanhas/<id>/csv?formato=bruto` | `recebido_em;infiltrometro_id;ensaio_id;sequencia;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa;nivel_mm;campanha_id;gateway_id;origem` | infiltrômetro (ordem natural), ensaio (data de criação); dentro do ensaio, chegada |

- Os valores saem com o mesmo texto do arquivo gravado, sem conversão.
- Todos usam UTF-8 com BOM, `;`, ponto decimal e CRLF.
- Cada arquivo é um *snapshot* do instante do pedido; no geral, todos os ensaios são fotografados juntos.
- Ensaios no formato anterior ao v0 só têm o download bruto.
- **Consolidado completo ou recusado (Plano D).** O arquivo da campanha em `dados/` passou a listar os ensaios abertos nela (`ensaios`, fora das respostas da API). Se um deles sumir ou ficar com metadados ilegíveis, os dois consolidados respondem `409` citando o ID; os individuais íntegros continuam disponíveis. Campanhas criadas antes disso não têm a lista e não são conferidas. `GET /api/campanhas/<id>` e a tela da coleta apontam os ausentes (`ensaios_ausentes`, campo presente só quando há algum).
- **Bruto geral (C06).** Cada linha é uma linha persistida de um bruto individual, com o mesmo texto em cada coluna gravada (inclusive `nivel_mm` vazio ou preenchido em dados antigos); `campanha_id`, `gateway_id` e `origem` vêm dos metadados do ensaio. A projeção das linhas de um `ensaio_id` nas colunas do bruto individual é igual ao arquivo individual do mesmo instante. Nenhuma linha é criada, removida ou reordenada dentro do ensaio. O prefixo do nome é `simulado` ou `real` (origem `equipamento`), porque a origem não aparece no CSV simplificado.
- `formato` aceita `simplificado` (padrão) e `bruto`; outro valor recebe `400`. Até o Plano B, o CSV geral ignorava o parâmetro e devolvia o simplificado.

## 7. Filtro por origem (B02)

`GET /api/campanhas`, `/api/infiltrometros` e `/api/gateways` aceitam `?origem=simulado|equipamento`, sem mudar a resposta quando o parâmetro falta. Com o filtro, `/api/gateways` acrescenta `estado_coleta` (texto exibido no painel).

**Origem confirmada:** um ensaio aberto sem `origem` é gravado como `equipamento` (padrão v0) e tratado como coleta real; o servidor não distingue o valor declarado do padrão. Ensaios sem origem gravada são “não identificados” e não entram em nenhum dos filtros.

## 8. Consulta incremental (B03)

`GET /api/ensaios/<id>/medicoes?limite=&desde=<cursor>` e `GET /api/campanhas/<id>/medicoes?limite=&desde=<ensaio_id>:<cursor>` (um `desde` por ensaio). `limite` vai de 1 a 5000. Cada série volta com `cursor`, `total` (linhas no arquivo) e `reiniciar` (o cursor enviado não confere; a série vem do início). O cursor segue a ordem de chegada, não `tempo_ms` nem `sequencia`, e deve ser tratado como opaco. Sem parâmetros, a resposta é a série completa.

## 9. Ensaios que requerem intervenção (B04)

Um ensaio com metadados ilegíveis ou linha defeituosa volta com `defeito` (texto) em `GET /api/ensaios/<id>/medicoes` e na visão da campanha; valores ilegíveis saem como o texto gravado. Novas leituras recebem `409 ensaio_requer_intervencao`. O CSV geral da campanha recusa (`409`) enquanto houver linha defeituosa; com metadados ilegíveis o ensaio perde o vínculo com a campanha e fica fora dele. Se o arquivo for alterado depois de verificado pelo servidor e uma linha ficar sem tempo ou sequência legível, os CSVs simplificados (individual e geral) respondem `409`; o bruto individual continua disponível.

## 10. Disponibilidade por ESP (C03)

`GET /api/gateways/<gateway_id>/disponibilidade?origem=simulado|equipamento` (padrão `equipamento`):

```json
{"gateway_id": "ESP-01", "origem": "simulado", "descoberta": true, "disponiveis": 5, "total": 6,
 "infiltrometros": [{"infiltrometro_id": "INF-01", "presenca": "online", "ocupado": false,
   "selecionavel": true, "motivo": null, "confirmado_em": "2026-12-15T10:00:00-03:00"}, "…"]}
```

- `presenca`: `online` ou `offline`, tal como a fonte informa; `confirmado_em` é o instante da última confirmação (nulo quando offline).
- `ocupado`: o infiltrômetro tem ensaio ativo em qualquer ESP. `selecionavel` = online e não ocupado; `motivo` explica o bloqueio.
- **Simulado:** a presença vem do inventário simulado (`Settings.simulated_inventory`, padrão `ESP-01` com cinco online e um offline; IDs seguem entre ESPs).
- **Real:** a ESP ainda não informa presença (pendência B07). A resposta tem `descoberta: false` e lista vazia, e o painel mostra “Aguardando equipamento” com a configuração manual recolhida. Nada é inventado.
- Gateway desconhecido para a origem: `404`. `origem` inválida: `400`.
- O início por cartões (`POST /painel/simular` com `selecao=cartoes` e um `infiltrometro` por marcado) aplica a regra de seleção no servidor: se algum ID deixou de ser selecionável, responde `409` com “Revise a seleção.” e o motivo por ID, sem abrir nenhum ensaio.
- Todo `POST /painel/simular`, com cartões ou com os campos antigos, recusa com `409` se a ESP já tiver coleta ativa.

## 11. Resumo e encerramento da campanha (C05)

`GET /api/campanhas/<campanha_id>` devolve os metadados da campanha (`campanha_id`, `nome`, `gateway_id`, `origem`, `criada_em`, `criada_por`, `encerrada_em`) e:

- `ativa`, `agora` (relógio do servidor, base do cronômetro);
- `participantes`: `infiltrometro_id`, `ensaio_id`, `nome`, `criado_em`, `encerrado`, `medicoes`, `ultima_leitura`, `estado` (“Aguardando primeira leitura”, “Recebendo”, “Sem comunicação”, “Falha de leitura” ou “Encerrado”) e, se houver, `defeito`;
- `totais`: `participantes`, `comunicando`, `medicoes`, `ultima_leitura`, `com_falha` (lista de IDs).

`POST /api/campanhas/<campanha_id>/encerrar` encerra só os ensaios ativos **daquela campanha** e interrompe a simulação em segundo plano dela, se houver. Resposta `200`: `{"campanha_id", "encerrados": [ensaio_id…], "ja_encerrada": bool, "estado": "encerrada"}`. Repetir o pedido, inclusive de uma página antiga, não alcança outra campanha do mesmo gateway. 
### Descontinuada: `POST /api/gateways/<id>/encerrar`

Desde 16/12/2026. Corpo e status não mudaram. Como o pedido não diz qual coleta, um pedido atrasado alcança a coleta seguinte da mesma ESP. A resposta leva `Deprecation: @1797379200` (RFC 9745) e, se havia coleta ativa, `Link: </api/campanhas/<id>/encerrar>; rel="successor-version"`; o uso é registrado no log. Substituta: `POST /api/campanhas/<id>/encerrar` (o `campanha_id` vem de `GET /api/gateways/<id>`, em `campanha_ativa`). Ensaios antigos sem campanha: `POST /api/ensaios/<id>/encerrar`. A remoção exige nova decisão do responsável; não há data.

