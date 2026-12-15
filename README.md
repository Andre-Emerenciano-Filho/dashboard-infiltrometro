# 💧 Dashboard de Infiltrômetros — Painel de Ensaios de Infiltração

O **Dashboard de Infiltrômetros** é um painel web em português para acompanhar ensaios de infiltração de água no solo. Um computador (Linux ou Windows) executa um servidor **Flask**, recebe as leituras de cada infiltrômetro por uma API HTTP, grava tudo em **CSV** e serve a página. Os demais computadores da rede acessam o mesmo histórico pelo navegador.

> ⚠️ **Fase atual: dados simulados.** Por enquanto, todas as leituras vêm do simulador em Python, que usa a mesma API prevista para o hardware. Firmware, sensores e a ESP32 entram em uma fase futura. Tudo o que depende do equipamento real está marcado como **a confirmar**.

---

## 📌 Índice
- [Visão Geral](#-visão-geral)
- [Grandezas Medidas e Método](#-grandezas-medidas-e-método)
- [Componentes e Materiais](#-componentes-e-materiais)
- [Identificadores dos Equipamentos](#-identificadores-dos-equipamentos)
- [Estrutura do Repositório](#-estrutura-do-repositório)
- [Estrutura do Código](#-estrutura-do-código)
- [Configuração do Ambiente e Requisitos](#-configuração-do-ambiente-e-requisitos)
- [Uso do Painel](#-uso-do-painel)
- [Protocolo de Comunicação (API v0)](#-protocolo-de-comunicação-api-v0)
- [Reenvios, Duplicatas e Lacunas](#-reenvios-duplicatas-e-lacunas)
- [Procedimento de Testes e Validação](#-procedimento-de-testes-e-validação)
- [Integridade dos Dados e Segurança](#-integridade-dos-dados-e-segurança)
- [Diagnóstico de Falhas (Troubleshooting)](#-diagnóstico-de-falhas-troubleshooting)
- [Arquitetura Proposta (em avaliação)](#️-arquitetura-proposta-em-avaliação)
- [Pendências](#-pendências)

---

## 🔍 Visão Geral

O servidor Flask escuta na porta **5000** (configurável). No cenário de campo previsto, **uma única ESP (gateway)** recebe as leituras de todos os infiltrômetros e as repassa ao painel; cada leitura traz o ID do infiltrômetro que a mediu. Ao abrir `http://<endereço-do-servidor>:5000/painel`, o operador pode:

- **Iniciar e encerrar ensaios:** um ensaio e um CSV por infiltrômetro, vinculados ao gateway (`ESP-01`), com escolha de 1 a 4 equipamentos.
- **Acompanhar cada infiltrômetro separadamente:** página própria com indicadores, gráficos, tabela e estado **Online**, **Offline** ou **Sem leituras**, atualizada a cada 3 s sem recarregar.
- **Gravar sem o navegador aberto:** o servidor grava cada leitura válida no CSV antes de confirmar o recebimento. A gravação continua enquanto o Flask estiver rodando.
- **Consultar o histórico e baixar CSV:** ensaios anteriores ficam disponíveis em **Histórico**, com download que abre no Excel.
- **Gerar dados de teste:** o simulador envia leituras pela API, de uma vez ou uma por segundo, em tempo real.

---

## 💧 Grandezas Medidas e Método

Cada leitura carrega dois campos de pressão separados e, opcionalmente, o nível da água:

| Grandeza | Campo | Unidade | Situação |
| :--- | :--- | :---: | :--- |
| Pressão do ar no recipiente | `pressao_ar_kpa` | kPa | Referência (absoluta ou manométrica) **a confirmar** |
| Pressão da coluna d’água | `pressao_coluna_agua_kpa` | kPa | Referência **a confirmar** |
| Nível da água | `nivel_mm` | mm | Legado e opcional; o gateway simulado (`MockGateway`) não o envia. Só a simulação do painel e as funções legadas ainda o geram, até a A12/A13 |
| Tempo decorrido | `tempo_ms` | ms | Relógio do equipamento, desde o início da coleta |

> ⚠️ **O servidor não converte pressão em nível.** A conversão depende da referência de pressão, da instalação e da calibração, que ainda não foram confirmadas.

O painel exibe os gráficos de **nível da água × tempo**, **pressão do ar × tempo** e **pressão da coluna d’água × tempo**. O projeto **não assume** anel simples ou duplo, geometria, carga constante ou variável, nem reposição de água. Volume infiltrado e taxas de infiltração ainda não são calculados: dependem da confirmação do método.

Os dados ficam separados em três camadas:

- **Dados brutos:** CSV do ensaio, só com o que chegou.
- **Metadados do ensaio:** arquivo `.json` (nome, origem, data de criação, versão do contrato e gateway).
- **Resultados calculados:** ainda não existem.

---

## 🧩 Componentes e Materiais

### Hardware

| Componente | Qtd. | Especificação / Observação |
| :--- | :---: | :--- |
| **Computador servidor** | 1 | Notebook Linux (ou Windows) que fica ligado durante o ensaio e hospeda API, painel e CSV |
| **Computadores visitantes** | 0 ou mais | Qualquer dispositivo com navegador na mesma rede |
| **ESP32 (gateway `ESP-01`)** | 1 | Recebe as leituras dos infiltrômetros e as repassa ao servidor. Modelo, firmware e rede Wi-Fi **a confirmar** |
| **Infiltrômetros** | 2 a 4 | `INF-01` a `INF-04`, hoje simulados. Sensores, montagem e calibração **a confirmar** |
| **Sensores de pressão** | a confirmar | Um para o ar no recipiente e outro para a coluna d’água, por infiltrômetro (hipótese) |

### Software

| Item | Versão | Observação |
| :--- | :---: | :--- |
| **Python** | 3.10 ou mais novo | A `.venv` foi testada com 3.12. O `match`/`case` de [selecao.py](selecao.py) exige 3.10+ |
| **Flask** | 3.1.3 | Servidor web e API |
| **requests** | 2.34.2 | Usado pelo simulador para enviar leituras |
| **pytest** | 9.2.0 | Testes automatizados |

A lista completa e fixada está em [requirements.txt](requirements.txt). Os gráficos são desenhados em **SVG próprio** ([web/assets/infiltrometro.js](web/assets/infiltrometro.js)), sem biblioteca externa nem CDN: o painel funciona sem internet depois da instalação.

---

## 🔖 Identificadores dos Equipamentos

| Equipamento | ID | Série simulada (hipótese reversível) |
| :--- | :---: | :--- |
| **Gateway (ESP)** | `ESP-01` | Repassa as leituras de todos os infiltrômetros, intercaladas |
| **Infiltrômetro 1** | `INF-01` | Nível de 100 mm, caindo 0,5 mm por leitura |
| **Infiltrômetro 2** | `INF-02` | Nível de 150 mm, caindo 1,2 mm por leitura |
| **Infiltrômetro 3** | `INF-03` | Nível de 120 mm, caindo 0,8 mm por leitura |
| **Infiltrômetro 4** | `INF-04` | Nível de 180 mm, caindo 1,5 mm por leitura |

- As pressões simuladas são séries lineares independentes, sem relação física com o nível.
- `INF-03` e `INF-04` existem para testar ensaios com mais de dois equipamentos e podem ser removidos sem afetar o resto.
- As séries legadas (com nível) ficam em `SERIES` no [simulador.py](simulador.py). O gateway simulado da A05 usa as pressões de [series.py](infiltro/modules/gateway/series.py): as mesmas de `INF-01` a `INF-04` e séries geradas por semente (`--seed`) para os demais IDs, sem limite de quantidade.
- Um ID válido tem de 1 a 32 letras, números, `-` ou `_`. O registro é automático (ADR-0006): qualquer ID válido passa a existir quando um ensaio é aberto para ele, sem cadastro prévio e sem limite de quantidade. As listas aparecem em ordem natural (`INF-2` antes de `INF-10`). O ID do gateway é só o caminho das leituras e nunca separa dados.

---

## 📂 Estrutura do Repositório

```
dashboard-infiltrometro/
├── README.md
├── requirements.txt               # dependências de execução (fixadas)
├── requirements-dev.txt           # + ferramentas de desenvolvimento (Ruff)
├── pyproject.toml                 # configuração do pytest e do Ruff (sem dependências)
├── .editorconfig
├── Plano_Infiltrometros.xlsx      # acompanhamento por etapas A01–A15 (espelha docs/PLANO_ATIVIDADES.md)
├── app.py                         # fachada compatível: expõe app, dados e simulacoes
├── infiltro/                      # pacote da aplicação (migração incremental)
│   ├── main.py                    # create_app: composition root Flask
│   ├── config.py                  # Settings e configuração do logging
│   ├── core/                      # Measurement, identificadores e exceções (sem Flask)
│   └── modules/
│       ├── distribution/          # GatewayReceiver: validação estrutural dos payloads
│       ├── devices/               # Device, DeviceManager e estado de comunicação (online/offline)
│       ├── gateway/               # MockGateway, transportes, séries simuladas e SimulationRunner
│       └── dashboard/             # rotas (páginas e API v0), erros e simulação do painel
├── armazenamento.py               # CSV, metadados, deduplicação e lacunas
├── selecao.py                     # seleção de equipamentos e gateway (match/case)
├── simulador.py                   # linha de comando do gateway simulado e funções legadas
├── iniciar_painel.py              # abre o servidor local ou em rede
├── preparar.sh                    # Linux: cria a .venv e instala dependências
├── abrir-painel.sh                # Linux: painel só neste PC
├── abrir-painel-rede.sh           # Linux: painel compartilhado na rede
├── testar.sh                      # Linux: roda os testes
├── windows/                       # iniciadores .cmd equivalentes
├── web/
│   ├── index.html
│   ├── templates/                 # painel, página por infiltrômetro e parciais
│   └── assets/                    # CSS, tema escuro e scripts (gráficos SVG)
├── tests/                         # testes automatizados (pytest); tests/infiltro/ para o pacote
├── docs/                          # arquitetura, ADRs, UML, plano e validações
└── dados/                         # gerada em uso; fora do Git
    └── <infiltrometro_id>/
        ├── <ensaio_id>.csv        # dados brutos
        ├── <ensaio_id>.json       # metadados do ensaio
        └── <ensaio_id>.encerrado  # marcador de ensaio encerrado
```

> A pasta `dados/` e a `.venv/` estão no `.gitignore`. Ensaios anteriores ao contrato v0 continuam direto em `dados/`, com o nome em `.nome`, e ainda podem ser consultados e baixados.

---

## 📁 Estrutura do Código

| Arquivo | Responsabilidade |
| :--- | :--- |
| [app.py](app.py) | Fachada de compatibilidade: cria a aplicação com `create_app` e expõe `app`, `dados` (substituível), `simulacoes`, `INFILTROMETROS`, `GATEWAYS` e `LEITURAS_PERMITIDAS` |
| [infiltro/main.py](infiltro/main.py) | `create_app`: monta Flask, registra os blueprints e os tratadores de erro e recebe o armazenamento por injeção |
| [infiltro/config.py](infiltro/config.py) | `Settings` (equipamentos e gateways conhecidos, leituras permitidas, pastas web) e `configure_logging` |
| [infiltro/core/](infiltro/core/) | `Measurement` (medição imutável: três grandezas e metadados), formatos de ID e exceções do domínio. Sem Flask e sem I/O |
| [infiltro/modules/devices/](infiltro/modules/devices/) | `DeviceManager` (registro automático, listas em ordem natural, resumo de infiltrômetros e gateways, falha de leitura isolada por equipamento com `diagnostico` e log), `Device` e `connection_status.compute` (regra online/offline, função pura). Só lê o armazenamento |
| [infiltro/modules/experiment/](infiltro/modules/experiment/) | `ExperimentManager` (abertura de ensaios, uma campanha ativa por gateway, um ensaio ativo por infiltrômetro, encerramento idempotente, tudo sob lock), `Campaign`/`Session`, `JsonCampaignStore` (gravação atômica) e `CsvSessionStore` (adaptador sobre `EnsaiosCSV` até a A08) |
| [infiltro/modules/gateway/](infiltro/modules/gateway/) | `MockGateway` (ESP principal simulada, N infiltrômetros intercalados, falhas determinísticas), `GatewayTransport` com `HttpTransport` e `InProcessTransport`, `SyntheticSeries` e `SimulationRunner` (limite e cancelamento das simulações do painel) |
| [infiltro/modules/distribution/gateway_receiver.py](infiltro/modules/distribution/gateway_receiver.py) | `GatewayReceiver`: validação estrutural centralizada dos payloads de ensaio e de medição |
| [infiltro/modules/dashboard/](infiltro/modules/dashboard/) | `pages.py` (painel, página por infiltrômetro, simulação, controle de ensaios, download de CSV), `api.py` (API v0 `/api/...`), `errors.py` (404/409 e 500 em JSON na API), `simulation.py` (simulação disparada pelo painel) e `runtime.py` (dependências por aplicação) |
| [armazenamento.py](armazenamento.py) | Classe `EnsaiosCSV`: grava CSV com `fsync`, detecta duplicatas e lacunas. Os resumos de infiltrômetros e gateways delegam ao `DeviceManager` |
| [selecao.py](selecao.py) | Seleção da quantidade de equipamentos, do gateway e do modo de envio com `match`/`case` |
| [simulador.py](simulador.py) | Linha de comando do gateway simulado; mantém as funções legadas (`leitura_simulada`, `simular`, `simular_varios`, `simular_gateway`) |
| [iniciar_painel.py](iniciar_painel.py) | Inicia o servidor (`--rede`, `--porta`) e mostra os endereços da máquina |
| [web/templates/](web/templates/) | `painel.jinja`, `infiltrometro.jinja`, `_unidades.jinja`, `_gateways.jinja` e `_selecao.jinja` (seletor de gateway e quantidade, compartilhado pela simulação e pelo controle de ensaios) |
| [web/assets/](web/assets/) | `painel.css`, `tema.js` (modo escuro), `painel.js` e `infiltrometro.js` (gráficos em SVG e atualização via `fetch()`) |

> A organização segue a [arquitetura proposta](docs/architecture.md) (ADR-0001 e ADR-0012). Na A03 a camada HTTP foi movida para `infiltro/`, sem mudança de URL, contrato ou comportamento. Na A04 a validação dos payloads foi centralizada no `GatewayReceiver`, com o modelo `Measurement`. Na A05 o simulador passou a ser uma única ESP simulada (`MockGateway`) com transporte substituível; `simulador.py` ficou como linha de comando e fachada legada. `armazenamento.py` e `selecao.py` continuam na raiz e migram nas próximas etapas.

> ⚠️ **Um servidor por pasta de dados.** Dentro de um único processo Flask, um bloqueio coordena as gravações e encerramentos simultâneos. Dois servidores apontando para a mesma pasta `dados/` não são coordenados entre si.

---

## 🔧 Configuração do Ambiente e Requisitos

### Hospedar no Linux

Escolha um computador que possa ficar ligado enquanto outras pessoas usam o sistema. Abra um terminal na pasta do projeto (a que contém este README).

**1. Primeira instalação** (precisa de internet). Requer Python 3.10 ou mais novo com `venv`. No Ubuntu/Debian, se faltar: `sudo apt install python3 python3-venv`.

```bash
./preparar.sh
```

O script cria a pasta `.venv/`, instala as dependências e termina com **Pronto**.

**2. Abrir o painel compartilhado na rede.** O terminal mostra o link; na página, expanda **Endereço para outros computadores** e envie o link aos participantes.

```bash
./abrir-painel-rede.sh
```

**Para usar apenas neste PC** (porta 5000):

```bash
./abrir-painel.sh
```

- Outra porta: acrescente `--porta`, por exemplo `./abrir-painel-rede.sh --porta 5050`.
- Para parar: **Ctrl+C** no terminal. Se o navegador não abrir sozinho, acesse `http://127.0.0.1:5000/painel`.
- **Firewall:** com o `ufw` ativo, libere a porta para a rede local: `sudo ufw allow 5000/tcp`.
- Se os scripts perderem a permissão de execução (por exemplo, depois de baixar o projeto como .zip), rode `chmod +x *.sh` uma vez.

Os scripts `.sh` equivalem a estes comandos, que também podem ser usados diretamente (Linux ou macOS):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python iniciar_painel.py --rede --porta 5050
```

### Hospedar no Windows

Os iniciadores ficam na pasta [windows/](windows/). Instale o Python 3.12 com o inicializador `py` e extraia a pasta completa do projeto em um local onde você possa gravar arquivos.

| Quando | O que fazer no computador que vai hospedar |
| :--- | :--- |
| Na primeira instalação | Dê dois cliques em **windows\Preparar painel.cmd** e aguarde **Pronto**. A instalação requer internet |
| Para compartilhar | Dê dois cliques em **windows\Abrir painel em rede.cmd**. Na página, expanda **Endereço para outros computadores** e envie o link |
| Para usar apenas neste PC | Dê dois cliques em **windows\Abrir painel.cmd**. O painel abre na porta 5000 |
| Para parar ou mudar de modo | Feche a janela do servidor e abra o iniciador do modo desejado |

No PowerShell, na pasta deste README:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe iniciar_painel.py --rede --porta 5050
```

### Acessar de outro computador

1. Conecte-se à mesma rede do computador que hospeda o painel.
2. Peça o link exibido em **Endereço para outros computadores** e abra o link completo no navegador.
3. Clique em **Histórico** para consultar os ensaios ou em **Gerar dados de teste** para criar uma simulação.

O visitante precisa apenas de um navegador. Se o roteador atribuir outro endereço ao servidor, copie o novo link no painel.

### Mudar de computador

Prepare o ambiente Python novamente na pasta de destino (inclusive de Windows para Linux). Para levar o histórico, pare o servidor e copie a pasta `dados/` inteira; os CSV funcionam igual nos dois sistemas. A `.venv/` pertence a cada máquina: apague-a ao copiar o projeto e rode o preparo de novo.

---

## 💻 Uso do Painel

### Primeiro ensaio com dados simulados

1. Em **Testar com dados simulados**, escolha o **Gateway** (hoje só `ESP-01`), a **Quantidade de equipamentos** (de 1 a 4: `INF-01`, `INF-02`, `INF-03`, `INF-04`, nessa ordem), as **Leituras por equipamento** (5, 10 ou 20) e o **Envio das leituras**. Para usar outros IDs, preencha **Ou informe os IDs** (por exemplo `INF-05, INF-06`), que substitui a quantidade. Clique em **Gerar dados de teste**.
   - **De uma vez:** grava tudo na hora, com 1 s simulado entre leituras. Com 1 equipamento, o painel abre direto o ensaio; com 2 ou mais, volta à lista **Infiltrômetros**.
   - **Uma por segundo, em tempo real:** envia em segundo plano no servidor. Os equipamentos aparecem **Online** enquanto recebem, e o envio continua mesmo com o navegador fechado.
2. A ESP simulada repassa as leituras de todos os escolhidos, intercaladas (uma de cada infiltrômetro por rodada). Cada equipamento ganha o próprio ensaio e CSV; os demais não recebem nada. Com 1 equipamento e cinco leituras, a sequência vai de 1 a 5 e o nível de 100 mm a 98 mm.
3. O ensaio simulado termina encerrado. Em **Histórico**, clique no nome para rever as medições ou em **Baixar CSV**.

### Controle de ensaios (equipamento real)

1. Escolha o **Gateway** (`ESP-01`), a **Quantidade de equipamentos** (de 1 a 4, sempre os primeiros IDs) e preencha **Nome do ensaio**.
2. Clique em **Iniciar ensaio com equipamento**. Cada infiltrômetro escolhido ganha um ensaio vazio e o próprio CSV, vinculados à `ESP-01`. Com 2 ou mais, o painel lista **Ensaios ativos via ESP-01**, com link para cada infiltrômetro.
3. A ESP descobre o `ensaio_id` de cada infiltrômetro em `GET /api/gateways/ESP-01` e envia as leituras com o `infiltrometro_id` de quem mediu.
4. Para terminar, clique em **Encerrar os N ensaios da ESP-01**, ou encerre um ensaio por vez na página dele.

> Um infiltrômetro que já tem ensaio ativo não ganha outro, nem pelo painel nem pela API (resposta `409`, com o `ensaio_id` ativo na mensagem): a ESP não saberia em qual gravar. Encerre o anterior primeiro.
>
> **Campanha.** Os ensaios abertos juntos num gateway formam uma *campanha* (arquivo `dados/_campanha-<id>.json`, sem alterar os CSVs). Um gateway tem uma campanha ativa por vez e ela não mistura dados simulados e de equipamento (`409`). A campanha termina ao encerrar o último ensaio dela ou pelo botão **Encerrar os N ensaios**. Ensaios anteriores à campanha continuam no histórico, sem `campanha_id`. O CSV geral por campanha ainda não existe (A10).

### Página de cada infiltrômetro

A seção **Infiltrômetros** mostra primeiro o cartão do gateway e, abaixo, um cartão por unidade, com estado e ensaio ativo. Clique em um cartão para abrir `/painel/infiltrometros/<id>` (por exemplo, `http://127.0.0.1:5000/painel/infiltrometros/INF-02`). A página mostra só os dados daquele infiltrômetro:

- seletor no topo, para trocar de unidade sem voltar ao início;
- indicadores da última leitura (horário de recebimento, nível, pressões, quantidade de medições);
- lista de ensaios daquele infiltrômetro, para abrir um ensaio anterior;
- gráficos de nível, pressão do ar e pressão da coluna d’água ao longo do tempo;
- tabela de medições do ensaio escolhido e botão **Baixar CSV**.

O botão **Modo escuro** lembra a escolha no navegador. Os dados estão identificados como simulados quando vêm do simulador.

### Estado online e offline

| Elemento | Regra |
| :--- | :--- |
| **Infiltrômetro** | Online enquanto a última leitura válida for recente. Limite = 3 × a mediana dos intervalos entre as últimas leituras, com mínimo de 10 s (30 s quando só houve uma leitura) |
| **Gateway (ESP)** | Online enquanto ao menos um dos infiltrômetros que ele repassa estiver online |
| **Sem leituras** | Equipamento conhecido, mas ainda sem leitura válida |

Os valores são uma hipótese reversível, definida em `FACTOR`, `MINIMUM_S` e `DEFAULT_S` no [connection_status.py](infiltro/modules/devices/connection_status.py) (os nomes antigos `FATOR_LIMITE`, `LIMITE_MINIMO_S` e `LIMITE_PADRAO_S` continuam em `armazenamento.py`). Usa o horário de recebimento no servidor, não o tempo do equipamento. Se as últimas linhas de um ensaio não puderem ser lidas, só aquele infiltrômetro fica offline, com o campo `diagnostico` na API e um aviso no log; os demais não são afetados.

---

## 📡 Protocolo de Comunicação (API v0)

> ⚠️ **Contrato provisório (`v0-provisorio`).** Formato, unidades e frequência definitivos serão alinhados com Anthony antes da coleta física. O dicionário de dados completo, com regras de validação, respostas de erro e compatibilidade, está em [docs/data_contract.md](docs/data_contract.md).

Use o mesmo endereço e porta do painel, sem `/painel`. O simulador usa exatamente estas rotas, as mesmas previstas para a ESP32.

| Método e rota | O que enviar | Resultado esperado |
| :--- | :--- | :--- |
| `GET /` | Sem corpo | `200` com o estado do serviço |
| `POST /api/ensaios` | `{"infiltrometro_id": "INF-01", "nome": "Parcela A", "origem": "simulado", "gateway_id": "ESP-01"}`. `nome` (1 a 80 caracteres), `origem` (`simulado` ou `equipamento`, padrão `equipamento`) e `gateway_id` são opcionais | `201` com `ensaio_id`, `infiltrometro_id`, `gateway_id` e estado `ativo`. Cria o CSV com cabeçalho e o arquivo de metadados |
| `POST /api/medicoes` | JSON da leitura (abaixo) | `201` com `gravada`, depois da sincronização em disco; `200` com `duplicada` para uma retransmissão idêntica |
| `POST /api/ensaios/{ensaio_id}/encerrar` | Sem corpo | `200` com estado `encerrado`. Pode ser repetido |
| `GET /api/infiltrometros` | Sem corpo | `200` com cada infiltrômetro: `online`, `ultima_leitura`, `segundos_desde`, `limite_s`, `ultimo_nivel_mm`, `ensaio_ativo`, quantidade de ensaios e se há dados simulados |
| `GET /api/infiltrometros/{infiltrometro_id}` | Sem corpo | `200` com o mesmo resumo e `lista_ensaios`; `404` se o ID não existe |
| `GET /api/ensaios/{ensaio_id}/medicoes` | Sem corpo | `200` com os metadados do ensaio e `medicoes`, com números já convertidos |
| `GET /api/gateways` | Sem corpo | `200` com cada gateway: `online`, `ultima_leitura`, `segundos_desde`, `infiltrometros`, `infiltrometros_online`, `ensaios_ativos` e se há dados simulados |
| `GET /api/gateways/{gateway_id}` | Sem corpo | `200` com o mesmo resumo; em `ensaios_ativos`, a ESP encontra o `ensaio_id` de cada infiltrômetro. `404` para gateway desconhecido e sem dados |
| `POST /api/gateways/{gateway_id}/encerrar` | Sem corpo | `200` com a lista `encerrados`: encerra de uma vez os ensaios ativos da ESP |

### Formato da leitura

Enviar com o cabeçalho HTTP `Content-Type: application/json`:

```json
{
  "infiltrometro_id": "INF-01",
  "ensaio_id": "f28133ce-0ee8-4ac6-9c16-9961cd150bc0",
  "sequencia": 2,
  "tempo_ms": 1008,
  "pressao_ar_kpa": 101.28,
  "pressao_coluna_agua_kpa": 0.975
}
```

| Campo | Tipo | Unidade e regra |
| :--- | :--- | :--- |
| `infiltrometro_id` | texto | ID fixo do equipamento: 1 a 32 letras, números, `-` ou `_`. Igual ao informado ao iniciar o ensaio |
| `ensaio_id` | texto (UUID) | Valor devolvido por `POST /api/ensaios` |
| `sequencia` | inteiro ≥ 1 | Contador da leitura dentro do ensaio. Detecta retransmissões e lacunas |
| `tempo_ms` | inteiro ≥ 0 | Milissegundos desde o início da coleta, no relógio do equipamento |
| `pressao_ar_kpa` | número finito | Pressão do ar no recipiente, em kPa. Referência **a confirmar** |
| `pressao_coluna_agua_kpa` | número finito | Pressão da coluna d’água, em kPa. Referência **a confirmar** |
| `nivel_mm` | número ≥ 0 ou ausente/`null` | **Legado**, opcional. Aceito e gravado por compatibilidade, mas fora das novas coletas (ver [contrato](docs/data_contract.md#4-nivel_mm-e-compatibilidade-adr-0009)) |
| `gateway_id` | texto ou ausente | Opcional e **provisório**. ID da ESP que repassou a leitura. Se vier, deve ser o gateway do ensaio; senão a leitura é recusada com `409` |

No JSON, use ponto decimal. Campos extras ou faltando são recusados com `400` e uma mensagem do motivo, registrada também no log do servidor. A resposta traz `recebido_em` (horário registrado pelo servidor) e `sequencias_ausentes`, a quantidade de sequências que faltam entre 1 e a maior recebida.

### Arquivo CSV

`dados/<infiltrometro_id>/<ensaio_id>.csv`, com `;` como separador e UTF-8 com BOM, para abrir corretamente no Excel. Colunas: `recebido_em` (data e hora local do servidor, ISO 8601 com fuso), `infiltrometro_id`, `ensaio_id` e os campos da leitura. O `gateway_id` fica no `.json` de metadados, não no CSV. Um download é uma cópia dos dados disponíveis naquele momento.

---

## 🔁 Reenvios, Duplicatas e Lacunas

- **Confirmação só depois de gravar:** o `201` só sai depois que a linha foi gravada e sincronizada em disco.
- **Retransmissão:** a mesma `sequencia` com os mesmos valores devolve `200 duplicada` e não gera nova linha, mesmo após reiniciar o servidor.
- **Conflito:** a mesma `sequencia` com valores diferentes é recusada com `409`.
- **Lacunas:** sequências ausentes são contadas em `sequencias_ausentes`, mas **nunca preenchidas**. O CSV guarda só o que chegou.
- **Envios simultâneos:** um bloqueio no processo Flask coordena gravações e encerramentos, sem misturar ensaios.
- **Simulador:** se faltar a confirmação por falha de conexão ou tempo de espera, tenta enviar **a mesma medição** até três vezes ao todo.

| Resposta ou sintoma | Significado e ação |
| :--- | :--- |
| `200 duplicada` | Os mesmos valores já estão no CSV. O equipamento pode avançar para a próxima leitura |
| `400` | Confira campos, tipos e valores no exemplo JSON |
| `404` | Confira a rota e o `ensaio_id` completo devolvido na abertura |
| `409` | Leia o campo `erro`: ensaio de outro infiltrômetro, gateway diferente do vinculado, infiltrômetro com ensaio ativo, sequência reutilizada com outros valores, ensaio encerrado ou ensaio no formato anterior ao contrato v0 |
| `415` | Envie a medição como `application/json` |
| Conexão recusada | Confira o endereço do servidor. No simulador, `--url` recebe o endereço completo, com a porta e sem `/painel` |

---

## 🧪 Procedimento de Testes e Validação

### Testes automatizados

```bash
./testar.sh
```

Desde a A03, `pytest` também funciona diretamente a partir da raiz (configuração em `pyproject.toml`):

```bash
.venv/bin/pytest -q
```

Para a análise estática, instale as ferramentas de desenvolvimento uma vez e rode o Ruff:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
```

```bash
.venv/bin/ruff check .
```

O Ruff não aponta ocorrências. A antiga B905 de `armazenamento.py` saiu junto com o cálculo de online/offline, movido na A06 para `connection_status.py` com `zip(..., strict=False)`, porque os dois lados têm tamanhos diferentes por construção.

| Arquivo | O que verifica |
| :--- | :--- |
| [tests/test_dia1.py](tests/test_dia1.py) | Servidor no ar e gravação incremental do CSV por ensaio |
| [tests/test_dia2.py](tests/test_dia2.py) | Contrato v0, vínculo infiltrômetro × ensaio, duplicatas concorrentes, lacunas e simulador com duas unidades |
| [tests/test_dia3.py](tests/test_dia3.py) | Simulação pelo painel, download do CSV, tabela e indicadores a partir do CSV e reabertura de ensaio encerrado |
| [tests/test_infiltrometros.py](tests/test_infiltrometros.py) | Página por infiltrômetro, separação dos dados, online/offline e CSV de 2.000 linhas |
| [tests/test_selecao_equipamentos.py](tests/test_selecao_equipamentos.py) | Seleção de 1 a 4 equipamentos com `match`/`case`, envio em tempo real e simulador de linha de comando |
| [tests/test_gateway.py](tests/test_gateway.py) | Gateway único, vínculo gateway × ensaio, controle de ensaios, encerramento em lote e online/offline da ESP |
| [tests/core/test_measurement.py](tests/core/test_measurement.py) | `Measurement` imutável, preservação exata dos valores, invariantes estruturais, ausência de limites científicos e identificadores |
| [tests/distribution/test_gateway_receiver.py](tests/distribution/test_gateway_receiver.py) | Payloads válidos e inválidos (campos, tipos, NaN/inf, IDs, tempo, sequência), `nivel_mm` legado e pedido de ensaio |
| [tests/infiltro/test_api_contract_v0.py](tests/infiltro/test_api_contract_v0.py) | Mensagens de erro v0 preservadas, log das recusas, valores gravados sem transformação, `nivel_mm` legado, duplicata e conflito |
| [tests/devices/](tests/devices/) | Estado online/offline, N = 1, 2, 4, 5 e 50, ordem natural, registro automático, IDs inválidos sem pasta criada, gateway × infiltrômetro independentes, queda e falha de leitura isoladas, configuração com 1 e 10 equipamentos, IDs informados no painel |
| [tests/gateway/](tests/gateway/) | `MockGateway` com N = 1, 2, 4, 5 e 50, intercalação, payload sem `nivel_mm`, relógio controlado, repetibilidade por semente, reenvio, desconexão, atraso, falha de transporte, cancelamento, `SimulationRunner`, integração pela API (em processo e HTTP real, com o mesmo resultado) e linha de comando com 5 equipamentos |
| [tests/experiment/](tests/experiment/) | Campanha com 1, 2, 5 e 12 infiltrômetros, segundo ensaio ativo (`409`), abertura concorrente (um único `201`), encerramento concorrente com abertura, reinício, estado herdado com dois ativos, campanha implícita da API v0, mistura de origens, ensaio legado intacto (hash), pacote tardio e de sessão errada, escrita atômica e ID malicioso |
| [tests/infiltro/test_app_factory.py](tests/infiltro/test_app_factory.py) | `create_app` com armazenamento injetado e apps isolados, erro 500 em JSON na API e HTML nas páginas, fachada `app.py` e ausência de imports circulares |

Resultado atual no Linux (Python 3.12.3, 15/12/2026): **`248 passed`** (os 55 originais, 7 da A03, 74 da A04, 41 da A05, 40 da A06 e 31 da A07).

### Simulador de linha de comando

Com o painel aberto, uma única ESP simulada (`ESP-01`) envia as leituras de todos os infiltrômetros, intercaladas, pela mesma API prevista para o hardware. Os dados são **simulados**: os ensaios ficam marcados com `origem: "simulado"` e as leituras levam só tempo e as duas pressões, sem `nivel_mm`.

```bash
.venv/bin/python simulador.py --url http://127.0.0.1:5000 --quantidade 5
.venv/bin/python simulador.py --total 6 --quantidade 20 --intervalo 0 --passo-ms 1000 --seed 1
```

| Opção | Efeito |
| :--- | :--- |
| `--url` | Endereço do servidor, com porta e sem `/painel` (padrão `http://127.0.0.1:5000`) |
| `--quantidade` | Leituras por infiltrômetro (padrão 5) |
| `--intervalo` | Pausa entre rodadas, em segundos (padrão 1); 0 envia tudo de uma vez |
| `--passo-ms` | Fixa `tempo_ms` em (sequência − 1) × passo, em vez de medir o relógio (geração em lote repetível) |
| `--seed` | Semente das séries dos IDs além de `INF-01` a `INF-04` (padrão 0) |
| `--equipamentos N` | Quantos dos IDs conhecidos participam (1 a 4, sempre os primeiros; padrão `todos`) |
| `--total N` | Gera N infiltrômetros `INF-01`, `INF-02`, … sem limite fixo |
| `--infiltrometros INF-02 INF-07` | Quais participam, qualquer ID válido (as três opções de seleção são exclusivas) |
| `--gateway ESP-01` | ESP que repassa as leituras, intercaladas (padrão) |
| `--sem-gateway` | **Obsoleto.** Modo antigo: cada infiltrômetro envia sozinho, com `nivel_mm`; só aceita `INF-01` a `INF-04` |

Ao terminar, o simulador mostra o ensaio de cada infiltrômetro e a contagem de respostas (`gravada`, `duplicada`). Sem resposta do servidor, a mesma leitura é reenviada até três vezes; o servidor a deduplica. Atraso, desconexão e reenvio podem ser simulados de forma determinística pelo `FaultScenario` do [mock_gateway.py](infiltro/modules/gateway/mock_gateway.py), hoje usado pelos testes.

A simulação em tempo real do painel roda no servidor (`SimulationRunner`): no máximo quatro ao mesmo tempo (a quinta recebe 409) e, ao fechar o servidor com Ctrl+C, as simulações em andamento são canceladas e seus ensaios encerrados.

Se o simulador parar antes do encerramento, abra a página do ensaio e clique em **Encerrar ensaio**.

### Registro metodológico para o artigo

**Objetivo.** Verificar se uma leitura gerada por software pode atravessar a API local e ser recuperada no CSV com seu número de sequência e nível de água. O Dia 1 estabeleceu o armazenamento por ensaio. O Dia 2 acrescentou abertura, recepção, validação, controle de duplicidade, encerramento e simulação.

**Procedimento e resultado (Dias 1 e 2).** No Windows, com Python 3.12, a suíte dos dois dias retornou `5 passed`. No teste ponta a ponta, o simulador enviou cinco mensagens por HTTP, com pausa configurada em zero. Ao reler o CSV, o teste confirmou as sequências de 1 a 5 e os níveis de 100, 99,5, 99, 98,5 e 98 mm, além do marcador de encerramento. Doze requisições concorrentes com a mesma leitura produziram uma linha, uma resposta de criação e onze confirmações de duplicidade. A suíte também verificou dados inválidos, conflito de sequência e rejeição de nova leitura após reabrir um ensaio encerrado.

**Dia 2 da planilha (contrato v0 e duas unidades).** O simulador abre um ensaio para `INF-01` e outro para `INF-02` e envia as leituras em paralelo pela API. Os testes conferem que cada leitura cai no CSV do próprio infiltrômetro, que uma leitura com o par infiltrômetro × ensaio trocado é recusada, que 12 retransmissões simultâneas geram uma linha, que 100 envios intercalados de dois ensaios não se misturam e que uma sequência fora de ordem é gravada sem inventar as ausentes. Resultado no Linux (Python 3.12): `10 passed`.

**Interface do Dia 3.** O Flask monta a tabela e os indicadores a partir das linhas gravadas no CSV do ensaio selecionado. O último nível e o tempo correspondem à última linha em ordem de gravação. O teste de integração cria um ensaio nomeado, envia uma leitura conhecida, verifica os valores na página e reabre o ensaio encerrado a partir dos arquivos.

**Dados de teste do painel.** No modo **De uma vez**, a geração usa um intervalo virtual fixo de um segundo e as séries de cada equipamento. Essas leituras passam pelas rotas `/api` do próprio servidor, com a mesma validação das leituras do hardware, em vez de serem gravadas direto no armazenamento. Tempos e níveis são sintéticos e servem para conferir indicadores, tabela e exportação de CSV.

**Visão por infiltrômetro (Dia 3, itens 3.04, 3.06 e 3.07, e Dia 4, itens 4.02 a 4.06 e 4.08).** Cada infiltrômetro tem uma página própria com seletor, indicadores, lista de ensaios, gráficos e tabela só do ensaio escolhido, atualizados via `fetch()`. Os testes conferem a lista com estado e ensaio ativo, que a página do `INF-02` não mostra leituras do `INF-01`, a escolha de um ensaio anterior, a recusa de um ensaio de outra unidade (`404`), a transição para offline com leituras a cada 20 s (online aos 59 s, offline aos 61 s) e a leitura da cauda de um CSV de 2.000 linhas. No navegador, com o simulador enviando a cada 1 s, a tabela do `INF-02` passou de 8 para 15 leituras sem recarregar, e o estado mudou de Online para Offline cerca de 10 s depois do fim do envio, enquanto o `INF-01`, parado, aparecia Offline. Resultado no Linux (Python 3.12): `16 passed`. Os gráficos usam SVG próprio; Chart.js (4.01) não foi necessário até aqui.

**Quantidade de equipamentos do ensaio (14/12/2026).** O formulário **Testar com dados simulados** ganhou **Quantidade de equipamentos** (1 a 4), **Leituras por equipamento** e **Envio das leituras**. [selecao.py](selecao.py) faz a seleção com `match`/`case`: aceita inteiro, texto com dígitos ou `todos`, recusa `True`/`False`, decimais, vazio e valores fora da faixa, e devolve os primeiros IDs da lista; também converte o modo de envio em intervalo (`agora` = 0 s, `tempo-real` = 1 s). A rota `POST /painel/simular` aceita os campos `equipamentos` e `envio` (sem eles, vale 1 equipamento e envio de uma vez). As rotas `/api` não mudaram. Resultado no Linux (Python 3.12): `43 passed`. No navegador, com 3 equipamentos e envio em tempo real, `INF-01` a `INF-03` ficaram Online e o `INF-04` não recebeu ensaio; cada CSV terminou com 5 leituras, cerca de 1 s entre elas, e o marcador de encerramento.

**Controle de ensaios com uma única ESP (14/12/2026).** O cenário previsto passou a ser uma só ESP recebendo os dados de todos os infiltrômetros. O **Controle de ensaios** ganhou o seletor de quantidade (`_selecao.jinja`) e a escolha do gateway. A rota `POST /painel/ensaios` abre um ensaio por infiltrômetro escolhido, vinculado ao gateway, e recusa com `409` um infiltrômetro com ensaio ativo. O contrato ganhou `gateway_id` opcional e provisório e as rotas `/api/gateways`. O gateway fica nos metadados; o CSV não mudou. Resultado no Linux (Python 3.12): `55 passed`. No navegador, com 3 equipamentos iniciados via `ESP-01` e leituras para 2 deles, a ESP e `INF-01`/`INF-02` apareceram Online, `INF-03` como Sem leituras, e **Encerrar os 3 ensaios da ESP-01** encerrou todos.

**Alcance do resultado.** Esta validação cobre o percurso do dado simulado em um computador. Calibração, precisão do sensor, comportamento da rede Wi-Fi e medições de campo dependem das etapas com equipamento físico. Para tornar as próximas execuções reproduzíveis, registre junto ao CSV original a data, o identificador do ensaio, a versão do código, a origem dos dados, o intervalo configurado, o total de leituras e eventuais interrupções.

---

## 🚨 Integridade dos Dados e Segurança

O painel implementa as seguintes proteções:

- Nenhuma leitura é confirmada antes de gravada e sincronizada em disco.
- Retransmissões não viram nova medição, valores ausentes não são inventados e leituras de outro infiltrômetro, ensaio ou gateway são recusadas.
- Um ensaio encerrado não aceita novas leituras, mesmo após reiniciar o servidor.
- Dados simulados ficam marcados com `origem: simulado` e identificados no painel.

> ⚠️ **Sem login.** Qualquer pessoa com o link pode criar e encerrar ensaios. Use o modo compartilhado (`--rede`) apenas em uma rede de confiança, como a rede local do laboratório ou a rede Wi-Fi de campo da ESP.

**Cópia de segurança:** para preservar o histórico, pare o servidor e copie a pasta `dados/` inteira. Mantenha um único servidor por pasta de dados.

---

## 🩺 Diagnóstico de Falhas (Troubleshooting)

| Sintoma | Causa provável | Ação recomendada |
| :--- | :--- | :--- |
| O painel abre no servidor, mas não no outro PC | Servidor iniciado no modo local, ou visitante usando `127.0.0.1`/`localhost` | Inicie com `./abrir-painel-rede.sh` (ou **windows\Abrir painel em rede.cmd**) e use o link exibido no painel |
| Há mais de um endereço disponível | Computador com mais de um adaptador de rede | Use o IP do adaptador na mesma rede do visitante. No Linux: `hostname -I` ou `ip -4 addr`. No Windows: **Configurações → Rede e Internet → Propriedades** |
| O endereço correto continua inacessível | Firewall, servidor parado ou rede que isola dispositivos | Confira o servidor e libere a porta na rede privada (`sudo ufw allow 5000/tcp`). Em rede administrada, consulte o responsável |
| Aparece texto JSON com o status | Acesso à raiz `/` em vez do painel | Abra o caminho `/painel` no mesmo endereço |
| HTML sem os controles ou página desatualizada | Arquivo aberto direto do disco ou cache do navegador | Acesse pelo link HTTP. Depois de atualizar o projeto, reinicie o servidor e pressione **Ctrl+F5** |
| `./preparar.sh: Permissão negada` | Scripts sem permissão de execução (ex.: projeto baixado como .zip) | Rode `chmod +x *.sh` uma vez |
| Erro de `venv` ao preparar | Pacote `python3-venv` ausente | `sudo apt install python3 python3-venv` |
| Infiltrômetro aparece Offline durante o envio | Intervalo entre leituras maior que o limite calculado | Confira a frequência de envio e, se preciso, ajuste `FATOR_LIMITE`/`LIMITE_MINIMO_S` |
| Leitura recusada com `409` | Vínculo inválido ou ensaio encerrado | Leia o campo `erro` da resposta e veja a tabela em [Reenvios, Duplicatas e Lacunas](#-reenvios-duplicatas-e-lacunas) |

---

## 🏗️ Arquitetura Proposta (em avaliação)

> ⚠️ **Esta seção descreve a arquitetura alvo, implementada por etapas.** A arquitetura foi aprovada em 15/12/2026. Até agora foram executadas a A03 (pacote `infiltro/`, factory, configuração, logging e ferramentas; [relatório](docs/validation/A03_RELATORIO_ESTRUTURA.md)), a A04 (modelo `Measurement`, validação centralizada e [contrato de dados](docs/data_contract.md); [relatório](docs/validation/A04_RELATORIO_CONTRATO.md)), a A05 (gateway simulado único `MockGateway`, N infiltrômetros sem limite fixo e cenários de falha; [relatório](docs/validation/A05_RELATORIO_GATEWAY.md)) a A06 (registro automático de infiltrômetros com `DeviceManager`; [relatório](docs/validation/A06_RELATORIO_DISPOSITIVOS.md)) e a A07 (campanhas e ensaios com `ExperimentManager`; [relatório](docs/validation/A07_RELATORIO_CAMPANHAS.md)). O CSV geral, exportações simplificadas e as demais funcionalidades abaixo **ainda não existem**. O comportamento descrito nas seções anteriores continua sendo o do software em uso.

A auditoria do código atual (atividade A01) e o desenho da arquitetura alvo (atividade A02) estão documentados em `docs/`:

| Documento | Conteúdo | Situação |
|---|---|---|
| [Relatório de auditoria A01](docs/validation/A01_RELATORIO_AUDITORIA.md) | Estado atual, 55 testes aprovados como linha de base, problemas P-01 a P-17 e mapa de regressão R01–R20 | Aprovado (15/12/2026) |
| [Arquitetura proposta](docs/architecture.md) | Monólito modular por funcionalidade, estrutura de diretórios, responsabilidades e dependências dos módulos, fluxos, mapeamentos e estratégia de migração em etapas | Aprovada (15/12/2026); em implementação desde a A03 |
| [Contrato de dados](docs/data_contract.md) | Dicionário de dados v0, validação, respostas de erro, preservação de valores e compatibilidade com `nivel_mm` | Em uso (A04) |
| [Registros de decisão (ADR)](docs/adr/README.md) | 12 decisões: gateway único e fonte simulada, campanhas e ensaios, CSV individual como fonte única com consolidação do CSV geral, formatos de exportação, registro dinâmico de infiltrômetros, um ensaio ativo por infiltrômetro, recuperação de CSV incompleto, compatibilidade com dados legados e `nivel_mm`, erros e logging, fronteira de rede e refatoração incremental | Aprovadas (15/12/2026) |
| [Diagramas UML](docs/uml/README.md) | Casos de uso e sequência em PlantUML (arquitetura alvo) | Aprovados (15/12/2026) |
| [Relatório da A02](docs/validation/A02_RELATORIO_ARQUITETURA.md) | Entregas, critérios de aceite, verificações e limitações da atividade | Aprovado (15/12/2026) |

Em resumo, a proposta:

- mantém a API v0 e as URLs atuais, acrescentando rotas novas apenas de forma aditiva;
- introduz o conceito de **campanha**, que agrupa os ensaios de vários infiltrômetros sem mover nem regravar os CSVs existentes;
- gera o **CSV geral** da campanha sob demanda, a partir dos CSVs individuais, sem dupla gravação;
- oferece exportações simplificadas (`tempo_ms`, `pressao_ar_kpa`, `pressao_coluna_agua_kpa`, e `infiltrometro_id` no geral), preservando o download bruto;
- remove o limite prático de quatro infiltrômetros do painel e do simulador;
- retira `nivel_mm` das novas coletas e visualizações, sem apagar o histórico.

Nomes de colunas, unidades e referências de pressão continuam **provisórios** até a definição do hardware.

---

## 📋 Pendências

A alinhar com Anthony antes da fase com hardware:

- Formato, unidades e frequência definitivos do JSON.
- Referência das pressões (absoluta ou manométrica), instalação e calibração dos sensores, e se o nível será medido ou calculado.
- Método do ensaio (anel simples ou duplo, carga constante ou variável, reposição de água), que define volume infiltrado e taxas.
- Como a ESP recebe o `ensaio_id`, o ID definitivo dela (`ESP-01` é hipótese) e se ela própria pode abrir os ensaios (`POST /api/ensaios` com `gateway_id`, já aceito).
- Rede Wi-Fi de campo criada pela ESP32, com API e painel hospedados no notebook Linux.

A integração com a ESP32 só será declarada pronta depois de verificada no hardware real. O simulador continua disponível para testes.
