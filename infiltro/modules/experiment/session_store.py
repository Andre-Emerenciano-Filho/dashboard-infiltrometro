"""Ensaios sobre o armazenamento CSV atual (``EnsaiosCSV``), sem mudar o layout (ADR-0003).

A gravação durável e o lock por ensaio ficam no ``CsvRepository`` (A08).
"""

from typing import Any, Protocol

from infiltro.modules.storage.schema import COLUMNS
from infiltro.modules.experiment.models import Session


class SessionStore(Protocol):
    """O que o ``ExperimentManager`` precisa para abrir, encerrar e listar ensaios."""

    def create(self, device_id: str, name: str, origin: str, gateway_id: str | None,
               campaign_id: str | None) -> str: ...

    def close(self, session_id: str) -> None: ...

    def sessions(self) -> list[Session]: ...


class CsvSessionStore:
    """``SessionStore`` sobre ``EnsaiosCSV``: um CSV e um JSON por ensaio, como antes."""

    def __init__(self, storage: Any):
        self._storage = storage

    def create(self, device_id: str, name: str, origin: str, gateway_id: str | None,
               campaign_id: str | None) -> str:
        return str(self._storage.criar(COLUMNS, name, infiltrometro=device_id, origem=origin, gateway=gateway_id,
                                       campanha=campaign_id))

    def close(self, session_id: str) -> None:
        self._storage.encerrar(session_id)

    def sessions(self) -> list[Session]:
        return [Session(e["id"], e["infiltrometro_id"], e.get("campanha_id"), e["gateway_id"], e["origem"],
                        e["nome"], e["encerrado"])
                for e in self._storage.historico() if e["infiltrometro_id"]]
