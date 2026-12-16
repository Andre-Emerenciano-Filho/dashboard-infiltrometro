# Changelog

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
