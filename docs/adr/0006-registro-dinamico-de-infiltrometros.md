# ADR-0006 — Registro dinâmico de infiltrômetros

- **Status:** Aprovada (15/12/2026). Implementada na A06 (15/12/2026), com as ressalvas abaixo.
- **Ressalvas da implementação (A06):**
  - O registro acontece ao abrir qualquer ensaio, como no contrato v0. Na A07 a abertura passou a ser feita pelo `ExperimentManager.start_sessions`, que cria o ensaio e, portanto, registra o infiltrômetro.
  - A classe se chama `DeviceManager` (nome do plano e do roteiro da A06) e cumpre o papel de `DeviceRegistry` descrito acima. A lista configurada continua em `Settings.devices`.
  - O painel aceita IDs explícitos no campo **Ou informe os IDs**, tanto na simulação quanto no controle de ensaios. Na simulação, IDs fora de `INF-01..04` usam `SyntheticSeries`, sem `nivel_mm`.
  - Uma falha ao ler as últimas linhas de um ensaio deixa só aquele infiltrômetro offline, com `diagnostico` e log; metadados `.json` corrompidos continuam sendo tratados na A08 (ADR-0008).
- **Relacionados:** ADR-0002, ADR-0003 e ADR-0007; A01 P-07; plano A05 e A06

## Contexto

A API já aceita qualquer `infiltrometro_id` válido (P06 da A01: 7 IDs). O painel e o simulador, porém, só oferecem os 4 IDs de `SERIES` do simulador (`simulador.py:19-26`), e o painel recusa 5 (P-07). A lista de equipamentos conhecidos vem do mock.

O responsável determinou:

- N dinâmico, sem limite de 4;
- registro automático de IDs válidos, respeitando o vínculo com a campanha.

## Alternativas

1. **Cadastro manual prévio de cada infiltrômetro**, com uma lista persistida. Exige uma etapa a mais em campo, e um ID novo do hardware seria recusado até ser cadastrado.
2. **Registro automático:** um infiltrômetro passa a existir quando um ensaio é aberto para ele numa campanha (pela API ou pelo painel). Os conhecidos são a união dos que têm ensaios em `dados/` com os da configuração.
3. **Aceitar medições de IDs sem ensaio aberto (auto-abertura na primeira medição).** Mudaria o contrato v0, que exige `ensaio_id`. Está fora do escopo até o contrato de hardware.

## Decisão proposta

Adotar a alternativa 2.

- **Formato do ID:** inalterado (`[A-Za-z0-9][A-Za-z0-9_-]{0,31}`), o que garante confinamento de caminho (R07) e impede colisão com `_campanhas/` e `_recuperacao/`.
- **Quando o registro acontece:** em `ExperimentManager.start_session`, dentro de uma campanha (ADR-0003). Não há arquivo de registro separado. A existência é derivada dos metadados dos ensaios, que já são a fonte de verdade.
- **Lista exibida no painel** (`DeviceRegistry`): infiltrômetros com dados, mais os IDs da configuração `Settings.simulated_devices` (padrão `INF-01..INF-04`, por compatibilidade). Os IDs são ordenados de forma natural ("INF-2" antes de "INF-10"; hoje a ordenação é lexicográfica). Não há limite numérico em lugar algum do código.
- **Seleção no painel:**
  - continua escolhendo "quantos" da lista configurada;
  - aceita, além disso, informar IDs explicitamente;
  - o formulário gera as opções de 1 a `len(lista)` (o teste atual já usa `len(INFILTROMETROS)`).
- **Mock:** `SyntheticSeries.for_device(id)` gera uma série determinística para **qualquer** ID, com semente derivada do ID. As séries de `INF-01..04` ficam idênticas às atuais (compatibilidade com `test_dia2`, que confere `SERIES` e `nivel_simulado`).
- **Gateway:** o `gateway_id` segue a mesma regra de formato. A lista de gateways conhecidos vem da configuração (padrão `ESP-01`) mais os gateways que têm ensaios.

## Justificativa

- Elimina o limite sem criar estado novo.
- Um ID novo do hardware funciona assim que o ensaio é aberto.
- O vínculo com a campanha impede gravar fora de uma coleta.

## Consequências

- A visão geral precisa de paginação ou rolagem para N grande (A12).
- A CLI ganha `--infiltrometros` com IDs livres (validados pelo formato) e `--gerar N` (IDs `INF-01..INF-N`).

## Riscos

- **IDs digitados errado criarem "instrumentos fantasmas".** Mitigação: o painel mostra o ID e a origem, e encerrar ou ocultar não apaga dados. Uma política adicional (lista de permitidos) só será considerada se o hardware exigir.
- **Desempenho com N grande.** Mitigação: cache de resumo (ADR-0004) e teste com N = 50 (A05, A06).

## Testes necessários

- N = 1, 2, 4, 5, 50 sem alterar código.
- ID inválido recusado (400) e sem diretório criado.
- ID novo aparece na lista após abrir o ensaio.
- Ordenação natural.
- Configuração com `simulated_devices` de tamanho 1 e 10.
- Testes atuais de seleção e formulário.
