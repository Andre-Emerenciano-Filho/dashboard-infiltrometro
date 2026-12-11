# Dashboard de infiltrômetros

Painel em português para registrar o nível da água, acompanhar ensaios e baixar as medições em CSV. Um computador guarda os dados e serve a página. Os demais acessam o mesmo histórico pelo navegador.

## Quero acessar de outro computador

1. Conecte-se à mesma rede do computador que hospeda o painel.
2. Peça à pessoa que iniciou o painel o link exibido em **Endereço para outros computadores**. Abra o link completo no navegador.
3. Clique em **Histórico** para consultar os ensaios existentes ou em **Gerar dados de teste** para criar uma simulação.

O PC visitante precisa apenas de um navegador. Você pode guardar o link nos favoritos. Se o roteador atribuir outro endereço ao servidor, copie o novo link no painel.

## Quero hospedar o painel no Windows

Escolha um computador que possa ficar ligado enquanto outras pessoas usam o sistema. O painel permite criar e encerrar ensaios sem login. Use o modo compartilhado em uma rede de confiança.

| Quando | O que fazer no computador que vai hospedar |
|---|---|
| Na primeira instalação | Instale o Python 3.12 com o inicializador `py`. Extraia a pasta completa do projeto em um local onde você possa gravar arquivos. Dê dois cliques em **Preparar painel.cmd** e aguarde a mensagem **Pronto**. A instalação das dependências requer internet. |
| Para compartilhar | Dê dois cliques em **Abrir painel em rede.cmd**. O navegador abrirá automaticamente. Na página inicial, expanda **Endereço para outros computadores** e envie o link da rede Wi-Fi ou Ethernet aos participantes. |
| Para usar apenas neste PC | Dê dois cliques em **Abrir painel.cmd**. O painel local abre na porta 5000. |
| Para parar ou mudar de modo | Feche a janela do servidor. Para voltar a usar o painel, abra o iniciador do modo desejado. |

**Ao mudar de computador**, prepare o ambiente Python novamente na pasta de destino. Para levar o histórico, pare o servidor e copie a pasta `dados/` inteira junto com o projeto. A pasta `.venv/` pertence à instalação de cada máquina. Mantenha um único servidor para cada pasta de dados.

## Fazer o primeiro ensaio pelo navegador

1. Em **Testar com dados simulados**, escolha 5, 10 ou 20 leituras. Clique em **Gerar dados de teste**.
2. Com cinco leituras, confira a sequência de 1 a 5 e o nível que começa em 100 mm e termina em 98 mm. Clique em **Baixar CSV** para salvar uma cópia no computador que você está usando.
3. Clique em **Encerrar ensaio**. Em **Histórico**, clique no nome para rever as medições ou em **Baixar CSV** para obter o arquivo novamente.

Para receber dados do equipamento, preencha **Nome do ensaio** e clique em **Iniciar ensaio com equipamento**. A tabela começa vazia. Depois que a primeira leitura chegar pela API, clique em **Atualizar leituras**. O download fica disponível quando há dados. O botão **Modo escuro** lembra a escolha no navegador.

## Resolver problemas de acesso

| Sintoma | O que conferir |
|---|---|
| O painel abre no servidor, mas não no outro PC | Abra **Abrir painel em rede.cmd** no servidor. No visitante, use o link exibido no painel. `127.0.0.1` e `localhost` apontam para o próprio visitante. |
| Há mais de um endereço disponível | Use o IP do adaptador conectado à mesma rede do visitante. No Windows, confira em **Configurações → Rede e Internet → Propriedades** da conexão. |
| O endereço correto continua inacessível | Confira se o servidor está ligado, se a rede permite comunicação entre dispositivos e se o firewall permite a porta do servidor na rede privada. Em rede administrada, consulte o responsável pela rede. |
| Aparece texto JSON com o status | Abra o caminho `/painel` no mesmo endereço. |
| O HTML abriu sem os controles ou a página parece desatualizada | Acesse o painel pelo link HTTP. Depois de atualizar o projeto, reinicie o servidor e pressione **Ctrl+F5** no navegador. |

## Arquivos e armazenamento

Os caminhos abaixo começam na pasta em que você extraiu o projeto.

| Caminho | Função |
|---|---|
| [Preparar painel.cmd](<Preparar painel.cmd>) | Prepara o Python e instala as dependências de [requirements.txt](requirements.txt) |
| [iniciar_painel.py](iniciar_painel.py) | Abre o servidor local ou compartilhado e identifica os endereços da máquina |
| [app.py](app.py) e [armazenamento.py](armazenamento.py) | Rotas Flask, validação, histórico e gravação |
| [web/templates/](web/templates/) e [web/assets/](web/assets/) | Página, estilos, tema e controles do navegador |
| [simulador.py](simulador.py) | Cliente de teste que envia medições por HTTP |
| `dados/` | Um CSV por ensaio, identificado por UUID. O arquivo `.nome` guarda o nome e o marcador `.encerrado` registra o encerramento |
| [tests/](tests/) | Testes automatizados de armazenamento, API, simulador e painel |

O CSV usa ponto e vírgula como separador e UTF-8 com BOM. O histórico usa a data da última gravação do CSV. Um download é uma cópia dos dados disponíveis naquele momento.

## Referência técnica

**No Windows**, abra o PowerShell na pasta que contém este README. Com o ambiente preparado, o primeiro comando executa os testes. O segundo inicia o painel em rede em uma porta alternativa.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

```powershell
.\.venv\Scripts\python.exe iniciar_painel.py --rede --porta 5050
```

**Em Linux ou macOS**, com Python 3.12 e suporte a `venv`, a sequência equivalente para iniciar o servidor é:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python iniciar_painel.py --rede
```

### Contrato da API

Use o mesmo endereço e porta do painel, removendo `/painel`. Substitua `{id}` pelo `ensaio_id` devolvido ao abrir o ensaio.

| Método e rota | O que enviar | Resultado esperado |
|---|---|---|
| `GET /` | Sem corpo | `200` com o estado do serviço |
| `POST /api/ensaios` | Sem corpo ou JSON com `{"nome":"Parcela A"}` (1 a 80 caracteres) | `201` com `ensaio_id` e estado `ativo`. Cria o CSV com cabeçalho |
| `POST /api/ensaios/{id}/medicoes` | JSON da medição | `201` com a sequência e resultado `gravada`, após a sincronização da escrita em disco |
| `POST /api/ensaios/{id}/encerrar` | Sem corpo | `200` com o identificador e estado `encerrado`. Pode ser repetido |

Exemplo do corpo de uma medição, com o cabeçalho HTTP `Content-Type: application/json`:

```json
{"sequencia": 2, "tempo_ms": 1008, "nivel_mm": 99.5}
```

| Campo obrigatório | Unidade e regra |
|---|---|
| `sequencia` | Número inteiro a partir de 1. Identifica a leitura dentro do ensaio |
| `tempo_ms` | Milissegundos desde o início da coleta. Inteiro maior ou igual a zero |
| `nivel_mm` | Nível de água em milímetros. Número finito maior ou igual a zero. No JSON, use ponto decimal |

Cada mensagem contém exatamente esses três campos. A API aceita sequências fora de ordem e preserva a ordem de gravação no CSV. Para uma análise temporal, use `tempo_ms`. As unidades e os campos são escolhas iniciais do projeto e deverão ser conferidos com o firmware antes da coleta física.

### Reenvios e erros

Se faltar uma confirmação por falha de conexão ou tempo de espera, o simulador tenta enviar **a mesma medição** até três vezes ao todo. A sequência permite reconhecer o reenvio mesmo após reiniciar o servidor. Em um único processo Flask, um bloqueio coordena as gravações e o encerramento realizados por requisições simultâneas. Execute uma instância do servidor por pasta de dados.

| Resposta ou sintoma | Significado e ação |
|---|---|
| `200 duplicada` | Os mesmos valores já estão no CSV. O equipamento pode avançar para a próxima leitura |
| `400` | Confira campos, tipos e valores no exemplo JSON |
| `404` | Confira a rota e copie o identificador completo devolvido na abertura |
| `409` | Leia o campo `erro`. Pode indicar sequência reutilizada com outros valores, ensaio encerrado para novas leituras ou CSV com cabeçalho incompatível |
| `415` | Envie a medição como `application/json` |
| Conexão recusada | Confira o endereço do servidor. No simulador, `--url` recebe o endereço completo, incluindo a porta e sem `/painel` |

Se o simulador de linha de comando parar antes do encerramento, abra a página do ensaio no navegador e clique em **Encerrar ensaio**.

## Registro metodológico para o artigo

**Dados de teste do painel.** A geração usa um intervalo virtual fixo de um segundo e uma queda de 0,5 mm por leitura a partir de 100 mm. Esses tempos e níveis são sintéticos e servem para conferir indicadores, tabela e exportação de CSV.

**Interface do Dia 3.** O Flask monta a tabela e os indicadores a partir das linhas gravadas no CSV do ensaio selecionado. O último nível e o tempo correspondem à última linha em ordem de gravação. O teste de integração cria um ensaio nomeado, envia uma leitura conhecida, verifica os valores na página e reabre o ensaio encerrado a partir dos arquivos.

**Objetivo desta etapa.** Verificar se uma leitura gerada por software pode atravessar a API local e ser recuperada no CSV com seu número de sequência e nível de água. O Dia 1 estabeleceu o armazenamento por ensaio. O Dia 2 acrescentou abertura, recepção, validação, controle de duplicidade, encerramento e simulação.

**Procedimento e resultado.** No Windows, com Python 3.12, a suíte dos dois dias retornou `5 passed`. No teste ponta a ponta, o simulador enviou cinco mensagens por HTTP, com pausa configurada em zero para acelerar a execução. Ao reler o CSV, o teste confirmou as sequências de 1 a 5 e os níveis de 100, 99,5, 99, 98,5 e 98 mm, além da presença do marcador de encerramento. Em um teste separado, doze requisições concorrentes com a mesma leitura produziram uma linha, uma resposta de criação e onze confirmações de duplicidade. A suíte também verificou dados inválidos, conflito de sequência e rejeição de nova leitura após reabrir o armazenamento de um ensaio encerrado.

**Alcance do resultado.** Esta validação cobre o percurso do dado simulado em um computador. Calibração, precisão do sensor, comportamento da rede Wi-Fi e medições de campo dependem das etapas com equipamento físico. Para tornar as próximas execuções reproduzíveis, registre junto ao CSV original a data, o identificador do ensaio, a versão do código, a origem dos dados, o intervalo configurado, o total de leituras e eventuais interrupções.
