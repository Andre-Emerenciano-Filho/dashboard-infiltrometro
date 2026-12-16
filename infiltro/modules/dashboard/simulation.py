"""Simulação iniciada pelo painel: o gateway simulado envia pelas rotas /api desta aplicação (ADR-0002).

Envia só tempo e as duas pressões, sem ``nivel_mm`` (ADR-0009).
"""

import time
from collections.abc import Callable, Sequence

from flask import Flask

from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.transport import InProcessTransport
from infiltro.modules.gateway.series import SyntheticSeries


def panel_gateway(app: Flask, devices: Sequence[str], gateway_id: str, interval_s: float,
                  step_ms: int | None = None, sleep: Callable[[float], object] = time.sleep) -> MockGateway:
    """Gateway simulado que passa pela mesma validação e gravação de ``POST /api/medicoes``."""
    return MockGateway(gateway_id, devices, InProcessTransport(app), reading_factory=SyntheticSeries().reading,
                       interval_s=interval_s, step_ms=step_ms, sleep=sleep)
