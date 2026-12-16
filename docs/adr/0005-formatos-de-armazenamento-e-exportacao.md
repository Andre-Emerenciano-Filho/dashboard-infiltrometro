# ADR-0005 — Formatos de armazenamento e exportação

- **Status:** Aprovada com ajuste (15/12/2026): o CSV geral é ordenado por `infiltrometro_id`, `tempo_ms` e `sequencia` (ver Decisão). Implementação na A10 e na A11. Implementada (15/12/2026). Ressalva: quando um infiltrômetro tem mais de um ensaio na mesma campanha, o geral ordena por infiltrômetro, ensaio (data de criação), `tempo_ms` e `sequencia`, para não intercalar repetições cujo relógio recomeça em zero.
- **Relacionados:** ADR-0004 e ADR-0009; A01 P-02, R08 e R09; plano A04, A10 e A11

## Contexto

O CSV de cada ensaio (contrato `v0-provisorio`) tem:

- UTF-8 com BOM, separador `;`, terminador CRLF;
- linhas na ordem de chegada;
- as colunas `recebido_em`, `infiltrometro_id`, `ensaio_id`, `sequencia`, `tempo_ms`, `pressao_ar_kpa`, `pressao_coluna_agua_kpa` e `nivel_mm`.

Os números são gravados com o `repr` do `float` do Python. O único download existente é esse arquivo bruto (P-02).

O responsável definiu os CSVs simplificados para análise:

- **Individual:** `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa`.
- **Geral:** `infiltrometro_id;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa`.

Também determinou:

- preservar os metadados de integridade no armazenamento interno;
- considerar nomes e unidades provisórios;
- manter o download bruto;
- não introduzir arredondamento nem conversão.

## Alternativas

1. **Mudar o arquivo persistido para 3 colunas.** Perde `sequencia` (deduplicação), `recebido_em` (rastreabilidade) e `ensaio_id`, o que contraria o `CLAUDE.md` §4.
2. **Manter o arquivo persistido como está e gerar os formatos simplificados como projeções no download.**
3. **Gravar um arquivo simplificado ao lado do bruto.** É dupla gravação, rejeitada no ADR-0004.

## Decisão proposta

Adotar a alternativa 2.

### Armazenamento interno

Sem mudança para os ensaios v0: o mesmo cabeçalho, a mesma ordem e o mesmo formato. Para os ensaios novos sem `nivel_mm`, a coluna permanece no cabeçalho v0 e vazia (ADR-0009). Um formato v1 só será definido com o contrato de hardware.

### Projeções

| Export | Colunas | Ordem das linhas | Origem |
|---|---|---|---|
| Bruto (existente, legado e diagnóstico) | As do arquivo | Do arquivo | Cópia byte a byte do snapshot |
| Individual simplificado | `tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` | `tempo_ms` e depois `sequencia`, como no geral, para que a projeção por ID do geral seja idêntica ao individual | Projeção do snapshot do ensaio |
| Geral simplificado | `infiltrometro_id;tempo_ms;pressao_ar_kpa;pressao_coluna_agua_kpa` | Por `infiltrometro_id`, depois `tempo_ms` e depois `sequencia`, todos crescentes (decisão do responsável, 15/12/2026). Os números são lidos só para ordenar; o texto exportado continua o original | Projeção do snapshot consolidado (ADR-0004) |

### Regras dos exports

- **Valores:** copiados como o **texto exato** gravado no CSV. O exportador nunca converte para número e de volta, então não há arredondamento, notação nova nem perda.
- **Codificação:** UTF-8 com BOM, `;` e CRLF nos três formatos, para compatibilidade com o Excel (R09).
- **Linhas:** nenhuma linha criada, removida ou reordenada além da regra de ordenação acima. Lacunas continuam lacunas.
- **Ensaio sem medições:** individual com só o cabeçalho ou resposta 409 como hoje. A ser decidido; a proposta é manter o 409 atual no bruto e devolver só o cabeçalho nos simplificados, com teste.
- **Ensaio legado pré-v0** (sem colunas de pressão): os exports simplificados respondem 409 com mensagem explícita, e o bruto continua disponível.

### Nomes de arquivo

- Bruto: `<ensaio_id>.csv`, como hoje.
- Individual: `<infiltrometro_id>_<ensaio_id>_simplificado.csv`.
- Geral: `campanha_<campanha_id>_geral.csv`.

### Rotas propostas (aditivas)

Nenhuma rota existente é alterada.

- `GET /painel/<uuid>/csv`: mantida (bruto).
- `GET /api/ensaios/<uuid>/csv?formato=bruto|simplificado`.
- `GET /api/campanhas/<uuid>/csv`.

**Ordem e relógios:** o `tempo_ms` é o relógio de cada equipamento, não um relógio global. Por isso a ordem só compara tempos dentro do mesmo infiltrômetro. O desempate por `sequencia` torna a ordem determinística. O CSV bruto mantém a ordem de chegada.
## Justificativa

- Preserva todos os metadados necessários à integridade.
- Entrega exatamente os formatos pedidos.
- Garante por construção a ausência de transformação numérica.

## Consequências

- O exportador lê o CSV interno com o módulo `csv`, preservando as strings.
- A documentação precisa de um dicionário de dados (`docs/data_contract.md`, A04) com unidades e referências marcadas como provisórias.

## Riscos

- **Mudança futura dos nomes de coluna (contrato v1).** Mitigação: os nomes dos exports ficam centralizados no `CSVExporter` e versionados com o contrato.
- **Excel reinterpretar o ponto decimal conforme a localidade.** É um risco conhecido e já existente. Documentar; não converter.

## Testes necessários

- Projeção textual: valores como `101.30000000000001`, `1e-07`, `-0.0`, `5e-324` e `1.7976931348623157e+308` saem idênticos (casos P09 da A01).
- BOM, `;` e CRLF.
- Ordem determinística.
- T02 e T12.
- Ensaio vazio e legado.
- Nomes de arquivo e `Content-Disposition`.
- Path traversal em IDs de rota.
