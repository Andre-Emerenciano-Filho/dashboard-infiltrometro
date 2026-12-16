# ADR-0007 — Um ensaio ativo por infiltrômetro

- **Status:** Aprovada (15/12/2026): o segundo ensaio ativo retorna 409. Implementada na A07 (15/12/2026): API, painel e `MockGateway` passam pelo `ExperimentManager.start_sessions`, sob lock. A mensagem do `409` lista o `ensaio_id` ativo de cada infiltrômetro ocupado. A abertura de vários infiltrômetros é tudo ou nada. Estado herdado com dois ativos: nada é encerrado, há `WARNING` com os IDs e a abertura fica bloqueada. Pendente: sinalização visual desse estado no painel (A12). Sinalização no painel implementada na A12.
- **Relacionados:** ADR-0003; A01 P-05 (sondagem P07); plano A07

## Contexto

O painel recusa (409) abrir um ensaio para um infiltrômetro que já tem ensaio ativo (`app.py:217-221`). A API `POST /api/ensaios` aceita (201) (`app.py:255-277`).

Com dois ensaios ativos, `GET /api/gateways/<id>` informa à ESP só o mais recente, mas o antigo continua aceitando leituras. Isso pode dividir os dados de uma coleta.

O responsável determinou um único ensaio ativo por infiltrômetro, qualquer que seja a origem.

## Alternativas

1. **Regra em cada rota.** Duplicada e sujeita a divergência (é a situação atual).
2. **Regra no `ExperimentManager.start_session`, sob lock,** aplicada a todos os caminhos.
3. **Encerrar automaticamente o ensaio anterior ao abrir um novo.** Encerramento silencioso, que poderia interromper uma coleta em andamento por engano.

## Decisão proposta

Adotar a alternativa 2.

- `start_session` verifica, sob o lock de ciclo de vida, se o infiltrômetro já tem ensaio ativo em qualquer campanha. Se tiver, levanta `ConflictError` com uma mensagem que informa o `ensaio_id` ativo. A API e o painel respondem 409.
- **Mudança de comportamento da API v0:** hoje a API responde 201 nesse caso; passa a responder 409. É uma restrição, não uma mudança de formato, e é exigida pelo responsável. Será registrada no changelog e no contrato. A instrumentação feita na A02 mostrou que **nenhum** dos 55 testes depende do comportamento atual.
- **Estado inconsistente herdado:** se, ao iniciar, existirem dois ensaios ativos para o mesmo infiltrômetro (criados antes da regra):
  - nada é encerrado automaticamente;
  - a situação é registrada em log `WARNING` e sinalizada no painel;
  - a abertura de um novo ensaio para esse ID fica bloqueada até a intervenção do operador;
  - as medições aos ensaios existentes continuam sendo aceitas, como hoje, para não perder dados.

## Justificativa

- Uma regra, um lugar.
- Elimina a ambiguidade de roteamento na ESP.
- Não encerra nada sem ação humana.

## Consequências

- O operador precisa encerrar explicitamente o ensaio anterior, como o painel já exige.
- Uma ESP que reabra ensaios após reiniciar recebe 409 e pode descobrir o ensaio ativo em `GET /api/gateways/<id>`.

## Riscos

- **ESP futura que dependa de abrir ensaios repetidamente.** Mitigação: o 409 inclui o `ensaio_id` ativo, e o contrato de hardware (F01) define o fluxo.

## Testes necessários

- Segundo ensaio via API → 409, com o ID ativo na mensagem.
- Segundo via painel → 409 (já existente).
- Abertura concorrente de dois ensaios para o mesmo ID: exatamente um 201.
- Após encerrar, abrir um novo → 201.
- Estado herdado com dois ativos: bloqueio da abertura, medições aceitas e aviso registrado.
- Os 55 testes atuais continuam verdes.
