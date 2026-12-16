"""Inventário simulado das ESPs (C03): quais infiltrômetros cada ESP informa como ligados.

Hipótese de demonstração, sem significado físico: a ESP-01 com cinco disponíveis e um
offline; uma ESP-02 com três pode ser acrescentada por configuração. Os IDs seguem
``INF-01``, ``INF-02``… em sequência entre as ESPs, então cada ID pertence a uma só ESP.
"""

from collections.abc import Callable, Iterable
from datetime import datetime

from infiltro.core.identifiers import is_valid_gateway_id
from infiltro.modules.devices.availability import Presence

DEFAULT_LAYOUT = (("ESP-01", 5, 1),)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_layout(text: str) -> tuple[tuple[str, int, int], ...]:
    """``"ESP-01:5:1,ESP-02:3:0"`` → ``(("ESP-01", 5, 1), ("ESP-02", 3, 0))`` (ESP:online:offline)."""
    layout = []
    for parte in filter(None, (p.strip() for p in text.split(","))):
        try:
            gateway, online, offline = parte.split(":")
            item = (gateway, int(online), int(offline))
        except ValueError:
            raise ValueError(f"Use ESP:online:offline, como ESP-01:5:1 (recebido {parte!r}).") from None
        layout.append(item)
    return validate_layout(layout)


def validate_layout(layout: Iterable[tuple[str, int, int]]) -> tuple[tuple[str, int, int], ...]:
    itens = tuple(layout)
    gateways = [g for g, _, _ in itens]
    if not itens or len(set(gateways)) != len(gateways) or not all(map(is_valid_gateway_id, gateways)):
        raise ValueError("Informe ao menos uma ESP, com IDs válidos e distintos.")
    if any(isinstance(n, bool) or n < 0 for _, on, off in itens for n in (on, off)):
        raise ValueError("As quantidades de infiltrômetros devem ser inteiros não negativos.")
    return itens


class MockInventory:
    """Fonte de presença simulada; ``offline`` marca os infiltrômetros sem comunicação."""

    def __init__(self, layout: Iterable[tuple[str, int, int]] = DEFAULT_LAYOUT,
                 clock: Callable[[], str] = _now):
        self._clock = clock
        self._por_gateway: dict[str, tuple[tuple[str, bool], ...]] = {}
        proximo = 1
        for gateway, online, offline in validate_layout(layout):
            ids = [f"INF-{n:02d}" for n in range(proximo, proximo + online + offline)]
            proximo += online + offline
            self._por_gateway[gateway] = tuple((i, k < online) for k, i in enumerate(ids))

    def gateways(self) -> tuple[str, ...]:
        return tuple(self._por_gateway)

    def presence(self, gateway_id: str) -> tuple[Presence, ...]:
        agora = self._clock()
        return tuple(Presence(i, online, agora if online else None) for i, online in self._por_gateway[gateway_id])
