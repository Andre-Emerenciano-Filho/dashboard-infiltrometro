"""Modelo imutável de uma medição do contrato v0.

Uma medição tem exatamente três grandezas experimentais (``tempo_ms``,
``pressao_ar_kpa`` e ``pressao_coluna_agua_kpa``); os demais campos são metadados de
roteamento e rastreabilidade. Nomes e unidades são provisórios até a definição do
hardware (docs/data_contract.md). Nenhum valor é arredondado, convertido ou filtrado.
"""

import math
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from infiltro.core.exceptions import ValidationError
from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id

QUANTITY_FIELDS = ("tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")
LEGACY_LEVEL_FIELD = "nivel_mm"


def is_finite_number(value: Any) -> bool:
    """Aceita só ``int``/``float`` (não ``bool``) com valor finito, como no contrato v0."""
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


@dataclass(frozen=True)
class Measurement:
    """Uma leitura de um infiltrômetro, já validada estruturalmente.

    ``nivel_mm_legado`` existe só para compatibilidade com o contrato v0 (ADR-0009):
    é gravado se o cliente o enviar, mas não faz parte das novas visualizações.
    """

    infiltrometro_id: str
    ensaio_id: UUID
    sequencia: int
    tempo_ms: int
    pressao_ar_kpa: float
    pressao_coluna_agua_kpa: float
    gateway_id: str | None = None
    nivel_mm_legado: float | None = None

    def __post_init__(self) -> None:
        contexto = {"infiltrometro_id": self.infiltrometro_id, "ensaio_id": str(self.ensaio_id),
                    "sequencia": self.sequencia}
        if not is_valid_device_id(self.infiltrometro_id):
            raise ValidationError("infiltrometro_id inválido.", contexto)
        if not isinstance(self.ensaio_id, UUID):
            raise ValidationError("ensaio_id deve ser o identificador devolvido ao iniciar o ensaio.", contexto)
        if self.gateway_id is not None and not is_valid_gateway_id(self.gateway_id):
            raise ValidationError("gateway_id inválido.", contexto)
        if type(self.sequencia) is not int or self.sequencia < 1:
            raise ValidationError("sequencia deve ser um inteiro positivo.", contexto)
        if type(self.tempo_ms) is not int or self.tempo_ms < 0:
            raise ValidationError("tempo_ms deve ser um inteiro não negativo.", contexto)
        for campo in ("pressao_ar_kpa", "pressao_coluna_agua_kpa"):
            valor = getattr(self, campo)
            if type(valor) is not float or not math.isfinite(valor):
                raise ValidationError(f"{campo} deve ser um número finito.", contexto)
        nivel = self.nivel_mm_legado
        if nivel is not None and not (type(nivel) is float and math.isfinite(nivel) and nivel >= 0):
            raise ValidationError("nivel_mm deve ser um número finito não negativo ou null.", contexto)

    def to_reading(self) -> dict[str, Any]:
        """Campos de leitura no formato aceito pelo armazenamento CSV v0."""
        return {"sequencia": self.sequencia, "tempo_ms": self.tempo_ms,
                "pressao_ar_kpa": self.pressao_ar_kpa,
                "pressao_coluna_agua_kpa": self.pressao_coluna_agua_kpa,
                LEGACY_LEVEL_FIELD: self.nivel_mm_legado}
