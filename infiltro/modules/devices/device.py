"""Infiltrômetro identificado pelo próprio ID, com seus ensaios e estado de comunicação."""

import re
from dataclasses import dataclass, field
from typing import Any

_PARTES = re.compile(r"(\d+)")


def natural_key(identifier: str) -> tuple:
    """Chave de ordenação natural: ``INF-2`` antes de ``INF-10``; maiúsculas não importam."""
    partes = _PARTES.split(identifier)
    return (tuple(int(p) if i % 2 else p.lower() for i, p in enumerate(partes)), identifier)


@dataclass(frozen=True)
class Device:
    """Infiltrômetro conhecido: ensaios (do mais recente ao mais antigo) e estado de comunicação.

    O ID do gateway não identifica o equipamento: é só o caminho por onde as leituras
    do ensaio mais recente chegam.
    """

    device_id: str
    sessions: tuple[dict[str, Any], ...] = ()
    status: dict[str, Any] = field(default_factory=dict)

    @property
    def gateway_id(self) -> str | None:
        return next((s["gateway_id"] for s in self.sessions), None)

    @property
    def active_session(self) -> dict[str, str] | None:
        return next(({"id": s["id"], "nome": s["nome"]} for s in self.sessions if not s["encerrado"]), None)

    @property
    def simulated(self) -> bool:
        return any(s["origem"] == "simulado" for s in self.sessions)

    def to_summary(self) -> dict[str, Any]:
        """Resumo no formato da API v0 (``GET /api/infiltrometros``)."""
        return {"infiltrometro_id": self.device_id, "ensaios": len(self.sessions), "simulado": self.simulated,
                "ensaio_ativo": self.active_session, "gateway_id": self.gateway_id, **self.status}
