# Documentação

```
docs/
├── architecture.md, data_contract.md   # como o sistema é e o que ele grava
├── integracao/                         # guia da ESP32 e contrato do gateway
├── adr/  uml/                          # decisões e diagramas
├── PLANO_*.md, Plano_Infiltrometros.xlsx, SETUP_SKILLS.md
├── validation/                         # relatórios e evidências, por etapa
│   ├── plano-a/  plano-b/  plano-c/  plano-d/
│   └── auditorias/
└── agente/                             # material de trabalho com o agente
```

| Para quê | Documentos |
|---|---|
| Entender o sistema | [Arquitetura](architecture.md), [decisões (ADR)](adr/README.md), [diagramas UML](uml/README.md) |
| Integrar o hardware | [Guia da ESP32](integracao/GUIA_INTEGRACAO_ESP32.md), [contrato de dados](data_contract.md), [contrato de integração](integracao/integration_contract.md) |
| Saber o que foi validado | [Auditoria final](validation/auditorias/AUDITORIA_FINAL.md), [auditoria pós-Plano C](validation/auditorias/AUDITORIA_POS_PLANO_C.md), [Plano D](validation/plano-d/RELATORIO_PLANO_D.md), [pasta de validação](validation/) |
| Planos (histórico) | [A](PLANO_ATIVIDADES.md), [B](PLANO_B_ESTABILIZACAO.md), [C](PLANO_C_FRONTEND.md), [D](PLANO_D_INTEGRACAO_JSON_CSV.md), [planilha](Plano_Infiltrometros.xlsx) |
| Trabalhar com o agente | [Skills](SETUP_SKILLS.md), [versões das skills](agente/skills-lock.md), [modelos de prompt](agente/MODELOS_PROMPTS.md), [implantação](agente/RELATORIO_IMPLANTACAO_AGENTE.md) |

Os relatórios registram o estado de cada data. O estado atual está no [README principal](../README.md).
