# Guia de integração da ESP32 principal

Para a equipe de hardware. Descreve o que a ESP precisa fazer para que cada medição chegue ao notebook e seja gravada uma única vez.

> **Situação (16/12/2026):** o lado do servidor está implementado e verificado com dados simulados. **Nada foi testado em hardware.** Os itens marcados como *hipótese* precisam ser confirmados pela equipe (seção 10).

Referências: [contrato de dados](../data_contract.md) (tipos e códigos), [contrato de integração](integration_contract.md) (comportamento do gateway).

## 1. Dois enlaces diferentes

| Enlace | Quem cuida | O que o servidor vê |
|---|---|---|
| Instrumentos → ESP principal (LoRa) | Equipe de hardware | Nada. Alcance, endereços, perdas e sincronização ficam na ESP |
| ESP principal → notebook (Wi-Fi local, HTTP/JSON) | Este guia | Uma requisição por medição, com o `infiltrometro_id` de origem |

Há **uma** ESP principal por coleta, com N instrumentos. Não há internet, login, TLS nem banco de dados.

## 2. Rede e endereço do notebook

1. A ESP cria a rede Wi-Fi e o notebook entra nela. *Hipótese:* o ponto de acesso da ESP32 usa `192.168.4.1` e entrega ao notebook um endereço `192.168.4.x`.
2. No notebook, veja o IP recebido com `ip -4 addr` e inicie o painel só nele:

```bash
.venv/bin/python iniciar_painel.py --host 192.168.4.2 --porta 5000
```

3. A ESP precisa saber esse IP e a porta. *Hipótese:* configuráveis no firmware, ou IP fixo reservado para o notebook. O painel não anuncia o endereço pela rede.
4. Se a ESP não alcançar o notebook, confira o firewall (por exemplo `sudo ufw allow from 192.168.4.0/24 to any port 5000`).

## 3. Abrir a coleta e descobrir os ensaios

Quem abre a coleta em campo é o operador, em **Coleta em campo** no painel. A ESP consulta, ao ligar, ao reconectar e depois de um `404` ou `409`:

```
GET /api/gateways/ESP-01
```

Da resposta, a ESP usa:

- `campanha_ativa` (`null` se não houver coleta) e `campanha_ativa.origem`;
- `ensaios_ativos`: pares `infiltrometro_id` → `ensaio_id` abertos nesta ESP. Pode incluir ensaios antigos, de fora da coleta atual; para restringir a ela, use os `participantes` não encerrados de `GET /api/campanhas/<campanha_id>`.

Sem coleta ativa, a ESP não envia: guarda ou descarta conforme a política a definir. Hoje o servidor reconhece o gateway `ESP-01`; outro ID responde `404` até haver dados dele ou mudança de configuração.

A ESP também pode abrir o ensaio (`POST /api/ensaios`, com `"origem": "equipamento"`). *Decisão pendente:* quem abre.

## 4. Enviar uma medição

```
POST /api/medicoes
Content-Type: application/json
```

| Campo JSON | Tipo | Regra | Coluna no CSV bruto |
|---|---|---|---|
| `gateway_id` | texto (opcional, envie sempre) | o mesmo do ensaio | só no bruto geral |
| `infiltrometro_id` | texto | 1 a 32 letras, números, `-` ou `_` | `infiltrometro_id` |
| `ensaio_id` | texto (UUID) | o devolvido pelo servidor | `ensaio_id` |
| `sequencia` | inteiro ≥ 1 | por ensaio; identifica a leitura | `sequencia` |
| `tempo_ms` | inteiro ≥ 0 | tempo experimental do instrumento | `tempo_ms` |
| `pressao_ar_kpa` | número finito | *unidade e referência a confirmar* | `pressao_ar_kpa` |
| `pressao_coluna_agua_kpa` | número finito | idem | `pressao_coluna_agua_kpa` |
| — | gerado pelo servidor | horário do notebook no recebimento | `recebido_em` |

- Número como texto, booleano, `null`, `NaN` e infinito são recusados. Falha de sensor **não** deve virar um número inventado.
- Não envie `nivel_mm` nem outros campos.
- O servidor não arredonda nem converte; os inteiros das pressões são gravados como decimais (`101` → `101.0`).
- *Recomendação:* `sequencia` e `tempo_ms` cabem em 32 bits sem sinal.

## 5. Respostas e o que fazer

| Resposta | Significado | A ESP deve |
|---|---|---|
| `201` | Gravada em disco | Retirar da fila |
| `200` | Já estava gravada (reenvio idêntico) | Retirar da fila |
| `400`, `413`, `415` | Mensagem malformada | Não reenviar igual; separar e registrar (defeito de programa) |
| `404`, `409` | Ensaio inexistente ou encerrado, vínculo errado ou sequência repetida com outro valor | Separar, consultar a seção 3 e investigar. **Nunca** reenviar a leitura para outro ensaio |
| `500`, `503`, sem resposta | Sem confirmação | Manter na fila e reenviar **a mesma mensagem**, com espera crescente |

Só `201` e `200` autorizam descartar a leitura. Se a resposta se perder depois da gravação, o reenvio recebe `200` e não duplica a linha, mesmo depois de o ensaio ser encerrado ou de o notebook reiniciar.

## 6. Fila, espera e reinício

```
ao medir:            acrescentar à fila (sequencia já atribuída)
enquanto há fila:    enviar a mais antiga
                     201/200         → remover; espera volta ao mínimo
                     400/413/415/404/409 → mover para "separadas"; registrar
                     500/503/nada    → aguardar; espera = min(8 s, 0,5 s × 2^falhas)
```

- Leituras fora de ordem são aceitas enquanto o ensaio está ativo; o servidor informa `sequencias_ausentes`.
- **Fila em RAM se perde se faltar energia.** Para não perder leituras, a ESP precisa guardá-las em memória não volátil. *Pendente.*
- Depois de reiniciar, a ESP só pode continuar o mesmo ensaio se retomar `sequencia` sem reutilizar números com outros valores. Sem isso, encerre e abra outro.
- **Encerramento:** o operador encerra no painel. Leituras ainda na fila receberão `409`; envie o que falta antes de encerrar.

## 7. Exemplo executável (dados simulados)

Em um terminal, um servidor isolado numa pasta temporária (não usa `dados/`):

```bash
.venv/bin/python -c "import tempfile; from werkzeug.serving import run_simple; from armazenamento import EnsaiosCSV; from infiltro.main import create_app; d = EnsaiosCSV(tempfile.mkdtemp()); print(d.pasta); run_simple('127.0.0.1', 5055, create_app(lambda: d), threaded=True)"
```

Em outro terminal (os IDs vêm do servidor):

<!-- verificar -->
```bash
BASE=${BASE:-http://127.0.0.1:5055}
json() { python3 -c "import json,sys; print(json.load(sys.stdin)$1)"; }

# Abrir um ensaio simulado e descobrir o ensaio ativo
curl -s -X POST $BASE/api/ensaios -H 'Content-Type: application/json' \
  -d '{"infiltrometro_id":"INF-03","gateway_id":"ESP-01","origem":"simulado"}' > /dev/null
ENSAIO=$(curl -s $BASE/api/gateways/ESP-01 | json "['ensaios_ativos'][0]['ensaio_id']")
CAMPANHA=$(curl -s $BASE/api/gateways/ESP-01 | json "['campanha_ativa']['campanha_id']")

LEITURA="{\"gateway_id\":\"ESP-01\",\"infiltrometro_id\":\"INF-03\",\"ensaio_id\":\"$ENSAIO\",\"sequencia\":125,\"tempo_ms\":125000,\"pressao_ar_kpa\":101.325,\"pressao_coluna_agua_kpa\":0.985}"
enviar() { curl -s -o /dev/null -w '%{http_code}\n' -X POST $BASE/api/medicoes -H 'Content-Type: application/json' -d "$1"; }

enviar "$LEITURA"                                   # 201: gravada
enviar "$LEITURA"                                   # 200: duplicada
enviar "${LEITURA/101.325/99.9}"                    # 409: mesma sequência, outro valor

# Conferir: individual bruto e simplificado, geral bruto e simplificado
curl -s "$BASE/api/ensaios/$ENSAIO/csv?formato=bruto"
curl -s "$BASE/api/ensaios/$ENSAIO/csv"
curl -s "$BASE/api/campanhas/$CAMPANHA/csv?formato=bruto"
curl -s "$BASE/api/campanhas/$CAMPANHA/csv"
```

## 8. Conferir o resultado

- Cada par (`ensaio_id`, `sequencia`) aparece **uma vez** no bruto geral e no bruto individual, com o mesmo texto.
- Os simplificados trazem `tempo_ms` e as duas pressões (o geral, também `infiltrometro_id`), em ordem de tempo.
- Arquivos: UTF-8 com BOM, separador `;`, ponto decimal.

## 9. Ensaiar sem hardware

O simulador tem um modo que se comporta como a ESP (fila, reenvio, falhas repetíveis pela semente) e grava um registro para comparar com os CSVs.

```bash
.venv/bin/python simulador.py --url http://127.0.0.1:5055 --emular-esp --total 5 --quantidade 30 --intervalo 1 --seed 7 --registro registro_normal.jsonl
```

```bash
.venv/bin/python simulador.py --url http://127.0.0.1:5055 --emular-esp --total 5 --quantidade 30 --intervalo 1 --seed 7 --falhas duplicada,atraso,desordem,invalida,perda_resposta,queda --registro registro_falhas.jsonl
```

Com `--descobrir`, ele envia só aos participantes da coleta **simulada** ativa, já abertos pela API, e não os encerra; recusa coletas de equipamento. A simulação iniciada pelo botão do painel tem emissor próprio: não use `--descobrir` sobre ela.

Feche os ensaios anteriores (ou reinicie o servidor de teste) antes de repetir: um instrumento só tem um ensaio ativo.

## 10. Pendências antes do primeiro teste físico

| Pendência | Quem decide |
|---|---|
| Unidade e referência das pressões (absoluta ou manométrica) | Hardware e orientação |
| Origem de `tempo_ms` e comportamento no reinício do instrumento | ESP |
| Frequência de amostragem por instrumento | Equipe e orientação |
| Persistência da fila e da `sequencia` na ESP | ESP |
| IDs físicos dos instrumentos e do gateway | Hardware |
| Como a ESP obtém o IP do notebook | ESP e operador |
| Quem abre o ensaio (operador ou ESP) | ESP e operador |

Não verificados: alcance e perdas do LoRa, comportamento do Wi-Fi da ESP sob carga, falta de energia, coleta prolongada (B06) e qualquer grandeza física.
