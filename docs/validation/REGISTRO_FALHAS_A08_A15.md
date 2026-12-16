# Registro de falhas e correções (A08 a A15)

Pedido do responsável em 15/12/2026: anotar cada falha de teste, corrigir e destacar a correção nos relatórios.
As falhas esperadas do TDD (teste escrito antes do código existir) não são listadas.

| Nº | Etapa | Falha observada | Causa | Correção | Verificação |
|---|---|---|---|---|---|
| F1 | A08 | 5 casos de `test_api_contract_v0.py::test_mensagens_de_erro_v0_preservadas` | O campo novo `codigo` (ADR-0010) mudou o corpo do `400`, fixado pelo contrato v0 | `codigo` retirado do `400`; mantido em 404, 409 e 503. Desvio registrado no ADR-0010 | Suíte completa: 265 passed |
| F2 | A14 | 5 casos de `test_coleta_sem_navegador…`: `'set' object has no attribute 'get'` | Erro no próprio teste novo: `FaultScenario` recebe um mapeamento por equipamento, não um conjunto de pares | Teste corrigido | 298 passed |
| F3 | A14 | Corpo de 70 KB respondia `400` em vez de `413` | `get_json(silent=True)` engole a exceção de tamanho do Flask | O tamanho é verificado antes da rota (`security.py`) | `test_pacote_invalido_grande_e_cabecalhos` |
| F4 | A14 | Ruff B008 (3 ocorrências) no teste novo | Objeto criado em argumento padrão | Função auxiliar `aplicacao()` | `ruff check .` limpo |
| F5 | A14 | **No navegador**, o formulário do próprio painel era recusado com `403` (os 298 testes passavam) | O cabeçalho novo `Referrer-Policy: no-referrer` faz o navegador enviar `Origin: null`, que a proteção contra outra origem recusa | `Referrer-Policy: same-origin`; o teste passa a conferir o cabeçalho | Formulário reenviado no navegador (abaixo); suíte completa |
| F6 | A14 | Teste de arquivo defeituoso: `GET /api/ensaios/<id>/medicoes` respondia `500` | Conversão numérica de um valor corrompido na resposta JSON | O valor ilegível é devolvido como o texto gravado | `test_ensaio_com_arquivo_defeituoso_continua_consultavel` |
