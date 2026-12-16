# Registro de falhas e correções (A08 a A15)

Pedido do responsável em 15/12/2026: anotar cada falha de teste, corrigir e destacar a correção nos relatórios.
As falhas esperadas do TDD (teste escrito antes do código existir) não são listadas.

| Nº | Etapa | Falha observada | Causa | Correção | Verificação |
|---|---|---|---|---|---|
| F1 | A08 | 5 casos de `test_api_contract_v0.py::test_mensagens_de_erro_v0_preservadas` | O campo novo `codigo` (ADR-0010) mudou o corpo do `400`, fixado pelo contrato v0 | `codigo` retirado do `400`; mantido em 404, 409 e 503. Desvio registrado no ADR-0010 | Suíte completa: 265 passed |
