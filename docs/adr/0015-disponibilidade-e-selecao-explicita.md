# ADR-0015 — Disponibilidade por ESP e seleção explícita dos infiltrômetros

- **Status:** implementada (Plano C, C03–C04); aguarda aprovação do responsável.

## Contexto

O início pedia uma quantidade (sempre os primeiros IDs, até 4) ou a digitação dos IDs. O plano exige escolher exatamente os infiltrômetros ligados à ESP, sem limite fixo e sem digitar. A ESP real ainda não informa quais unidades estão ligadas (B07).

## Alternativas

1. Manter quantidade e lista digitada: não mostra quem está ligado e permite iniciar unidade ocupada sem aviso prévio.
2. Descobrir presença pelas leituras recebidas: antes do primeiro ensaio não há leitura, então nada apareceria.
3. Uma fronteira `PresenceSource` por ESP, com uma implementação simulada (inventário configurável) e outra real “sem descoberta”, e a mesma regra de seleção no painel e no servidor.

## Decisão

Alternativa 3. `AvailabilityService` combina presença e ocupação (ensaio ativo em qualquer ESP). O painel marca por padrão os selecionáveis; o servidor revalida no envio e recusa com `409` sem abrir nada. No ambiente real, sem descoberta, o painel não inventa presença e mantém a configuração manual anterior, recolhida.

## Consequências e riscos

- O protocolo real de presença depende do acordo com a equipe da ESP; quando existir, basta outra implementação de `PresenceSource`.
- O formulário antigo (`equipamentos`/`infiltrometros`) continua aceito por compatibilidade.
- A disponibilidade é uma foto; entre a consulta e o envio pode mudar, por isso a revalidação no servidor.

## Testes

`tests/devices/test_availability.py`, `tests/dashboard/test_campaign_flow.py` e os testes `c03`/`c04` de navegador.
