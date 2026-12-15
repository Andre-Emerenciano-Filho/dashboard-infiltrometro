"""Simulação iniciada pelo painel: o gateway simulado envia pelas rotas /api desta aplicação (ADR-0002).

Usa as séries legadas (com ``nivel_mm``) enquanto o painel ainda mostra o gráfico de
nível; a troca para ``SyntheticSeries`` acompanha a retirada do nível das
visualizações (A12/A13, ADR-0009).
"""

import time
from collections.abc import Callable, Sequence

from flask import Flask

from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.transport import InProcessTransport
from infiltro.modules.gateway.series import SyntheticSeries
from simulador import SERIES, leitura_simulada

_SERIES_NOVAS = SyntheticSeries()


def panel_reading(device_id: str, session_id: str, sequence: int, elapsed_ms: int, gateway_id: str | None) -> dict:
    """Séries legadas (com ``nivel_mm``) para INF-01..INF-04; as demais IDs, sem nível (A06)."""
    if device_id in SERIES:
        return leitura_simulada(device_id, session_id, sequence, elapsed_ms, gateway_id)
    return _SERIES_NOVAS.reading(device_id, session_id, sequence, elapsed_ms, gateway_id)


def panel_gateway(app: Flask, devices: Sequence[str], gateway_id: str, interval_s: float,
                  step_ms: int | None = None, sleep: Callable[[float], object] = time.sleep) -> MockGateway:
    """Gateway simulado que passa pela mesma validação e gravação de ``POST /api/medicoes``."""
    return MockGateway(gateway_id, devices, InProcessTransport(app), reading_factory=panel_reading,
                       interval_s=interval_s, step_ms=step_ms, sleep=sleep)
