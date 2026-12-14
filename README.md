# Dashboard de infiltrômetros

Painel em português para registrar o nível da água, acompanhar ensaios e baixar as medições em CSV. Um computador guarda os dados e serve a página. Os demais acessam o mesmo histórico pelo navegador.

## Quero acessar de outro computador

1. Conecte-se à mesma rede do computador que hospeda o painel.
2. Peça à pessoa que iniciou o painel o link exibido em **Endereço para outros computadores**. Abra o link completo no navegador.
3. Clique em **Histórico** para consultar os ensaios existentes ou em **Gerar dados de teste** para criar uma simulação.

O PC visitante precisa apenas de um navegador. Você pode guardar o link nos favoritos. Se o roteador atribuir outro endereço ao servidor, copie o novo link no painel.

## Quero hospedar o painel no Linux

Escolha um computador que possa ficar ligado enquanto outras pessoas usam o sistema. O painel permite criar e encerrar ensaios sem login. Use o modo compartilhado em uma rede de confiança.

Abra um terminal na pasta do projeto (a que contém este README) e rode os comandos abaixo.

**1. Primeira instalação** (precisa de internet). Requer Python 3.10 ou mais novo com `venv`. No Ubuntu/Debian, se faltar: `sudo apt install python3 python3-venv`.

```bash
./preparar.sh
```

O script cria a pasta `.venv/`, instala as dependências de [requirements.txt](requirements.txt) e termina com **Pronto**.

**2. Abrir o painel compartilhado na rede.** O terminal mostra o link; expanda **Endereço para outros computadores** na página e envie o link aos participantes.

```bash
./abrir-painel-rede.sh
```

**Para usar apenas neste PC** (porta 5000):

```bash
./abrir-painel.sh
```

Para outra porta, acrescente `--porta`, por exemplo `./abrir-painel-rede.sh --porta 5050`. Para parar, pressione **Ctrl+C** no terminal. Se o navegador não abrir sozinho, acesse `http://127.0.0.1:5000/painel`.

**Testes automatizados:**

```bash
./testar.sh
```

**Firewall.** Se o Ubuntu estiver com o `ufw` ativo, libere a porta para a rede local antes de compartilhar: `sudo ufw allow 5000/tcp`.

Se os scripts perderem a permissão de execução (por exemplo, depois de baixar o projeto como .zip), rode `chmod +x *.sh` uma vez.

## Quero hospedar o painel no Windows

Os iniciadores do Windows ficam na pasta [windows/](windows/). Instale o Python 3.12 com o inicializador `py` e extraia a pasta completa do projeto em um local onde você possa gravar arquivos.

| Quando | O que fazer no computador que vai hospedar |
|---|---|
| Na primeira instalação | Dê dois cliques em **windows\Preparar painel.cmd** e aguarde a mensagem **Pronto**. A instalação das dependências requer internet. |
| Para compartilhar | Dê dois cliques em **windows\Abrir painel em rede.cmd**. Na página inicial, expanda **Endereço para outros computadores** e envie o link aos participantes. |
| Para usar apenas neste PC | Dê dois cliques em **windows\Abrir painel.cmd**. O painel local abre na porta 5000. |
| Para parar ou mudar de modo | Feche a janela do servidor e abra o iniciador do modo desejado. |

**Ao mudar de computador** (inclusive de Windows para Linux), prepare o ambiente Python novamente na pasta de destino. Para levar o histórico, pare o servidor e copie a pasta `dados/` inteira junto com o projeto; os CSV funcionam igual nos dois sistemas. A pasta `.venv/` pertence à instalação de cada máquina: apague-a ao copiar o projeto e rode o preparo de novo. Mantenha um único servidor para cada pasta de dados.

## Fazer o primeiro ensaio pelo navegador

1. Em **Testar com dados simulados**, escolha o **Gateway** (a ESP que envia os dados, hoje só `ESP-01`), a **Quantidade de equipamentos** que vão realizar o ensaio (de 1 a 4: `INF-01`, `INF-02`, `INF-03`, `INF-04`, nessa ordem), as **Leituras por equipamento** (5, 10 ou 20) e o **Envio das leituras**. Clique em **Gerar dados de teste**.
   - **De uma vez** grava tudo na hora, com 1 s simulado entre leituras. Com 1 equipamento, o painel abre direto o ensaio; com 2 ou mais, volta à lista **Infiltrômetros**.
   - **Uma por segundo, em tempo real** envia em segundo plano no servidor. Os equipamentos escolhidos aparecem **Online** enquanto recebem e o envio continua mesmo se você fechar o navegador, desde que o servidor esteja aberto.
2. Uma única ESP simulada repassa as leituras de todos os escolhidos, intercaladas (uma de cada infiltrômetro por rodada). Cada equipamento escolhido ganha o próprio ensaio e o próprio CSV; os demais não recebem nada. Com 1 equipamento e cinco leituras, confira a sequência de 1 a 5 e o nível que começa em 100 mm e termina em 98 mm. Clique em **Baixar CSV** para salvar uma cópia no computador que você está usando.
3. O ensaio simulado termina encerrado. Em **Histórico**, clique no nome para rever as medições ou em **Baixar CSV** para obter o arquivo novamente.

### Controle de ensaios (equipamento real)

No cenário de campo, **uma única ESP** (o gateway) recebe as leituras de todos os infiltrômetros e as repassa ao painel. Em **Controle de ensaios**:

1. Escolha o **Gateway** (`ESP-01`), a **Quantidade de equipamentos** (de 1 a 4, sempre os primeiros IDs: `INF-01`, `INF-02`…) e preencha **Nome do ensaio**.
2. Clique em **Iniciar ensaio com equipamento**. Cada infiltrômetro escolhido ganha um ensaio vazio e o próprio CSV, todos vinculados à `ESP-01`. Com 1 equipamento, o painel abre o ensaio; com 2 ou mais, volta ao **Controle de ensaios**, que lista **Ensaios ativos via ESP-01** com um link para a página de cada infiltrômetro.
3. A ESP descobre o `ensaio_id` de cada infiltrômetro em `GET /api/gateways/ESP-01` e envia as leituras com o `infiltrometro_id` de quem mediu. Por isso os dados continuam separados por infiltrômetro, mesmo chegando todos pela mesma ESP.
4. Para terminar, clique em **Encerrar os N ensaios da ESP-01**. Também é possível encerrar um ensaio de cada vez na página dele.

Um infiltrômetro que já tem ensaio ativo não ganha outro (resposta `409`): a ESP não saberia em qual gravar. Encerre o anterior primeiro. O download do CSV fica disponível quando há dados. O botão **Modo escuro** lembra a escolha no navegador.

## Ver cada infiltrômetro separadamente

No painel principal, a seção **Infiltrômetros** mostra primeiro o cartão do **gateway** (`ESP-01`), com o estado **Online**, **Offline** ou **Sem leituras** e os infiltrômetros que ele repassa. A ESP fica online enquanto ao menos um desses infiltrômetros estiver online, isto é, enquanto ela entregar leituras válidas dentro do limite. Abaixo vem um cartão por unidade (`INF-01`, `INF-02` e qualquer outro ID que já tenha enviado dados), com o estado **Online**, **Offline** ou **Sem leituras** e o ensaio ativo. Clique em um cartão para abrir a página daquele infiltrômetro (`/painel/infiltrometros/<id>`, por exemplo `http://127.0.0.1:5000/painel/infiltrometros/INF-02`). Ela mostra só os dados dele:

- o seletor no topo, para trocar de infiltrômetro sem voltar ao início;
- os indicadores da última leitura (horário de recebimento, nível, pressão do ar e pressão da coluna d’água, quantidade de medições);
- a lista de ensaios daquele infiltrômetro, para abrir um ensaio anterior;
- os gráficos de nível da água × tempo, pressão do ar × tempo e pressão da coluna d’água × tempo;
- a tabela de medições do ensaio escolhido e o botão **Baixar CSV**.

A página se atualiza sozinha a cada 3 segundos, sem recarregar. Cada unidade é identificada pelo `infiltrometro_id` que chega na leitura. Por isso os dados ficam separados mesmo com uma única ESP repassando as leituras de todos: basta que cada leitura traga o ID do infiltrômetro que a mediu. Os cartões e a página de cada unidade mostram por qual ESP as leituras chegam.

**Online e offline.** Um infiltrômetro fica online enquanto a última leitura válida for recente. O limite acompanha a frequência de envio: 3 vezes a mediana dos intervalos entre as últimas leituras, com mínimo de 10 s (30 s quando só houve uma leitura). É uma hipótese do simulador, ajustável em `FATOR_LIMITE`, `LIMITE_MINIMO_S` e `LIMITE_PADRAO_S` no [armazenamento.py](armazenamento.py).

## Resolver problemas de acesso

| Sintoma | O que conferir |
|---|---|
| O painel abre no servidor, mas não no outro PC | Inicie com `./abrir-painel-rede.sh` (Linux) ou **windows\Abrir painel em rede.cmd** no servidor. No visitante, use o link exibido no painel. `127.0.0.1` e `localhost` apontam para o próprio visitante. |
| Há mais de um endereço disponível | Use o IP do adaptador conectado à mesma rede do visitante. No Linux, confira com `hostname -I` ou `ip -4 addr`. No Windows, em **Configurações → Rede e Internet → Propriedades** da conexão. |
| O endereço correto continua inacessível | Confira se o servidor está ligado, se a rede permite comunicação entre dispositivos e se o firewall permite a porta do servidor na rede privada (no Linux com ufw: `sudo ufw allow 5000/tcp`). Em rede administrada, consulte o responsável pela rede. |
| Aparece texto JSON com o status | Abra o caminho `/painel` no mesmo endereço. |
| O HTML abriu sem os controles ou a página parece desatualizada | Acesse o painel pelo link HTTP. Depois de atualizar o projeto, reinicie o servidor e pressione **Ctrl+F5** no navegador. |

## Arquivos e armazenamento

Os caminhos abaixo começam na pasta em que você extraiu o projeto.

| Caminho | Função |
|---|---|
| [preparar.sh](preparar.sh) | Linux: cria `.venv/` e instala as dependências de [requirements.txt](requirements.txt) |
| [abrir-painel.sh](abrir-painel.sh), [abrir-painel-rede.sh](abrir-painel-rede.sh), [testar.sh](testar.sh) | Linux: abrem o painel local ou em rede e rodam os testes |
| [windows/](windows/) | Iniciadores equivalentes para Windows (`.cmd`) |
| [iniciar_painel.py](iniciar_painel.py) | Abre o servidor local ou compartilhado e identifica os endereços da máquina |
| [app.py](app.py) e [armazenamento.py](armazenamento.py) | Rotas Flask, validação, histórico e gravação |
| [web/templates/](web/templates/) e [web/assets/](web/assets/) | Páginas (`painel.jinja`, `infiltrometro.jinja`, `_unidades.jinja`, `_gateways.jinja` e `_selecao.jinja`, o seletor de gateway e quantidade compartilhado pela simulação e pelo controle de ensaios), estilos, tema e scripts do navegador (`infiltrometro.js` desenha os gráficos em SVG, sem biblioteca externa) |
| [simulador.py](simulador.py) | Simula os infiltrômetros `INF-01` a `INF-04` com uma ESP (`ESP-01`) repassando as leituras de todos pela API |
| [selecao.py](selecao.py) | Seleção da quantidade de equipamentos e do gateway com `match`/`case` (usada pelo painel e pelo simulador) |
| `dados/<infiltrometro_id>/` | Um CSV por infiltrômetro e ensaio (`<ensaio_id>.csv`, dados brutos), os metadados do ensaio em `<ensaio_id>.json` e o marcador `.encerrado`. Ensaios anteriores ao contrato v0 continuam em `dados/` com o nome em `.nome` e podem ser consultados e baixados |
| [tests/](tests/) | Testes automatizados de armazenamento, API, simulador e painel |

O CSV usa ponto e vírgula como separador e UTF-8 com BOM. O histórico usa a data da última gravação do CSV. Um download é uma cópia dos dados disponíveis naquele momento.

## Referência técnica

**No Linux ou macOS**, os scripts `.sh` equivalem aos comandos abaixo, que podem ser usados diretamente:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python iniciar_painel.py --rede --porta 5050
```

Para enviar leituras simuladas a um painel já aberto: `.venv/bin/python simulador.py --url http://127.0.0.1:5000 --quantidade 5`. Sem outra opção, todos os equipamentos simulados participam. Use `--equipamentos 2` para escolher quantos (de 1 a 4, sempre os primeiros IDs) ou `--infiltrometros INF-02 INF-04` para escolher quais. As duas opções não podem ser usadas juntas. Por padrão, uma única ESP (`--gateway ESP-01`) repassa as leituras de todos, intercaladas; `--sem-gateway` volta ao modo antigo, com cada infiltrômetro enviando sozinho e ao mesmo tempo.

**No Windows**, no PowerShell, na pasta deste README:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe iniciar_painel.py --rede --porta 5050
```

### Contrato da API (v0 provisório)

> **Provisório.** Formato, unidades e frequência definitivos serão alinhados com Anthony antes da coleta física. Até lá, os dados vêm só do simulador.

Use o mesmo endereço e porta do painel, removendo `/painel`. O simulador usa exatamente estas rotas, as mesmas previstas para a ESP32.

| Método e rota | O que enviar | Resultado esperado |
|---|---|---|
| `GET /` | Sem corpo | `200` com o estado do serviço |
| `POST /api/ensaios` | `{"infiltrometro_id": "INF-01", "nome": "Parcela A", "origem": "simulado", "gateway_id": "ESP-01"}`. `nome` (1 a 80 caracteres), `origem` (`simulado` ou `equipamento`, padrão `equipamento`) e `gateway_id` são opcionais | `201` com `ensaio_id`, `infiltrometro_id`, `gateway_id` e estado `ativo`. Cria o CSV com cabeçalho e o arquivo de metadados |
| `POST /api/medicoes` | JSON da leitura (abaixo) | `201` com resultado `gravada`, depois da sincronização da escrita em disco; `200` com `duplicada` para uma retransmissão idêntica |
| `POST /api/ensaios/{ensaio_id}/encerrar` | Sem corpo | `200` com estado `encerrado`. Pode ser repetido |
| `GET /api/infiltrometros` | Sem corpo | `200` com a lista de infiltrômetros: `online`, `ultima_leitura`, `segundos_desde`, `limite_s`, `ultimo_nivel_mm`, `ensaio_ativo`, quantidade de ensaios e se há dados simulados |
| `GET /api/infiltrometros/{infiltrometro_id}` | Sem corpo | `200` com o mesmo resumo e `lista_ensaios` daquela unidade; `404` se o ID não existe |
| `GET /api/ensaios/{ensaio_id}/medicoes` | Sem corpo | `200` com os metadados do ensaio e `medicoes`, com números já convertidos |
| `GET /api/gateways` | Sem corpo | `200` com cada gateway (ESP): `online`, `ultima_leitura`, `segundos_desde`, `infiltrometros` que ele repassa, `infiltrometros_online`, `ensaios_ativos` e se há dados simulados |
| `GET /api/gateways/{gateway_id}` | Sem corpo | `200` com o mesmo resumo. Em `ensaios_ativos`, a ESP encontra o `ensaio_id` de cada infiltrômetro (`[{"infiltrometro_id": "INF-01", "ensaio_id": "…", "nome": "…"}]`); `404` para um gateway desconhecido e sem dados |
| `POST /api/gateways/{gateway_id}/encerrar` | Sem corpo | `200` com a lista `encerrados`: encerra de uma vez os ensaios ativos vinculados à ESP |

Exemplo de leitura, com o cabeçalho HTTP `Content-Type: application/json`:

```json
{
  "infiltrometro_id": "INF-01",
  "ensaio_id": "f28133ce-0ee8-4ac6-9c16-9961cd150bc0",
  "sequencia": 2,
  "tempo_ms": 1008,
  "pressao_ar_kpa": 101.28,
  "pressao_coluna_agua_kpa": 0.975,
  "nivel_mm": 99.5
}
```

| Campo | Tipo | Unidade e regra |
|---|---|---|
| `infiltrometro_id` | texto | ID fixo do equipamento: 1 a 32 letras, números, `-` ou `_`. Deve ser o mesmo informado ao iniciar o ensaio |
| `ensaio_id` | texto (UUID) | Valor devolvido por `POST /api/ensaios` |
| `sequencia` | inteiro ≥ 1 | Contador da leitura dentro do ensaio. Detecta retransmissões e lacunas |
| `tempo_ms` | inteiro ≥ 0 | Milissegundos desde o início da coleta, no relógio do equipamento |
| `pressao_ar_kpa` | número finito | Pressão do ar no recipiente, em kPa. Referência (absoluta ou manométrica) a confirmar |
| `pressao_coluna_agua_kpa` | número finito | Pressão da coluna d’água, em kPa. Referência a confirmar |
| `nivel_mm` | número ≥ 0 ou ausente/`null` | Opcional. Nível de água em mm, hoje só gerado pelo simulador. O servidor **não** converte pressão em nível |
| `gateway_id` | texto ou ausente | Opcional e **provisório**. ID da ESP que repassou a leitura (mesmo formato do `infiltrometro_id`). Se vier, deve ser o gateway informado ao iniciar o ensaio; senão a leitura é recusada com `409`. Leituras sem o campo continuam aceitas, como no contrato anterior |

No JSON, use ponto decimal. Campos extras ou faltando são recusados. A resposta de uma leitura traz `recebido_em` e `sequencias_ausentes`, a quantidade de sequências que faltam entre 1 e a maior recebida. Lacunas não são preenchidas: o CSV guarda só o que chegou.

**CSV por infiltrômetro e ensaio** (`dados/<infiltrometro_id>/<ensaio_id>.csv`, `;` como separador, UTF-8 com BOM). Colunas: `recebido_em` (data e hora local do servidor, ISO 8601 com fuso), `infiltrometro_id`, `ensaio_id`, seguidos dos campos da leitura. O arquivo `<ensaio_id>.json` guarda os metadados: nome, origem, data de criação, versão do contrato e `gateway_id` (ou `null`). O gateway é metadado do ensaio, não coluna do CSV: o formato dos dados brutos não mudou. Resultados calculados (volume, taxa de infiltração) ainda não existem; dependem da confirmação do método.

**Hipóteses do simulador.** `INF-01` começa em 100 mm e cai 0,5 mm por leitura; `INF-02` começa em 150 mm e cai 1,2 mm; `INF-03` começa em 120 mm e cai 0,8 mm; `INF-04` começa em 180 mm e cai 1,5 mm. `INF-03` e `INF-04` existem para testar ensaios com mais de dois equipamentos e podem ser removidos sem afetar o resto: o limite do formulário acompanha o total de séries. As pressões são séries lineares independentes, sem relação física com o nível. Esses valores servem só para testar o fluxo e podem ser trocados em `SERIES` no [simulador.py](simulador.py).

### Reenvios e erros

Se faltar uma confirmação por falha de conexão ou tempo de espera, o simulador tenta enviar **a mesma medição** até três vezes ao todo. A sequência permite reconhecer o reenvio mesmo após reiniciar o servidor. Em um único processo Flask, um bloqueio coordena as gravações e o encerramento realizados por requisições simultâneas. Execute uma instância do servidor por pasta de dados.

| Resposta ou sintoma | Significado e ação |
|---|---|
| `200 duplicada` | Os mesmos valores já estão no CSV. O equipamento pode avançar para a próxima leitura |
| `400` | Confira campos, tipos e valores no exemplo JSON |
| `404` | Confira a rota e o `ensaio_id` completo devolvido na abertura |
| `409` | Leia o campo `erro`. Pode indicar ensaio de outro infiltrômetro, leitura de um gateway diferente do vinculado ao ensaio, infiltrômetro que já tem ensaio ativo (no **Controle de ensaios**), sequência reutilizada com outros valores, ensaio encerrado para novas leituras ou ensaio no formato anterior ao contrato v0 |
| `415` | Envie a medição como `application/json` |
| Conexão recusada | Confira o endereço do servidor. No simulador, `--url` recebe o endereço completo, incluindo a porta e sem `/painel` |

Se o simulador de linha de comando parar antes do encerramento, abra a página do ensaio no navegador e clique em **Encerrar ensaio**.

## Registro metodológico para o artigo

**Dados de teste do painel.** No modo **De uma vez**, a geração usa um intervalo virtual fixo de um segundo e as séries de cada equipamento (no `INF-01`, queda de 0,5 mm por leitura a partir de 100 mm). Desde a seleção da quantidade de equipamentos, essas leituras passam pelas rotas `/api` do próprio servidor, com a mesma validação das leituras do hardware, em vez de serem gravadas direto no armazenamento. Esses tempos e níveis são sintéticos e servem para conferir indicadores, tabela e exportação de CSV.

**Interface do Dia 3.** O Flask monta a tabela e os indicadores a partir das linhas gravadas no CSV do ensaio selecionado. O último nível e o tempo correspondem à última linha em ordem de gravação. O teste de integração cria um ensaio nomeado, envia uma leitura conhecida, verifica os valores na página e reabre o ensaio encerrado a partir dos arquivos.

**Dia 2 da planilha (contrato v0 e duas unidades).** O simulador abre um ensaio para `INF-01` e outro para `INF-02` e envia as leituras em paralelo pela API. Os testes conferem que cada leitura cai no CSV do próprio infiltrômetro, que uma leitura com o par infiltrômetro × ensaio trocado é recusada, que 12 retransmissões simultâneas geram uma linha, que 100 envios intercalados de dois ensaios não se misturam e que uma sequência fora de ordem é gravada sem inventar as ausentes. Resultado no Linux (Python 3.12): `10 passed`.

**Visão por infiltrômetro (Dia 3, itens 3.04, 3.06 e 3.07, e Dia 4, itens 4.02 a 4.06 e 4.08).** Cada infiltrômetro tem uma página própria com seletor de unidades, indicadores, lista de ensaios, gráficos e tabela só do ensaio escolhido, atualizados via `fetch()`. Os testes em [tests/test_infiltrometros.py](tests/test_infiltrometros.py) conferem a lista com estado e ensaio ativo, que a página do `INF-02` não mostra leituras do `INF-01`, a escolha de um ensaio anterior, a recusa de um ensaio de outra unidade (`404`), a transição para offline com leituras a cada 20 s (online aos 59 s, offline aos 61 s) e a leitura da cauda de um CSV de 2.000 linhas. No navegador, com o simulador enviando a cada 1 s, a tabela do `INF-02` passou de 8 para 15 leituras sem recarregar, e o estado mudou de Online para Offline cerca de 10 s depois do fim do envio, enquanto o `INF-01`, parado, aparecia Offline. Resultado no Linux (Python 3.12): `16 passed`. Os gráficos usam SVG próprio; Chart.js (4.01) não foi necessário até aqui.

**Objetivo desta etapa.** Verificar se uma leitura gerada por software pode atravessar a API local e ser recuperada no CSV com seu número de sequência e nível de água. O Dia 1 estabeleceu o armazenamento por ensaio. O Dia 2 acrescentou abertura, recepção, validação, controle de duplicidade, encerramento e simulação.

**Procedimento e resultado.** No Windows, com Python 3.12, a suíte dos dois dias retornou `5 passed`. No teste ponta a ponta, o simulador enviou cinco mensagens por HTTP, com pausa configurada em zero para acelerar a execução. Ao reler o CSV, o teste confirmou as sequências de 1 a 5 e os níveis de 100, 99,5, 99, 98,5 e 98 mm, além da presença do marcador de encerramento. Em um teste separado, doze requisições concorrentes com a mesma leitura produziram uma linha, uma resposta de criação e onze confirmações de duplicidade. A suíte também verificou dados inválidos, conflito de sequência e rejeição de nova leitura após reabrir o armazenamento de um ensaio encerrado.

**Alcance do resultado.** Esta validação cobre o percurso do dado simulado em um computador. Calibração, precisão do sensor, comportamento da rede Wi-Fi e medições de campo dependem das etapas com equipamento físico. Para tornar as próximas execuções reproduzíveis, registre junto ao CSV original a data, o identificador do ensaio, a versão do código, a origem dos dados, o intervalo configurado, o total de leituras e eventuais interrupções.

**Quantidade de equipamentos do ensaio (14/12/2026).** O formulário **Testar com dados simulados** ganhou o campo **Quantidade de equipamentos**, de 1 até o total de unidades simuladas (hoje 4), além de **Leituras por equipamento** e **Envio das leituras**. No servidor, [selecao.py](selecao.py) faz a seleção com `match`/`case` (Python 3.10+; a `.venv` usa 3.12): aceita inteiro, texto com dígitos (como vem do formulário) ou `todos`, recusa `True`/`False`, decimais, vazio e valores fora da faixa, e devolve os primeiros IDs da lista. O mesmo módulo converte o modo de envio em intervalo (`agora` = 0 s, `tempo-real` = 1 s). A rota `POST /painel/simular` aceita os novos campos `equipamentos` e `envio`; sem eles, vale 1 equipamento e envio de uma vez, como antes. As rotas `/api` não mudaram. O simulador de linha de comando ganhou `--equipamentos`. Os testes em [tests/test_selecao_equipamentos.py](tests/test_selecao_equipamentos.py) conferem a função de seleção, que o formulário oferece de 1 a 4, que cada quantidade de 1 a 4 grava um CSV por equipamento escolhido e nenhum para os demais, a recusa de escolhas inválidas sem gravar nada, o envio em tempo real em segundo plano e a validação no simulador de linha de comando. Resultado no Linux (Python 3.12): `43 passed`. No navegador, com 3 equipamentos e envio em tempo real, `INF-01` a `INF-03` ficaram Online e o `INF-04` não recebeu ensaio; ao fim, cada CSV tinha 5 leituras com cerca de 1 s entre elas e o marcador de encerramento.

**Controle de ensaios com uma única ESP (14/12/2026).** O cenário previsto passou a ser uma só ESP (gateway) recebendo os dados de todos os infiltrômetros. O **Controle de ensaios** ganhou o mesmo seletor de quantidade da simulação (macro `_selecao.jinja`), mais a escolha do gateway (`ESP-01`, hipótese reversível em `GATEWAYS` no [simulador.py](simulador.py)). A nova rota `POST /painel/ensaios` abre um ensaio por infiltrômetro escolhido, todos vinculados ao gateway, e recusa com `409` um infiltrômetro que já tenha ensaio ativo. O contrato ganhou `gateway_id` **opcional e provisório** em `POST /api/ensaios` e `POST /api/medicoes` (leituras sem o campo continuam aceitas; com o campo, ele precisa bater com o do ensaio) e as rotas `GET /api/gateways`, `GET /api/gateways/{id}` (de onde a ESP tira o `ensaio_id` de cada infiltrômetro) e `POST /api/gateways/{id}/encerrar`. O gateway fica nos metadados (`.json`) do ensaio; o CSV não mudou. O estado da ESP é derivado dos ensaios dela: online se algum infiltrômetro repassado estiver online. A simulação do painel e o simulador de linha de comando passaram a usar uma ESP só, intercalando as leituras (`--sem-gateway` mantém o modo antigo). O painel mostra o cartão da ESP acima dos infiltrômetros, e cada unidade indica por qual ESP chega. Os testes em [tests/test_gateway.py](tests/test_gateway.py) conferem a seleção do gateway, o vínculo gateway × ensaio na API, a separação por infiltrômetro com 1 e 3 equipamentos via ESP, o controle de ensaios com 2 equipamentos (ensaios ativos, recusa de duplicado, leituras intercaladas em CSVs separados, encerramento em lote), a recusa de escolhas inválidas sem gravar, a transição online → offline da ESP e as opções do simulador. Resultado no Linux (Python 3.12): `55 passed`. No navegador, com 3 equipamentos iniciados via `ESP-01` e leituras enviadas para 2 deles, a ESP e `INF-01`/`INF-02` apareceram Online, `INF-03` como Sem leituras, e o botão **Encerrar os 3 ensaios da ESP-01** encerrou todos.

**Pendência.** `gateway_id`, a consulta `GET /api/gateways/{id}` e o ID `ESP-01` são hipóteses: como a ESP recebe o `ensaio_id`, o ID dela e se ela própria pode abrir os ensaios (`POST /api/ensaios` com `gateway_id`, também aceito) precisam ser alinhados com Anthony na fase da ESP32.
