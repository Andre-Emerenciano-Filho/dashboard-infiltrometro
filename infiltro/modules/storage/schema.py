"""Formato persistido do contrato v0 (docs/data_contract.md). Nada aqui converte valores."""

CONTRACT = "v0-provisorio"
READING_FIELDS = ("sequencia", "tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa", "nivel_mm")
COLUMNS = ("recebido_em", "infiltrometro_id", "ensaio_id") + READING_FIELDS
# Ensaios criados antes do contrato v0 (um CSV por ensaio, sem infiltrômetro).
LEGACY_COLUMNS = ("sequencia", "tempo_ms", "nivel_mm")
