# ADR-0001 — Monólito modular organizado por funcionalidade

- **Status:** Aprovada (15/12/2026). Aplicada desde a A03.
- **Relacionados:** ADR-0012; A01 P-08 e P-09; `docs/architecture.md` §3–§5

## Contexto

O código atual tem cerca de 1.000 linhas de Python em quatro módulos planos. As rotas ficam num `app` Flask global e a classe `EnsaiosCSV` acumula sete responsabilidades (A01 §5).

O `CLAUDE.md` pede três coisas:

- monólito modular, organizado por funcionalidade (*package by feature*);
- orientação a objetos, com SOLID, KISS, DRY e YAGNI;
- composition root, com domínio independente do Flask.

O sistema roda num único notebook e não pode depender de banco de dados nem de serviços externos.

## Alternativas

1. **Manter a estrutura plana e só dividir arquivos.** O esforço é mínimo, mas as fronteiras continuam implícitas e o estado continua global.
2. **Monólito modular por funcionalidade:** `core` mais os módulos `gateway`, `devices`, `experiment`, `distribution`, `storage`, `export` e `dashboard`, num único processo.
3. **Camadas clássicas (controllers, services, repositories) sem agrupamento por funcionalidade.** Agrupa por tipo técnico e espalha cada funcionalidade por vários diretórios.
4. **Serviços separados (ingestão × dashboard).** Exige coordenação entre processos sobre os mesmos arquivos, o que o README atual desaconselha ("um servidor por pasta de dados"). Também aumenta a operação em campo.

## Decisão proposta

Adotar a alternativa 2:

- pacote `infiltro/`, com composição em `infiltro.main.create_app(settings)` e dependências injetadas por construtor;
- direção das dependências conforme `architecture.md` §5.1: `core` não depende de ninguém e só `dashboard` conhece o Flask;
- classes só onde há estado ou ciclo de vida;
- funções puras para regras sem estado.

**Interfaces:** só uma interface (`GatewayTransport`) é proposta, porque é a fronteira substituível entre mock e hardware.

## Justificativa

- Atende ao `CLAUDE.md` com o menor número de peças.
- Mantém um processo e um lock coerente sobre os dados, o que preserva as garantias R02 e R03.
- Cada funcionalidade do plano (A05–A13) corresponde a um módulo, o que facilita revisão e teste.

## Consequências

- Mais arquivos, cada um menor e com uma responsabilidade.
- As fachadas da raiz (ADR-0012) existem durante a migração.
- Os testes novos são organizados por funcionalidade (`tests/<modulo>/`).

## Riscos

- **Fragmentação excessiva.** Mitigação: nenhum arquivo é criado sem conteúdo e uso real, e a revisão de cada etapa verifica isso (YAGNI).
- **Dependência circular entre `experiment` e `storage`.** Mitigação: `storage` não importa `experiment`, e um teste de importação por camada roda na A03.

## Testes necessários

- Os 55 testes atuais verdes a cada passo.
- Teste de arquitetura (A03): importar cada módulo isoladamente e verificar que `core` e `storage` não importam o Flask e que não há ciclos.
- Ruff sem novas violações.
