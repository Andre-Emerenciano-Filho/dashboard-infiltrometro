"""Campanha (coleta geral de um gateway) e ensaio (sessão de um infiltrômetro)."""

from dataclasses import dataclass, replace
from typing import Any

ORIGINS = ("simulado", "equipamento")
CREATORS = ("painel", "api_v0")


@dataclass(frozen=True)
class Campaign:
    """Agrupa os ensaios de vários infiltrômetros de uma mesma coleta, num gateway.

    ``created_by == "api_v0"`` marca a campanha implícita, criada para um ensaio aberto
    pela API v0 sem campanha ativa (ADR-0003).
    """

    campaign_id: str
    name: str
    gateway_id: str | None
    origin: str
    created_at: str
    created_by: str
    closed_at: str | None = None
    #: Ensaios abertos nela (vazio nas campanhas anteriores a este campo); só vai para o disco.
    sessions: tuple[str, ...] = ()

    @property
    def active(self) -> bool:
        return self.closed_at is None

    def close(self, when: str) -> "Campaign":
        return self if self.closed_at else replace(self, closed_at=when)

    def to_json(self) -> dict[str, Any]:
        return {"campanha_id": self.campaign_id, "nome": self.name, "gateway_id": self.gateway_id,
                "origem": self.origin, "criada_em": self.created_at, "criada_por": self.created_by,
                "encerrada_em": self.closed_at}

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Campaign":
        return cls(str(data["campanha_id"]), data["nome"], data.get("gateway_id"), data["origem"],
                   data["criada_em"], data["criada_por"], data.get("encerrada_em"), tuple(data.get("ensaios") or ()))


@dataclass(frozen=True)
class Session:
    """Ensaio de um infiltrômetro; ``campaign_id`` é ``None`` nos ensaios anteriores à A07."""

    session_id: str
    device_id: str
    campaign_id: str | None
    gateway_id: str | None
    origin: str | None
    name: str
    closed: bool
