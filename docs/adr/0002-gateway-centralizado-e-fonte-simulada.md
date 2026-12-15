# ADR-0002 — Gateway centralizado e fonte simulada

- **Status:** Aprovada (15/12/2026). Implementada na A05 (15/12/2026), com as ressalvas abaixo.
- **Ressalvas da implementação (A05):**
  - `InProcessTransport` ainda usa o cliente WSGI do Flask para passar pela rota `POST /api/medicoes`; a chamada direta ao `GatewayReceiver`/`DataRouter` depende da A09.
  - A simulação do painel usa as séries legadas, com `nivel_mm`, até o nível sair das visualizações (A12/A13, ADR-0009). A linha de comando já usa `SyntheticSeries`, sem nível.
  - `--total N` foi acrescentado na linha de comando para N sem limite; `--equipamentos` mantém o intervalo de 1 a 4 dos IDs conhecidos, que um teste atual verifica.
- **Relacionados:** ADR-0006; A01 P-07, P-15 e R13; plano A05 e A09

## Contexto

No campo, uma única ESP32 principal receberá as leituras de N infiltrômetros e as repassará ao servidor pela Wi-Fi local. A comunicação interna entre os instrumentos e a ESP é responsabilidade do hardware. Nesta fase só há dados simulados.

**Como é hoje:**

- `simulador.simular_gateway` já intercala as leituras pela API.
- O painel injeta o `ClienteInterno`, que embrulha `app.test_client()`. Com isso, a simulação de uso normal depende do cliente de teste do Flask (`app.py:143-160`).
- Existe o modo `--sem-gateway` (`simular_varios`), no qual cada infiltrômetro envia por conta própria, contrariando a topologia definida.
- As threads de simulação não têm controle (P-15).

## Alternativas

1. **Manter o simulador como está.** Continua acoplado ao Flask de teste e ao limite de 4.
2. **`MockGateway` com um `GatewayTransport` substituível.** `HttpTransport` atende a CLI e o processo externo; `InProcessTransport` atende o painel e chama o mesmo `GatewayReceiver` da rota HTTP.
3. **O mock grava direto no storage.** Pula a validação e a deduplicação da ingestão, de modo que o mock deixa de exercitar o caminho do hardware.

## Decisão proposta

Adotar a alternativa 2.

- **`MockGateway(gateway_id, device_ids, transport, clock, interval_s, step_ms)`:** representa a ESP principal. Abre ou descobre os ensaios, envia leituras intercaladas (uma de cada instrumento por rodada) e reenvia a mesma leitura até 3 vezes quando falta confirmação (comportamento atual de `_enviar`).
- **`GatewayTransport` (Protocol):** a única interface do projeto, porque é a fronteira entre a fonte de dados e o servidor.
  - `HttpTransport` usa `requests`.
  - `InProcessTransport` passa o mesmo dicionário JSON pelo mesmo `GatewayReceiver` e `DataRouter` usados pela rota `POST /api/medicoes`. A validação é idêntica e não depende de `app.test_client`.
- **`SimulationRunner`:** executa simulações em segundo plano no servidor, com limite de execuções simultâneas, cancelamento e consulta de estado. Substitui a lista global `simulacoes`, que é mantida pela fachada enquanto os testes a usarem.
- **Topologia na arquitetura final:** só o gateway fala com o servidor.
  - `simular_varios` e `--sem-gateway` continuam disponíveis como **legado**, porque um teste atual os usa.
  - Esse modo é marcado como obsoleto na CLI e na documentação.
  - A remoção depende de aprovação e da migração do teste.
- **Dados simulados:** sempre marcados `origem: "simulado"`, como hoje (R16).

## Justificativa

- O mock exercita exatamente o mesmo caminho de validação e persistência que o hardware usará.
- Trocar o mock pela ESP real, ou por outro transporte (MQTT, por exemplo), passa a exigir só um novo transporte. Nada muda no domínio.

## Consequências

- O `simulador.py` vira fachada da CLI.
- A rota `POST /painel/simular` continua com a mesma interface de formulário.
- O painel deixa de depender de `app.test_client()`.

## Riscos

- **Divergência entre os dois transportes.** Mitigação: um teste parametrizado roda o mesmo cenário por `HttpTransport` (servidor real em porta efêmera) e por `InProcessTransport` e compara os CSVs.
- **Threads presas no encerramento.** Mitigação: `SimulationRunner` com cancelamento e `join` com tempo limite.

## Testes necessários

- N = 1, 2, 4, 5 e 50, com IDs distintos e intercalação.
- Reenvio após timeout simulado gera `duplicada`, sem nova linha.
- Desconexão e atraso simulados.
- Paridade entre `HttpTransport` e `InProcessTransport`.
- Limite e cancelamento do `SimulationRunner`.
- Testes atuais: `test_gateway`, `test_selecao_equipamentos` e `test_dia2::test_dois_infiltrometros…`.
