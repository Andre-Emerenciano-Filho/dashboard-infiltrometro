# Registros de decisões arquiteturais (ADR)

Formato: contexto, alternativas, decisão proposta, justificativa, consequências, riscos, testes necessários e status. Os ADRs foram redigidos na A02 e **aprovados pelo responsável em 15/12/2026**, com o ajuste de ordem do CSV geral no ADR-0005; o status de cada um indica a etapa de implementação. Um ADR aprovado só muda por um novo ADR que o substitua.

| ADR | Título | Status | Etapas afetadas |
|---|---|---|---|
| [0001](0001-monolito-modular-por-funcionalidade.md) | Monólito modular organizado por funcionalidade | Aprovada | A03–A13 |
| [0002](0002-gateway-centralizado-e-fonte-simulada.md) | Gateway centralizado e fonte simulada | Aprovada | A05, A09 |
| [0003](0003-campanhas-e-ensaios.md) | Campanhas e ensaios | Aprovada | A07, A10 |
| [0004](0004-fonte-persistente-unica-e-consolidacao.md) | Fonte persistente única e consolidação CSV | Aprovada | A08, A10 |
| [0005](0005-formatos-de-armazenamento-e-exportacao.md) | Formatos de armazenamento e exportação | Aprovada | A04, A10, A11 |
| [0006](0006-registro-dinamico-de-infiltrometros.md) | Registro dinâmico de infiltrômetros | Aprovada | A05, A06 |
| [0007](0007-um-ensaio-ativo-por-infiltrometro.md) | Um ensaio ativo por infiltrômetro | Aprovada | A07 |
| [0008](0008-recuperacao-de-csv-incompleto.md) | Recuperação de arquivos CSV incompletos | Aprovada | A08, A14 |
| [0009](0009-compatibilidade-com-dados-legados.md) | Compatibilidade com dados legados e `nivel_mm` | Aprovada | A04, A08, A13 |
| [0010](0010-tratamento-de-erros-e-logging.md) | Tratamento de erros e logging | Aprovada | A03, A09 |
| [0011](0011-fronteira-de-rede-e-offline.md) | Fronteira de rede e funcionamento offline | Aprovada | A03, A14 |
| [0012](0012-refatoracao-incremental.md) | Estratégia de refatoração incremental | Aprovada | A03–A15 |
| [0013](0013-ambientes-real-e-simulado.md) | Ambientes real e simulado no mesmo frontend | Implementada | B02 |
| [0014](0014-consulta-incremental.md) | Consulta incremental por ordem de chegada | Implementada | B03 |
| [0015](0015-disponibilidade-e-selecao-explicita.md) | Disponibilidade por ESP e seleção explícita | Implementada | C03, C04 |
| [0016](0016-encerramento-por-campanha-e-bruto-geral.md) | Encerramento preso à campanha e CSV bruto geral | Implementada | C05, C06 |
| [0017](0017-emulador-da-esp-e-consolidado-completo.md) | Emulador da ESP e consolidado completo | Implementada | D04, D07 |

Os ADRs 0013 e 0014 registram decisões do Plano B, e os 0015 e 0016 do Plano C, e o 0017 do Plano D; aguardam aprovação do responsável.

Referências comuns: [`../architecture.md`](../architecture.md), [`../validation/A01_RELATORIO_AUDITORIA.md`](../validation/plano-a/A01_RELATORIO_AUDITORIA.md) (problemas P-xx, mapa R01–R20, sondagens Pxx).
