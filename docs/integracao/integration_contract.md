# Contrato de integração ESP principal ↔ notebook — proposta `v0-integracao.1`

- **Data:** 15/12/2026. **Situação:** proposta. O lado do servidor está implementado e verificado com mensagens simuladas; **nada foi acordado com a equipe de ESP/LoRa nem testado em hardware**.
- Tipos, limites e códigos HTTP de cada campo: [contrato de dados](../data_contract.md). Este documento trata só do comportamento do gateway.
- Passo a passo para o firmware, com exemplos executáveis: [guia da ESP32](GUIA_INTEGRACAO_ESP32.md).
- O comportamento de emissor (fila, reenvio, falhas) pode ser ensaiado com `simulador.py --emular-esp` (Plano D).

## 1. Dois enlaces

| Enlace | Responsável | Neste contrato |
|---|---|---|
| Instrumentos → ESP principal (LoRa ou outro) | Equipe de hardware | **Não.** A ESP entrega ao servidor só leituras já recebidas, com o `infiltrometro_id` de origem |
| ESP principal → notebook (Wi-Fi local criado pela ESP, HTTP/JSON) | Este projeto e a equipe de hardware | **Sim** |

O notebook entra na rede da ESP; o painel escuta nesse IP (`--host`). Não há internet, login nem TLS.

## 2. Ciclo do gateway (comportamento implementado no servidor)

1. **Descobrir os ensaios:** `GET /api/gateways/<gateway_id>` devolve `ensaios_ativos` (`infiltrometro_id`, `ensaio_id`) e `campanha_ativa` (com `origem`). Consultar ao ligar, após reconectar e após um `404`/`409`. Quem abre o ensaio pode ser o operador no painel ou a própria ESP (`POST /api/ensaios`).
2. **Origem:** quem abre o ensaio declara `origem`; a ESP deve declarar `"equipamento"` (é também o padrão). A leitura não leva origem.
3. **Enviar:** uma leitura por `POST /api/medicoes`, com `gateway_id`. `sequencia` é por ensaio, começa em 1 e não se repete com outro conteúdo.
4. **Confirmação:** só `201` (`gravada`) ou `200` (`duplicada`) autorizam descartar a leitura.
5. **Falhas:**

| Resposta | O que o gateway faz |
|---|---|
| Sem resposta, `503`, `500` | Guardar e reenviar a mesma mensagem, com espera crescente |
| `400`, `415`, `413` | Não reenviar igual; é defeito de programa. Registrar |
| `404`, `409` | Não insistir: consultar os ensaios ativos (passo 1). Leituras de um ensaio encerrado não entram em outro |

6. **Fora de ordem e atraso:** aceitos em qualquer ordem enquanto o ensaio estiver ativo; lacunas aparecem em `sequencias_ausentes`.
7. **Reinício da ESP:** o servidor não depende dele. Para continuar o mesmo ensaio, a ESP precisa retomar `sequencia` sem reutilizar números com outro conteúdo (guardar o contador ou encerrar e abrir outro ensaio).
8. **Reinício do notebook:** ensaios continuam ativos; reenvios respondem `duplicada`.

## 3. Exemplos verificados

Executados por `tests/integration/test_contrato_b07.py`, na ordem, com `<ensaio_id>` trocado pelo valor aberto.

<!-- exemplos -->
```json
[
 {"caso": "válida", "status": 201, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 2, "tempo_ms": 2000, "pressao_ar_kpa": 101.28, "pressao_coluna_agua_kpa": 0.975, "gateway_id": "ESP-01"}},
 {"caso": "duplicada", "status": 200, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 2, "tempo_ms": 2000, "pressao_ar_kpa": 101.28, "pressao_coluna_agua_kpa": 0.975, "gateway_id": "ESP-01"}},
 {"caso": "tardia (fora de ordem)", "status": 201, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 1, "tempo_ms": 1000, "pressao_ar_kpa": 101.3, "pressao_coluna_agua_kpa": 0.99, "gateway_id": "ESP-01"}},
 {"caso": "inválida: mesma sequência, outro valor", "status": 409, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 1, "tempo_ms": 1000, "pressao_ar_kpa": 99.9, "pressao_coluna_agua_kpa": 0.99, "gateway_id": "ESP-01"}},
 {"caso": "inválida: pressão como texto", "status": 400, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 3, "tempo_ms": 3000, "pressao_ar_kpa": "101.3", "pressao_coluna_agua_kpa": 0.99, "gateway_id": "ESP-01"}},
 {"caso": "inválida: gateway de outro ensaio", "status": 409, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "<ensaio_id>", "sequencia": 3, "tempo_ms": 3000, "pressao_ar_kpa": 101.3, "pressao_coluna_agua_kpa": 0.99, "gateway_id": "ESP-02"}},
 {"caso": "inválida: ensaio inexistente", "status": 404, "corpo": {"infiltrometro_id": "INF-01", "ensaio_id": "00000000-0000-4000-8000-000000000000", "sequencia": 3, "tempo_ms": 3000, "pressao_ar_kpa": 101.3, "pressao_coluna_agua_kpa": 0.99, "gateway_id": "ESP-01"}}
]
```

## 4. Decisões

**Confirmadas pelo responsável do projeto:** três grandezas por medição (tempo, pressão do ar, pressão da coluna d’água); um único gateway como fonte; um ensaio ativo por instrumento (ADR-0007); origem omitida conta como `equipamento`.

**Pendentes (bloqueiam ou não o primeiro teste físico):**

| Pendência | Responsável | Bloqueia a F01? |
|---|---|---|
| Unidade e referência das pressões (absoluta ou manométrica) | Equipe de hardware e orientação | Sim |
| Origem de `tempo_ms` e comportamento do relógio no reinício | Equipe de ESP | Sim |
| Persistência de `sequencia` e de leituras não confirmadas na ESP | Equipe de ESP | Sim |
| Frequência de amostragem por instrumento | Equipe e orientação | Sim (define carga e duração) |
| IDs físicos dos instrumentos e do gateway | Equipe de hardware | Sim |
| ESP ou operador abre o ensaio | Equipe de ESP e operador | Sim |
| Transporte final (HTTP/JSON proposto) | Equipe de ESP | Sim |
| Sincronização de tempo entre instrumentos | Equipe de LoRa | Não |
| Envio em lote | Equipe de ESP e servidor | Não |

Enquanto houver pendência que bloqueie, a F01 permanece pendente.
