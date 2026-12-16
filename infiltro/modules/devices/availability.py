"""Disponibilidade dos infiltrômetros de uma ESP: presença, ocupação e última confirmação (C03).

A presença vem de uma fonte de descoberta (``PresenceSource``): o inventário simulado
do módulo de gateway ou, no real, o sinal ainda a combinar com a equipe da ESP (B07).
Sem descoberta, nada é tratado como presente: cadastro, ensaio aberto ou leitura antiga
não confirmam que o equipamento está ligado. A ocupação vem dos ensaios ativos.
A mesma regra alimenta a página e a validação do início do ensaio.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Protocol

from infiltro.core.exceptions import ConflictError
from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import UnknownGatewayError

ONLINE = "online"
OFFLINE = "offline"


@dataclass(frozen=True)
class Presence:
    """O que a ESP informa sobre um infiltrômetro ligado a ela."""

    device_id: str
    online: bool
    confirmed_at: str | None = None


class PresenceSource(Protocol):
    """Descoberta dos infiltrômetros por ESP; ``presence`` devolve ``None`` quando não há descoberta."""

    def gateways(self) -> tuple[str, ...]: ...

    def presence(self, gateway_id: str) -> tuple[Presence, ...] | None: ...


class NoDiscovery:
    """Ambiente real enquanto a ESP não informa os conectados: só os IDs das ESPs configuradas."""

    def __init__(self, gateways: Iterable[str]):
        self._gateways = tuple(gateways)

    def gateways(self) -> tuple[str, ...]:
        return self._gateways

    def presence(self, gateway_id: str) -> None:
        return None


@dataclass(frozen=True)
class Availability:
    """Situação de um infiltrômetro para iniciar um ensaio."""

    device_id: str
    online: bool
    busy: bool
    confirmed_at: str | None

    @property
    def selectable(self) -> bool:
        return self.online and not self.busy

    @property
    def reason(self) -> str | None:
        if not self.online:
            return "Sem comunicação com a ESP"
        if self.busy:
            return "Em outro ensaio ativo"
        return None

    def to_json(self) -> dict[str, Any]:
        return {"infiltrometro_id": self.device_id, "presenca": ONLINE if self.online else OFFLINE,
                "ocupado": self.busy, "selecionavel": self.selectable, "motivo": self.reason,
                "confirmado_em": self.confirmed_at}


class AvailabilityService:
    """Junta a presença informada pela ESP com a ocupação dos ensaios ativos."""

    def __init__(self, source: PresenceSource, busy_devices: Callable[[], Iterable[str]]):
        self._source = source
        self._busy = busy_devices

    def gateways(self) -> tuple[str, ...]:
        return self._source.gateways()

    def of(self, gateway_id: str) -> list[Availability] | None:
        """Infiltrômetros da ESP em ordem natural; ``None`` sem descoberta."""
        if gateway_id not in self._source.gateways():
            raise UnknownGatewayError(f"Gateway sem registro: {gateway_id}")
        presencas = self._source.presence(gateway_id)
        if presencas is None:
            return None
        ocupados = set(self._busy())
        itens = [Availability(p.device_id, p.online, p.device_id in ocupados, p.confirmed_at) for p in presencas]
        return sorted(itens, key=lambda a: natural_key(a.device_id))

    def eligible_gateways(self) -> tuple[str, ...]:
        """ESPs com pelo menos um infiltrômetro selecionável."""
        return tuple(g for g in self.gateways() if any(a.selectable for a in self.of(g) or ()))

    def ensure_selectable(self, gateway_id: str, device_ids: Iterable[str]) -> None:
        """Levanta ``ConflictError`` se algum ID não estiver online e livre nesta ESP."""
        situacao = {a.device_id: a for a in self.of(gateway_id) or ()}
        problemas = []
        for device in device_ids:
            item = situacao.get(device)
            if item is None:
                problemas.append(f"{device}: não está ligado à {gateway_id}")
            elif not item.selectable:
                problemas.append(f"{device}: {item.reason.lower()}")
        if problemas:
            raise ConflictError("Revise a seleção. " + "; ".join(problemas) + ".")
