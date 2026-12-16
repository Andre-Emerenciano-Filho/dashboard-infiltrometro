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
- [Desempenho Medido](#-desempenho-medido)
- [Integridade dos Dados e Segurança](#-integridade-dos-dados-e-segurança)
- [Diagnóstico de Falhas (Troubleshooting)](#-diagnóstico-de-falhas-troubleshooting)
- [Arquitetura e Documentos](#️-arquitetura-e-documentos)
- [Limitações](#️-limitações)
- [Contribuição, Licença, Referência e Citação](#-contribuição-licença-referência-e-citação)
- [Pendências](#-pendências)

---

## 🔍 Visão Geral

O servidor Flask escuta na porta **5000** (configurável). No cenário de campo previsto, **uma única ESP (gateway)** recebe as leituras de todos os infiltrômetros e as repassa ao painel; cada leitura traz o ID do infiltrômetro que a mediu. Ao abrir `http://<endereço-do-servidor>:5000/painel`, o operador pode:

- **Comparar todos os infiltrômetros:** a **visão geral** mostra, por campanha, o estado de cada um, as duas pressões, o tempo e dois gráficos sobrepostos.
- **Baixar os dados:** CSV individual (tempo e duas pressões), **CSV geral da campanha** (com `infiltrometro_id`) e CSV bruto.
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
| Nível da água | `nivel_mm` | mm | Legado e opcional. Nenhuma simulação o envia; fora das visualizações novas e das exportações simplificadas. Continua aceito pela API v0 e legível no histórico |
| Tempo decorrido | `tempo_ms` | ms | Relógio do equipamento, desde o início da coleta |

> ⚠️ **O servidor não converte pressão em nível.** A conversão depende da referência de pressão, da instalação e da calibração, que ainda não foram confirmadas.

O painel exibe os gráficos de **pressão do ar × tempo** e **pressão da coluna d’água × tempo**. Se um ensaio tiver `nivel_mm` gravado, o valor aparece apenas numa coluna identificada como legada na tabela. O projeto **não assume** anel simples ou duplo, geometria, carga constante ou variável, nem reposição de água. Volume infiltrado e taxas de infiltração ainda não são calculados: dependem da confirmação do método.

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
| **Infiltrômetros** | N | `INF-01`, `INF-02`, …, hoje simulados. Sensores, montagem e calibração **a confirmar** |
| **Sensores de pressão** | a confirmar | Um para o ar no recipiente e outro para a coluna d’água, por infiltrômetro (hipótese) |

### Software

| Item | Versão | Observação |
| :--- | :---: | :--- |
| **Python** | 3.10 ou mais novo | A `.venv` foi testada com 3.12. O `match`/`case` de [selecao.py](selecao.py) exige 3.10+ |
| **Flask** | 3.1.3 | Servidor web e API |
| **requests** | 2.34.2 | Usado pelo simulador para enviar leituras |
| **pytest** | 9.2.0 | Testes automatizados |

A lista completa e fixada está em [requirements.txt](requirements.txt). Os gráficos são desenhados em **SVG próprio** ([web/assets/js/chart.js](web/assets/js/chart.js)), sem biblioteca externa nem CDN: o painel funciona sem internet depois da instalação.

---

## 🔖 Identificadores dos Equipamentos

| Equipamento | ID | Série simulada (hipótese reversível) |
| :--- | :---: | :--- |
| **Gateway (ESP)** | `ESP-01` | Repassa as leituras de todos os infiltrômetros, intercaladas |
| **Infiltrômetro 1** | `INF-01` | 101,30 kPa (ar, −0,02) e 0,980 kPa (água, −0,005) por leitura |
| **Infiltrômetro 2** | `INF-02` | 100,80 kPa (ar, −0,05) e 1,470 kPa (água, −0,012) por leitura |
| **Infiltrômetro 3** | `INF-03` | 101,10 kPa (ar, −0,03) e 1,180 kPa (água, −0,008) por leitura |
| **Infiltrômetro 4** | `INF-04` | 100,50 kPa (ar, −0,04) e 1,760 kPa (água, −0,015) por leitura |

- As pressões simuladas são séries lineares, sem significado físico.
- `INF-03` e `INF-04` existem para testar ensaios com mais de dois equipamentos e podem ser removidos sem afetar o resto.
- O gateway simulado usa as séries de [series.py](infiltro/modules/gateway/series.py): as de `INF-01` a `INF-04` acima e séries geradas por semente (`--seed`) para os demais IDs, sem limite de quantidade.
- Um ID válido tem de 1 a 32 letras, números, `-` ou `_`. O registro é automático (ADR-0006): qualquer ID válido passa a existir quando um ensaio é aberto para ele, sem cadastro prévio e sem limite de quantidade. As listas aparecem em ordem natural (`INF-2` antes de `INF-10`). O ID do gateway é só o caminho das leituras e nunca separa dados.

---

## 📂 Estrutura do Repositório

```
dashboard-infiltrometro/
├── README.md
├── requirements.txt               # dependências de execução (fixadas)
├── requirements-dev.txt           # + ferramentas de desenvolvimento (Ruff, Playwright)
├── tools/load_test.py             # coleta prolongada com falhas provocadas
├── pyproject.toml                 # configuração do pytest e do Ruff (sem dependências)
├── .editorconfig
├── Plano_Infiltrometros.xlsx      # acompanhamento por etapas A01–A15 (espelha docs/PLANO_ATIVIDADES.md)
├── app.py                         # fachada compatível: expõe app, dados e simulacoes
├── infiltro/                      # pacote da aplicação (migração incremental)
│   ├── main.py                    # create_app: composition root Flask
│   ├── config.py                  # Settings e configuração do logging
│   ├── core/                      # Measurement, identificadores e exceções (sem Flask)
│   └── modules/
│       ├── distribution/          # GatewayReceiver (validação) e DataRouter (encaminhamento)
│       ├── experiment/            # campanhas e ensaios
│       ├── storage/               # repositório CSV: locks, gravação durável, recuperação
│       ├── export/                # CSV individual e geral da campanha
│       ├── devices/               # Device, DeviceManager e estado de comunicação (online/offline)
│       ├── gateway/               # MockGateway, transportes, séries simuladas e SimulationRunner
│       └── dashboard/             # rotas (páginas e API v0), erros e simulação do painel
├── armazenamento.py               # fachada em português sobre storage/ (compatibilidade)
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
│   └── assets/                    # CSS, tema escuro e módulos ES em js/ (gráficos SVG)
├── tests/                         # testes automatizados (pytest); tests/infiltro/ para o pacote
├── docs/                          # arquitetura, ADRs, UML, plano e validações
└── dados/                         # gerada em uso; fora do Git
    ├── _campanha-<id>.json        # metadados da campanha
    ├── _logs/painel.log           # log rotativo local
    ├── _recuperacao/<ensaio_id>/  # cópias preservadas antes de recuperar um CSV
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
| [infiltro/modules/experiment/](infiltro/modules/experiment/) | `ExperimentManager` (abertura de ensaios, uma campanha ativa por gateway, um ensaio ativo por infiltrômetro, encerramento idempotente, tudo sob lock), `Campaign`/`Session`, `JsonCampaignStore` (gravação atômica) e `CsvSessionStore` |
| [infiltro/modules/gateway/](infiltro/modules/gateway/) | `MockGateway` (ESP principal simulada, N infiltrômetros intercalados, falhas determinísticas), `GatewayTransport` com `HttpTransport` e `InProcessTransport`, `SyntheticSeries` e `SimulationRunner` (limite e cancelamento das simulações do painel) |
| [infiltro/modules/distribution/](infiltro/modules/distribution/) | `GatewayReceiver` (validação estrutural dos payloads) e `DataRouter` (encaminha a medição ao repositório e acrescenta contexto às recusas) |
| [infiltro/modules/storage/](infiltro/modules/storage/) | `CsvRepository`: um lock por ensaio, gravação com `fsync`, deduplicação e lacunas, snapshot consistente e recuperação de linha final incompleta (`recovery.py`) |
| [infiltro/modules/export/](infiltro/modules/export/) | `CsvExporter`: CSV individual simplificado e CSV geral da campanha, gerados sob demanda dos CSVs individuais |
| [infiltro/modules/dashboard/](infiltro/modules/dashboard/) | `pages.py` (painel, página por infiltrômetro, simulação, controle de ensaios, CSV bruto), `api.py` (rotas `/api/...`), `environments.py` (ambientes real e simulado), `incremental.py` (cursor de chegada), `errors.py` (erros em JSON), `security.py` (limite de corpo, cabeçalhos, recusa de POST de outra origem), `simulation.py` e `runtime.py` |
| [armazenamento.py](armazenamento.py) | `EnsaiosCSV`: fachada em português sobre `CsvRepository`, mantida para o código e os testes anteriores |
| [selecao.py](selecao.py) | Seleção da quantidade de equipamentos, do gateway e do modo de envio com `match`/`case` |
| [simulador.py](simulador.py) | Linha de comando do gateway simulado; mantém as funções legadas (`leitura_simulada`, `simular`, `simular_varios`, `simular_gateway`) |
| [iniciar_painel.py](iniciar_painel.py) | Inicia o servidor (`--host`, `--rede`, `--porta`) |
| [web/templates/](web/templates/) | `painel.jinja`, `infiltrometro.jinja`, `_ambiente.jinja`, `_historico.jinja`, `_defeito.jinja`, `_origem.jinja`, `_unidades.jinja`, `_gateways.jinja` e `_selecao.jinja` (seletor de gateway e quantidade, compartilhado pela simulação e pelo controle de ensaios) |
| [web/assets/](web/assets/) | `painel.css`, `tema.js`, `painel.js` e `infiltrometro.js` (pontos de entrada) e os módulos `js/` (`api`, `series`, `format`, `chart`, `controls`, `overview`, `device-view`) |

> A organização segue a [arquitetura](docs/architecture.md). `armazenamento.py`, `simulador.py`, `selecao.py` e `app.py` continuam na raiz como fachadas e utilitários compatíveis (ADR-0012).

> ⚠️ **Um servidor por pasta de dados.** Dentro de um único processo Flask, há um bloqueio por ensaio para as gravações e outro para abrir e encerrar. Dois servidores apontando para a mesma pasta `dados/` não são coordenados entre si.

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

- **Em campo, escute só na rede da ESP:** `./abrir-painel.sh --host <IP deste computador nessa rede>`. Com `--host`, o painel responde apenas nesse endereço (nem `127.0.0.1` funciona) e o terminal mostra o link. `--rede` escuta em todas as interfaces e não pode ser combinado com `--host`.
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

### Dois ambientes: coleta real e simulação

| | Coleta em campo (`/painel` ou `/painel/real`) | Simulação de ensaio (`/painel/simulado`) |
| :--- | :--- | :--- |
| Identidade | Azul (#175AC9), ícone de equipamento, rótulo **REAL** | Verde (#08794F), ícone de frasco, rótulo **SIMULADO** |
| Ação no topo | **Novo ensaio** (ou **Acompanhar coleta**, se houver coleta ativa) | **Novo ensaio** (ou **Acompanhar simulação**) |
| Dados | Só ensaios de origem `equipamento` | Só ensaios de origem `simulado` |
| Sem fonte ativa | **Aguardando equipamento** | **Simulação parada** |
| Início | **Configuração manual**, recolhida, até a ESP informar quais infiltrômetros estão ligados | Cartões dos infiltrômetros da ESP simulada |

A troca de ambiente não inicia, encerra nem altera coletas. Um link direto para um ensaio abre no ambiente da origem dele; sem origem gravada, a tela fica cinza com **Origem não identificada**. O modo claro ou escuro é escolhido à parte, no botão de contraste do cabeçalho, e vale nas duas telas. O cabeçalho fica fixo no topo, com o ambiente sempre visível; em telas estreitas, os atalhos de seção são ocultados.

> Quando um cliente abre um ensaio pela API sem informar `origem`, o servidor grava `equipamento` e o painel o trata como coleta real.

A tela real ainda **não foi validada com equipamento**: sem a ESP, ela só mostra o estado de espera.

### Tutorial: uma simulação com cinco infiltrômetros

1. Abra **Simulação de ensaio** (`/painel/simulado`). A seção **Novo ensaio** mostra a `ESP-01` simulada e um cartão por infiltrômetro: `INF-01` a `INF-05` online e marcados, `INF-06` offline e bloqueado. A contagem diz **5 selecionados de 6**.

   ![Preparação da simulação, 1280 × 800](docs/validation/evidencias_C09/1280_claro_preparacao.png)

2. Desmarque os que não quiser (ou use **Limpar** e marque um a um). O nome já vem sugerido e pode ser editado. Clique em **Iniciar simulação**: nada precisa ser digitado.
3. O painel abre a **tela da coleta**, com cronômetro, registros gravados, quantos comunicam, a última leitura e um cartão por infiltrômetro (**Recebendo**, **Aguardando primeira leitura**, **Sem comunicação**, **Falha de leitura** ou **Encerrado**). A simulação envia uma leitura por segundo de cada um, no servidor, mesmo com o navegador fechado.

   ![Tela da coleta em 390 × 844, tema escuro](docs/validation/evidencias_C09/390_escuro_coleta.png)

4. Para terminar antes, toque em **Encerrar coleta** e confirme. O diálogo diz o nome, a ESP, quantos ensaios serão encerrados e se a simulação será interrompida; só essa coleta é afetada.
5. Com a coleta encerrada, o topo oferece **Baixar CSV bruto geral**. Abaixo, há o CSV simplificado geral e, por infiltrômetro, o bruto e o simplificado. Toque num cartão para abrir o infiltrômetro; **Baixar CSV bruto** fica no topo dessa página.

Em **Configurações avançadas** escolhem-se as leituras por equipamento (5, 10 ou 20; padrão 20) e o envio (uma por segundo, ou todas de uma vez). O inventário simulado padrão é uma `ESP-01` com cinco infiltrômetros online e um offline. Ele é definido em `Settings.simulated_inventory`; os testes usam, por exemplo, `parse_layout("ESP-01:5:1,ESP-02:3:0")` (ESP, online, offline), sem limite de quantidade. Com mais de uma ESP, escolhe-se antes a ESP; a troca descarta a seleção anterior.

Se um infiltrômetro deixar de estar disponível entre a consulta e o início, o servidor recusa e o aviso aparece ao lado do botão (**Não iniciado. Revise a seleção.**), sem abrir ensaio algum.

### Coleta real (configuração manual)

Enquanto a ESP real não informar presença (pendência do contrato de integração), a tela real mostra **Aguardando equipamento** e mantém o formulário anterior em **Configuração manual**:

1. Escolha o **Gateway** (`ESP-01`), a **Quantidade de equipamentos** ou os IDs, e confira o **Nome do ensaio** (já preenchido).
2. Clique em **Iniciar coleta**. Cada infiltrômetro ganha um ensaio vazio e o próprio CSV, vinculados à `ESP-01`, e o painel abre a tela da coleta.
3. A ESP descobre o `ensaio_id` de cada infiltrômetro em `GET /api/gateways/ESP-01` e envia as leituras com o `infiltrometro_id` de quem mediu.
4. Para terminar, use **Encerrar coleta** na tela da coleta ou na lista **Coletas em andamento**, ou encerre um ensaio por vez na página dele.

> Um infiltrômetro que já tem ensaio ativo não ganha outro, nem pelo painel nem pela API (resposta `409`, com o `ensaio_id` ativo na mensagem): a ESP não saberia em qual gravar. Encerre o anterior primeiro.
>
> **Campanha.** Os ensaios abertos juntos num gateway formam uma *campanha* (a “coleta” no painel; arquivo `dados/_campanha-<id>.json`, sem alterar os CSVs). Um gateway tem uma campanha ativa por vez e ela não mistura dados simulados e de equipamento (`409`). A campanha termina ao encerrar o último ensaio dela ou pelo botão **Encerrar coleta**, que só alcança aquela campanha. Ensaios anteriores à campanha continuam no histórico, sem `campanha_id`.

### Visão geral

No painel de cada ambiente, escolha a **campanha** (a ativa vem selecionada) e use **Abrir a coleta** para a tela dela. A seção mostra uma linha por infiltrômetro (estado, tempo, pressões e número de medições) e os gráficos de pressão do ar e da coluna d’água, em kPa, com todos sobrepostos; cada infiltrômetro tem cor e traço próprios. A visão atualiza sozinha, buscando só as leituras novas; se o servidor não responder, mostra o último estado recebido com um aviso.

### Arquivos para análise

| Arquivo | Onde baixar | Colunas |
| :--- | :--- | :--- |
| Bruto geral (`simulado_campanha_<id>_geral_bruto.csv` ou `real_…`) | **Baixar CSV bruto geral**, na tela da coleta | Todas as colunas gravadas, mais `campanha_id;gateway_id;origem` |
| Geral (`campanha_<id>_geral.csv`) | **CSV geral simplificado** na tela da coleta, ou **Baixar CSV geral** na visão geral | `infiltrometro_id;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` |
| Bruto individual (`<ensaio>.csv`) | **Baixar CSV bruto** na página do infiltrômetro ou na tela da coleta | Todas as colunas gravadas, na ordem de chegada |
| Individual (`<infiltrometro>_<ensaio>_simplificado.csv`) | **Baixar CSV** no histórico ou **CSV simplificado** na página do infiltrômetro | `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` |

Exemplo de CSV geral (dados simulados):

```text
infiltrometro_id;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa
INF-01;0;101.3;0.98
INF-01;1000;101.28;0.975
INF-02;0;100.8;1.47
```

Todos usam UTF-8 com BOM, `;`, ponto decimal e CRLF. Nos simplificados, as linhas são ordenadas por `tempo_ms` e `sequencia`; nos gerais, primeiro por infiltrômetro (ordem natural) e, se o mesmo instrumento tiver mais de um ensaio na campanha, ensaio a ensaio. No bruto geral, dentro de cada ensaio vale a ordem de chegada, e cada linha é igual à do bruto individual (detalhes no [contrato de dados](docs/data_contract.md#6-exportações-adr-0005)). `tempo_ms` é o relógio de cada equipamento, não um relógio comum. Durante a coleta, os gerais saem como **parcial**: são uma foto do instante do pedido.

### Página de cada infiltrômetro

Na tela da coleta, toque no cartão de um infiltrômetro (ou abra `/painel/infiltrometros/<id>`). A página mostra só os dados dele:

- no topo, o ensaio aberto (data, hora e início do `ensaio_id`), **Baixar CSV bruto**, **CSV simplificado** e **← Voltar à coleta**;
- **Nesta coleta**, para passar aos outros infiltrômetros da mesma campanha;
- indicadores da última leitura, a lista de ensaios do infiltrômetro (com data e hora) e os gráficos;
- a tabela com as **50 medições mais recentes**, as mais novas primeiro; **Mostrar 50 anteriores** carrega o restante. O download sempre traz o ensaio inteiro.

O botão de modo escuro (ícone de contraste) lembra a escolha no navegador. Os dados estão identificados como simulados quando vêm do simulador.

### Falhas e recuperação

| Situação | O que fazer |
| :--- | :--- |
| Servidor ou computador reiniciado | Abrir o painel de novo: os ensaios continuam ativos e o reenvio do gateway não duplica |
| Ensaio em **requerem intervenção** | Não editar o arquivo; encerrar o ensaio pela página dele e iniciar outro. Os demais instrumentos continuam. O CSV geral daquela campanha é recusado enquanto houver linha defeituosa; os individuais dos outros continuam |
| Valor **⚠ ilegível** | A leitura está no arquivo, mas não é um número; ela não entra nos gráficos |
| Backup | Parar o servidor e copiar a pasta `dados/` |

As falhas ficam em `dados/_logs/painel.log` (rotativo, até 6 MiB).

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
| `GET /api/gateways/{gateway_id}/disponibilidade` | `?origem=simulado` ou `equipamento` (padrão) | `200` com presença, ocupação e motivo de cada infiltrômetro da ESP. No real, `descoberta: false` e lista vazia até a ESP informar presença |
| `POST /api/gateways/{gateway_id}/encerrar` | Sem corpo | `200` com a lista `encerrados`: encerra de uma vez os ensaios ativos da ESP (mantida para clientes antigos) |
| `GET /api/ensaios/{ensaio_id}/csv` | `?formato=simplificado` (padrão) ou `bruto` | CSV individual; `400` para outro formato, `404` se não existe |
| `GET /api/campanhas` | Sem corpo | `200` com as campanhas, da mais recente para a mais antiga |
| `GET /api/{campanhas,infiltrometros,gateways}?origem=` | `simulado` ou `equipamento` (opcional) | Só os dados dessa origem; em `gateways`, também `estado_coleta`. Outro valor: `400` |
| `GET /api/campanhas/{campanha_id}` | Sem corpo | `200` com o resumo da coleta: participantes, estado de cada um e totais |
| `POST /api/campanhas/{campanha_id}/encerrar` | Sem corpo | `200` com `encerrados` e `ja_encerrada`: encerra só aquela campanha e interrompe a simulação dela |
| `GET /api/campanhas/{campanha_id}/csv` | `?formato=simplificado` (padrão) ou `bruto` | CSV geral da campanha; `400` para outro formato, `404` se não existe |
| `GET /api/campanhas/{campanha_id}/medicoes` | Sem corpo | `200` com as medições de cada infiltrômetro da campanha |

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

`dados/<infiltrometro_id>/<ensaio_id>.csv`, com `;` como separador e UTF-8 com BOM, para abrir corretamente no Excel. Colunas: `recebido_em` (data e hora local do servidor, ISO 8601 com fuso), `infiltrometro_id`, `ensaio_id` e os campos da leitura. O `gateway_id` fica no `.json` de metadados, não no CSV. Um download é um *snapshot*: contém as linhas completas gravadas até o instante do pedido. Os formatos de exportação estão em [Arquivos para análise](#arquivos-para-análise).

---

## 🔁 Reenvios, Duplicatas e Lacunas

- **Confirmação só depois de gravar:** o `201` só sai depois que a linha foi gravada e sincronizada em disco.
- **Retransmissão:** a mesma `sequencia` com os mesmos valores devolve `200 duplicada` e não gera nova linha, mesmo após reiniciar o servidor.
- **Conflito:** a mesma `sequencia` com valores diferentes é recusada com `409`.
- **Lacunas:** sequências ausentes são contadas em `sequencias_ausentes`, mas **nunca preenchidas**. O CSV guarda só o que chegou.
- **Envios simultâneos:** um bloqueio por ensaio coordena gravações e encerramentos, sem misturar ensaios.
- **Falha de gravação:** se o disco falhar, a resposta é `503` e nada é confirmado; reenvie a mesma leitura.
- **Linha final incompleta** (queda de energia no meio de uma gravação): na primeira leitura do arquivo, uma cópia vai para `dados/_recuperacao/`, com um relatório, e só o trecho incompleto é retirado. Como essa leitura nunca foi confirmada, o equipamento a reenvia. Outro tipo de defeito não é alterado: o ensaio passa a recusar gravações (`409`, `ensaio_requer_intervencao`) até alguém examinar o arquivo.
- **Simulador:** se faltar a confirmação por falha de conexão ou tempo de espera, tenta enviar **a mesma medição** até três vezes ao todo.

| Resposta ou sintoma | Significado e ação |
| :--- | :--- |
| `200 duplicada` | Os mesmos valores já estão no CSV. O equipamento pode avançar para a próxima leitura |
| `400` | Confira campos, tipos e valores no exemplo JSON |
| `404` | Confira a rota e o `ensaio_id` completo devolvido na abertura |
| `409` | Leia o campo `erro`: ensaio de outro infiltrômetro, gateway diferente do vinculado, infiltrômetro com ensaio ativo, sequência reutilizada com outros valores, ensaio encerrado ou ensaio no formato anterior ao contrato v0 |
| `403` | `POST` vindo de página de outra origem. Use o painel pelo próprio endereço do servidor |
| `413` | Corpo acima de 64 KiB |
| `415` | Envie a medição como `application/json` |
| `503` | O servidor não conseguiu gravar. Verifique o disco e reenvie a mesma leitura |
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
| [tests/storage/](tests/storage/) | Snapshot, lock, falha de I/O com desfazimento, linha final incompleta, arquivo defeituoso, reinício |
| [tests/export/](tests/export/) | Formatos, ordem, preservação textual dos valores, geral = soma dos individuais, snapshot durante gravação, rotas |
| [tests/dashboard/](tests/dashboard/) | Estado vazio, CSV geral na visão geral, ausência de nível fora do legado, duplicidade herdada, origem, ambientes real e simulado, consulta incremental |
| [tests/browser/](tests/browser/) | Playwright com o Google Chrome instalado e rede externa bloqueada: roteiro dos dois ambientes, formulários, downloads, temas, indisponibilidade, série incremental, valor ilegível |
| [tests/integration/](tests/integration/) | N = 1, 2, 4, 5 e 12 por HTTP real com perda, reenvio e reinício; limite de corpo, cabeçalhos, outra origem, `--host`, Ctrl+C e páginas sem endereço externo |
| [tests/infiltro/test_app_factory.py](tests/infiltro/test_app_factory.py) | `create_app` com armazenamento injetado e apps isolados, erro 500 em JSON na API e HTML nas páginas, fachada `app.py` e ausência de imports circulares |

Último resultado da suíte completa no Linux (Python 3.12.3, 15/12/2026, Plano C): **`389 passed`**, incluindo os testes de navegador, na pasta de trabalho e com a rede isolada (ver [relatório C10](docs/validation/C10_RELATORIO_FINAL.md)):

```bash
unshare -rn sh -c 'ip link set lo up && .venv/bin/python -m pytest -q'
```

As falhas encontradas entre a A08 e a A15 e suas correções estão no [registro de falhas](docs/validation/REGISTRO_FALHAS_A08_A15.md). Os testes de navegador exigem `requirements-dev.txt` e o Google Chrome; sem eles, são pulados.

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
| `--sem-gateway` | **Obsoleto.** Modo antigo: cada infiltrômetro envia sozinho; só aceita `INF-01` a `INF-04` |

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

## ⏱️ Desempenho Medido

Medição de 15/12/2026 em um computador de desenvolvimento (AMD Ryzen 5 5600, ext4), com o app Flask chamado em processo (sem rede), 5 infiltrômetros e dados simulados. Não há meta acordada e isto não mede a rede de campo.

| Operação | 600 leituras por instrumento | 3.600 leituras por instrumento |
| :--- | :---: | :---: |
| `POST /api/medicoes` (mediana / p95) | 1,2 / 1,3 ms | 1,2 / 1,3 ms |
| `GET /api/infiltrometros` | 7 ms | 28 ms |
| `GET /api/campanhas/<id>/medicoes` | 23 ms, 398 KiB | 123 ms, 2,4 MiB |
| `GET /api/campanhas/<id>/csv` | 9 ms, 76 KiB | 49 ms, 469 KiB |

Essa tabela é anterior à B03. Desde então a visão geral pede só o que é novo; medido na mesma máquina e forma, com 3.600 leituras por instrumento:

| Consulta da visão geral | Tempo | Tamanho |
| :--- | :---: | :---: |
| Série completa (antes, a cada 3 s) | 73 ms | 2,4 MiB |
| Fatia inicial de 1.000 por ensaio | 41 ms | 684 KiB |
| Sem novidades | 30 ms | 1 KiB |

**A coleta prolongada com falhas provocadas ainda não foi executada** ([B06](docs/validation/B06_RELATORIO_CARGA.md)): não há evidência de estabilidade em coletas longas.

---

## 🚨 Integridade dos Dados e Segurança

O painel implementa as seguintes proteções:

- Nenhuma leitura é confirmada antes de gravada e sincronizada em disco.
- Retransmissões não viram nova medição, valores ausentes não são inventados e leituras de outro infiltrômetro, ensaio ou gateway são recusadas.
- Um ensaio encerrado não aceita novas leituras, mesmo após reiniciar o servidor.
- Dados simulados ficam marcados com `origem: simulado` e identificados no painel. Ensaios antigos sem origem gravada aparecem como **Origem não identificada**.
- Corpo de requisição limitado a 64 KiB; `POST` enviado por página de outra origem é recusado; respostas com `X-Content-Type-Options`, `Content-Security-Policy` e `Referrer-Policy`.
- O modo de depuração é recusado quando o painel fica exposto na rede.
- Log no terminal, com infiltrômetro, ensaio e sequência nas recusas, sem o corpo completo da leitura.

> ⚠️ **Sem login.** Qualquer pessoa com o link pode criar e encerrar ensaios. Exponha o painel (`--host` ou `--rede`) apenas em uma rede de confiança, como a rede local do laboratório ou a rede Wi-Fi de campo da ESP. A recusa por origem só protege contra páginas de terceiros abertas no navegador; quem alcança o servidor pode usar a API.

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
| Infiltrômetro aparece Offline durante o envio | Intervalo entre leituras maior que o limite calculado | Confira a frequência de envio e, se preciso, ajuste `FACTOR`/`MINIMUM_S` em `connection_status.py` |
| Mudanças do projeto não aparecem, ou o lançador avisa de “versão anterior” | Há um servidor antigo aberto na porta | Encerre-o (**Ctrl+C** na janela dele ou `fuser -k 5000/tcp`) e abra o painel de novo |
| `--host inválido` | O IP não é deste computador | Use um dos IPs listados na mensagem |
| `409` com `ensaio_requer_intervencao` | CSV alterado ou danificado fora do servidor | Pare o servidor, copie `dados/` e examine o arquivo indicado no log |
| **Não iniciado. Revise a seleção.** | Um infiltrômetro marcado ficou ocupado ou offline depois da consulta | Toque em **Atualizar** e confira os cartões; nada foi aberto |
| **⚠ Sem conexão com o servidor** na tela da coleta | Servidor parado ou rede caiu | A coleta não foi encerrada; os números mostrados são os últimos recebidos. Ao voltar a conexão, o aviso some |
| **O CSV geral está bloqueado** | Um ensaio da coleta requer intervenção | Baixe os individuais dos demais e veja a linha [abaixo](#-diagnóstico-de-falhas-troubleshooting) sobre `ensaio_requer_intervencao` |
| Leitura recusada com `409` | Vínculo inválido ou ensaio encerrado | Leia o campo `erro` da resposta e veja a tabela em [Reenvios, Duplicatas e Lacunas](#-reenvios-duplicatas-e-lacunas) |

---

## 🏗️ Arquitetura e Documentos

Monólito modular Flask, organizado por funcionalidade: a fonte (ESP ou `MockGateway`) fala só com a API; a API valida, o `DataRouter` encaminha, o repositório grava um CSV por ensaio; exportações e visões são geradas a partir desses arquivos.

| Documento | Conteúdo |
|---|---|
| [Arquitetura](docs/architecture.md) | Estado implementado, módulos, fluxos e desvios em relação ao desenho |
| [Contrato de dados](docs/data_contract.md) | Campos, validação, erros, arquivos e exportações |
| [Contrato de integração](docs/integration_contract.md) | Proposta ESP principal ↔ notebook e pendências |
| [Registros de decisão](docs/adr/README.md) | 16 ADRs, com a situação de implementação |
| [Diagramas UML](docs/uml/README.md) | Casos de uso e sequência |
| [Plano C](docs/PLANO_C_FRONTEND.md) | Frontend de campo, C01–C10 ([registro](docs/validation/PLANO_C_EXECUCAO.md), [relatório final](docs/validation/C10_RELATORIO_FINAL.md)) |
| [Plano B](docs/PLANO_B_ESTABILIZACAO.md) | Estabilização, B01–B08 |
| [Plano de atividades](docs/PLANO_ATIVIDADES.md) | Plano A (histórico) e F01 |
| [Validação](docs/validation/) | Relatórios por etapa (A01–A15, B01–B08, C01–C10) e evidências |
| [Changelog](CHANGELOG.md) | Mudanças visíveis |

---

## ⚠️ Limitações

- Nada foi validado com hardware: transporte, unidades, referências de pressão, frequência e sincronização são hipóteses.
- Sem login e sem HTTPS.
- Um único processo servidor por pasta de dados.
- A coleta prolongada e o teste de carga não foram executados.
- O servidor lê o CSV inteiro a cada consulta, mesmo enviando só o que é novo (ver [Desempenho Medido](#-desempenho-medido)).
- Windows: os iniciadores foram mantidos, mas esta versão só foi testada em Linux.
- Os ambientes real e simulado foram verificados só com dados simulados e sem a ESP.
- A presença dos infiltrômetros (online, offline) só existe na simulação; no real, a ESP ainda não a informa e o início é pela configuração manual.
- O contrato de integração é uma [proposta](docs/integration_contract.md), ainda não acordada com a equipe de hardware.

---

## 🤝 Contribuição, Licença, Referência e Citação

- **Contribuição:** antes de abrir uma mudança, rode `.venv/bin/pytest -q` e `.venv/bin/ruff check .`, mantenha o contrato v0 e atualize a documentação afetada.
- **Licença:** ainda não definida pelos autores. Sem licença, o código não está liberado para reutilização.
- **Referência instrumental:** infiltrômetro descrito em [bestsoilhydro.net/infiltrometer](https://bestsoilhydro.net/infiltrometer/). Atribuição e licença do material de referência ainda precisam ser confirmadas; nenhum material dele é reproduzido aqui.
- **Citação:** pendente de autores, versão e licença confirmados; não há `CITATION.cff` nem DOI.

---

## 📋 Pendências

A alinhar com Anthony antes da fase com hardware:

- Formato, unidades e frequência definitivos do JSON.
- Referência das pressões (absoluta ou manométrica), instalação e calibração dos sensores, e se o nível será medido ou calculado.
- Método do ensaio (anel simples ou duplo, carga constante ou variável, reposição de água), que define volume infiltrado e taxas.
- Como a ESP recebe o `ensaio_id`, o ID definitivo dela (`ESP-01` é hipótese) e se ela própria pode abrir os ensaios (`POST /api/ensaios` com `gateway_id`, já aceito).
- Rede Wi-Fi de campo criada pela ESP32, com API e painel hospedados no notebook Linux.
- Como a ESP informará quais infiltrômetros estão ligados (presença e confirmação), para os cartões do ambiente real.

A integração com a ESP32 só será declarada pronta depois de verificada no hardware real. O simulador continua disponível para testes.
