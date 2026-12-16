"""Encaminha uma medição validada ao repositório do ensaio certo (A09). Não conhece HTTP.

O vínculo ensaio × infiltrômetro × gateway e o estado do ensaio são conferidos
pelo repositório sob o lock do próprio ensaio, na mesma seção que grava.
"""

import logging
from dataclasses import dataclass
from typing import Any, Protocol

from infiltro.core.exceptions import InfiltroError
from infiltro.core.measurement import Measurement

logger = logging.getLogger(__name__)


class MeasurementRepository(Protocol):
    """Gravação durável e idempotente de uma leitura num ensaio."""

    def receive(self, session_id: Any, device_id: str, reading: dict, gateway_id: str | None = None) -> dict: ...


@dataclass(frozen=True)
class WriteResult:
    """``status``: ``gravada`` ou ``duplicada``."""

    status: str
    received_at: str | None
    missing_sequences: int


class DataRouter:
    """Resolve o destino de cada medição e anexa o contexto às recusas."""

    def __init__(self, repository: MeasurementRepository):
        self._repository = repository

    def route(self, measurement: Measurement) -> WriteResult:
        context = {"infiltrometro_id": measurement.infiltrometro_id, "ensaio_id": str(measurement.ensaio_id),
                   "sequencia": measurement.sequencia, "gateway_id": measurement.gateway_id}
        try:
            resultado = self._repository.receive(measurement.ensaio_id, measurement.infiltrometro_id,
                                                 measurement.to_reading(), measurement.gateway_id)
        except FileNotFoundError:
            logger.warning("Medição para ensaio inexistente: %s", context)
            raise
        except InfiltroError as erro:
            erro.context = context
            raise
        logger.debug("Medição %s: %s", resultado["resultado"], context)
        return WriteResult(resultado["resultado"], resultado["recebido_em"], resultado["sequencias_ausentes"])
