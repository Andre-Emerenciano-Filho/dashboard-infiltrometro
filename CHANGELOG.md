# Changelog

## Não lançado — Repositório só com o necessário (16/12/2026)

- Instruções do agente, planos de atividades e relatórios de validação deixaram de ser versionados.

## Não lançado — Pastas de documentação (16/12/2026)

- `docs/validation/` agrupada por plano e auditorias; guia e contrato de integração em `docs/integracao/`; material do agente em `docs/agente/`. Nenhum arquivo apagado; código e lançadores não mudaram.

## Não lançado — Auditoria final (16/12/2026)

- README revisto; índice em `docs/README.md`; registro metodológico movido para `docs/validation/`; planilha movida para `docs/`.
- Iniciadores do Windows passam a sair com fim de linha CRLF (`.gitattributes`).

## Não lançado — Plano D: do JSON ao CSV (16/12/2026)

### Adicionado
- Modo ESP no simulador (`--emular-esp`, `--descobrir`, `--falhas`, `--taxa`, `--tentativas`, `--registro`), matriz `tools/plano_d_matrix.py` e [guia de integração da ESP32](docs/integracao/GUIA_INTEGRACAO_ESP32.md).

### Corrigido
- Consolidado da campanha não sai mais incompleto em silêncio quando um ensaio some ou fica com metadados ilegíveis (`409`).
- JSON com aninhamento excessivo responde `400`, não `500`; mensagem própria para corpo que não é JSON.
- Transporte HTTP do emissor trata resposta ilegível e outras falhas de rede como “sem confirmação”.

## Não lançado — Manutenção pós-auditoria (16/12/2026)

### Adicionado
- Barra de ações com a quantidade selecionada e o início; escolha das séries nos gráficos; ícone local; aviso de ESP ocupada antes do clique; **Atualizar** em coleta e ensaio encerrados.

### Alterado
- Todo `POST /painel/simular` recusa (`409`) uma ESP com coleta ativa.
- Coletas e ensaios encerrados não são mais consultados periodicamente.

### Corrigido
- Encerrar no instante do início não deixa a simulação enviando; threads terminadas são descartadas; a ocupação é a da ESP escolhida.

### Descontinuado
- `POST /api/gateways/<id>/encerrar` (mesmo corpo, com cabeçalhos `Deprecation`/`Link`).

## Não lançado — Auditoria pós-Plano C (16/12/2026)

### Corrigido
- Dois inícios simultâneos na mesma ESP não caem mais na mesma coleta: o segundo recebe `409`.
- O botão **Encerrar os ensaios antigos** não encerra mais uma coleta aberta depois que a página foi carregada.
- **Voltar** no navegador recarrega a página, em vez de restaurar o botão preso em “Iniciando…”.
- Última leitura e falha da tela da coleta vêm do ensaio de cada participante, e não de outra coleta do mesmo infiltrômetro; o resumo ficou mais rápido (241 ms → 13 ms com 200 ensaios).
- Linha sem tempo legível não derruba a visão da coleta; o CSV simplificado de um arquivo alterado responde `409` em vez de `500`.
- A atualização da lista da ESP mantém o foco e os avisos e não reabilita o botão durante o envio.
- Erro do **Iniciar simulação** num ensaio vazio aparece na própria página; contagens e textos da coleta ativa se atualizam; a legenda deixou de sobrepor a tabela.

### Removido
- Método `ExperimentManager.ensure_can_start` e regras CSS `.plot`/`.eixo`, sem uso.

## Não lançado — Plano C (15/12/2026)

### Adicionado
- C03: cartões com os infiltrômetros da ESP (online, offline ou ocupado), seleção explícita, contagem, troca de ESP e atualização da disponibilidade (`GET /api/gateways/<id>/disponibilidade`). Inventário simulado configurável, sem limite de quatro.
- C04: simulação iniciada com um toque (nome sugerido, 20 leituras em tempo real); erros aparecem junto ao botão.
- C05: tela da coleta (`/painel/campanhas/<id>`) com cronômetro, participantes, totais e aviso de servidor indisponível; encerramento com confirmação, preso à campanha (`POST /api/campanhas/<id>/encerrar`, `GET /api/campanhas/<id>`).
- C06: CSV bruto geral da campanha (`?formato=bruto`), igual à soma dos brutos individuais.
- C07: na página do infiltrômetro, CSV bruto no topo, contexto do ensaio, outros infiltrômetros da mesma coleta e volta à coleta.

### Alterado
- C04: iniciar leva à tela da coleta; a coleta real passa para **Configuração manual**, recolhida, enquanto a ESP não informar presença.
- C06: `GET /api/campanhas/<id>/csv` responde `400` a formato desconhecido (antes ignorava e devolvia o simplificado).
- C08: a página abre com as 50 medições mais recentes, as mais novas primeiro (antes, todas: 128,1 KiB com 1.204 linhas); **Mostrar 50 anteriores** carrega o restante. Gráficos com unidades e cor e traço distintos por infiltrômetro.
- C02: cabeçalho fixo e compacto (marca `proj_infiltro`, ambiente e troca de tema sempre visíveis), cores do Plano C, texto mínimo de 16 px, alvos de toque de 48 px e uma ação principal no topo de cada tela.

## Não lançado — Plano B (15/12/2026)

### Adicionado
- Ambientes separados: coleta real (`/painel`, azul) e simulação (`/painel/simulado`, verde).
- Consulta incremental (`limite`, `desde`) e filtro `?origem=` nas rotas de leitura.
- Aviso de ensaios que requerem intervenção, log rotativo em `dados/_logs/`, teste de carga e testes de navegador.
- Proposta de contrato de integração ESP ↔ notebook.

### Alterado
- Dados simulados deixam de aparecer em `/painel`; simulações da linha de comando não enviam `nivel_mm`.
- O formulário de simulação leva a `/painel/simulado`.

### Corrigido
- Metadados ilegíveis de um ensaio derrubavam o painel inteiro.
- Uma linha defeituosa parava a visão geral de todos os instrumentos; `nan`/`inf` no arquivo geravam JSON inválido.

## Plano A — 15/12/2026

Sem número de versão: autores, licença e versão ainda não foram definidos.

### Adicionado
- Pacote `infiltro/` modular, com `create_app` e a fachada `app.py`.
- Gateway simulado único (`MockGateway`), com N infiltrômetros e falhas determinísticas.
- Campanhas, registro automático de infiltrômetros e um ensaio ativo por equipamento.
- CSV individual simplificado, CSV geral por campanha e rotas `/api/campanhas`.
- Visão geral com todos os infiltrômetros.
- Recuperação de linha final incompleta, resposta `503` em falha de disco.
- `--host`, limite de corpo, cabeçalhos de segurança e recusa de `POST` de outra origem.

### Alterado
- Abrir segundo ensaio ativo para o mesmo infiltrômetro responde `409` (antes, `201`).
- `404` e `409` incluem `codigo`.
- Nível sai das visualizações; continua na tabela como coluna legada quando há dado.
- O botão **Baixar CSV** entrega o formato de três colunas; o completo passou a **CSV bruto**.

### Preservado
- Contrato v0 de ingestão, URLs anteriores, arquivos já gravados e formato anterior ao v0.
