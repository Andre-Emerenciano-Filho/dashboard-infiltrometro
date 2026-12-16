# ADR-0009 — Compatibilidade com dados legados e retirada de `nivel_mm`

- **Status:** Aprovada (15/12/2026). Contrato v0 formalizado na A04 (`docs/data_contract.md`). Implementada nas visualizações e exportações (15/12/2026). Desde a B01, a simulação do painel também não grava `nivel_mm`; ensaios sem origem gravada são exibidos como “Origem não identificada”.
- **Relacionados:** ADR-0003, ADR-0005; A01 P-11, R08; plano A04, A08, A13

## Contexto

Há dois formatos persistidos:

- **Legado pré-v0:** `dados/<ensaio_id>.csv` com `sequencia;tempo_ms;nivel_mm` e nome em `.nome`. É legível e baixável, mas recusa novas medições.
- **v0-provisorio:** 8 colunas, com `nivel_mm` opcional.

O `CLAUDE.md` e o responsável determinaram:

- retirar `nivel_mm` das novas coletas, visualizações e exportações simplificadas;
- preservar a leitura e o download do histórico;
- não eliminar informação coletada;
- manter o contrato v0 até a definição do hardware.

Hoje, o `nivel_mm` aparece no painel (indicador e gráfico) e é gerado pelo simulador.

## Alternativas para `nivel_mm` no contrato v0

1. **Passar a recusar `nivel_mm` (400).** Quebra os clientes v0 e o teste atual de `nivel_mm` nulo.
2. **Aceitar e descartar.** Perde informação enviada sem avisar.
3. **Aceitar como hoje (opcional), gravar na coluna existente e não usá-lo** em visualizações novas nem em exports simplificados. O simulador deixa de enviá-lo.
4. **Criar já o contrato v1 sem o campo.** Prematuro antes do hardware.

## Decisão proposta

Adotar a alternativa 3 no contrato v0. O v1 fica para quando houver contrato de hardware.

- **Entrada:** `POST /api/medicoes` continua aceitando `nivel_mm` opcional, com a mesma validação (número finito ≥ 0 ou `null`).
  - Se o campo vier, é gravado na coluna `nivel_mm`. Assim nada que foi enviado se perde.
  - Se não vier, a coluna fica vazia, como hoje.
  - Um log `INFO` por ensaio registra que o campo legado foi recebido.
- **Simulador (`MockGateway`):** deixa de enviar `nivel_mm`. Só `leitura_simulada` (função legada da fachada) mantém o campo enquanto testes atuais a usarem.
- **Armazenamento:** o cabeçalho v0 não muda e nenhum arquivo é regravado.
- **Visualizações novas (A12, A13):** sem indicador nem gráfico de nível. Nos ensaios históricos que têm `nivel_mm`, a tabela bruta da página do ensaio pode mostrar a coluna como "legado", só para consulta.
- **Exports:**
  - os simplificados não incluem `nivel_mm` (ADR-0005);
  - o bruto continua idêntico ao arquivo.
- **Ensaios pré-v0:**
  - leitura, histórico e download bruto como hoje;
  - sem exports simplificados (não têm pressões), com resposta 409 explicativa;
  - recusam novas medições, como hoje;
  - ficam fora de qualquer campanha e de qualquer CSV geral.
- **Metadados sem `campanha_id`:** ensaios v0 existentes são tratados como "sem campanha" (ADR-0003), sem reescrita.
- **Versão do contrato:**
  - o campo `contrato` do metadado continua `v0-provisorio`;
  - um futuro `v1` será um novo valor, com leitura dos dois formatos;
  - a coexistência é garantida pelo `legacy_format` e pelo leitor v0 do storage.

## Justificativa

- Nenhuma perda de dados nem quebra de cliente v0.
- O campo sai da experiência e da análise, como pedido.
- A remoção definitiva fica para o contrato de hardware.

## Consequências

- O arquivo interno continua com a coluna `nivel_mm`, vazia nos ensaios novos.
- O dicionário de dados (A04) marca `nivel_mm` como "legado, fora das análises".

## Riscos

- **Alguém interpretar `nivel_mm` histórico como medido.** Mitigação: o rótulo "legado / simulado" no bruto e na documentação. Os valores atuais foram gerados pelo simulador e não têm relação física, como o README já registra.

## Testes necessários

- `nivel_mm` presente → gravado no bruto e ausente dos simplificados e da API das visualizações novas.
- `nivel_mm` ausente → coluna vazia.
- Ensaio pré-v0: leitura, download bruto e 409 nos simplificados.
- Hashes dos arquivos legados inalterados após iniciar o servidor novo (T14).
- `test_ensaio_antigo_continua_legivel` e `test_validacao` atuais.
