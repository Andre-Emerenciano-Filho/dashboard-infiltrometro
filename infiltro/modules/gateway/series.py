"""Séries sintéticas do gateway simulado (hipótese de teste, sem significado físico).

Cada leitura traz só as três grandezas do contrato (tempo e duas pressões) e os
metadados de roteamento; ``nivel_mm`` não é gerado (ADR-0009).
"""

import random
from typing import Any

from infiltro.core.identifiers import is_valid_device_id

# Valor inicial e variação por leitura das unidades já usadas pelo simulador anterior,
# mantidos para que gráficos e exemplos antigos continuem reconhecíveis.
KNOWN_PRESSURES = {
    "INF-01": {"pressao_ar_kpa": (101.30, -0.02), "pressao_coluna_agua_kpa": (0.980, -0.005)},
    "INF-02": {"pressao_ar_kpa": (100.80, -0.05), "pressao_coluna_agua_kpa": (1.470, -0.012)},
    "INF-03": {"pressao_ar_kpa": (101.10, -0.03), "pressao_coluna_agua_kpa": (1.180, -0.008)},
    "INF-04": {"pressao_ar_kpa": (100.50, -0.04), "pressao_coluna_agua_kpa": (1.760, -0.015)},
}

KNOWN_DEVICE_IDS = tuple(KNOWN_PRESSURES)
# Hipótese reversível: uma única ESP32 (gateway) repassa todos os infiltrômetros.
# O ID definitivo virá do firmware.
DEFAULT_GATEWAY_IDS = ("ESP-01",)


def default_device_ids(count: int) -> tuple[str, ...]:
    """IDs ``INF-01``, ``INF-02``, … para ``count`` infiltrômetros simulados (sem limite fixo).

    O mesmo índice gera sempre o mesmo ID, qualquer que seja ``count`` (``INF-100`` após ``INF-99``).
    """
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("A quantidade de infiltrômetros deve ser um inteiro positivo.")
    return tuple(f"INF-{i:02d}" for i in range(1, count + 1))


class SyntheticSeries:
    """Gera leituras lineares por infiltrômetro; ``seed`` fixa as séries das unidades novas."""

    def __init__(self, seed: int = 0):
        self._seed = seed
        self._params: dict[str, dict[str, tuple[float, float]]] = {}

    def _parametros(self, device_id: str) -> dict[str, tuple[float, float]]:
        if device_id not in self._params:
            if device_id in KNOWN_PRESSURES:
                self._params[device_id] = KNOWN_PRESSURES[device_id]
            else:
                rng = random.Random(f"{self._seed}:{device_id}")
                self._params[device_id] = {
                    "pressao_ar_kpa": (round(rng.uniform(100.3, 101.4), 3), round(rng.uniform(-0.05, -0.01), 4)),
                    "pressao_coluna_agua_kpa": (round(rng.uniform(0.9, 1.9), 3),
                                                round(rng.uniform(-0.015, -0.004), 4)),
                }
        return self._params[device_id]

    def reading(self, device_id: str, session_id: str, sequence: int, elapsed_ms: int,
                gateway_id: str | None) -> dict[str, Any]:
        """Corpo de ``POST /api/medicoes`` para uma leitura simulada."""
        if not is_valid_device_id(device_id):
            raise ValueError(f"infiltrometro_id inválido: {device_id!r}")
        leitura: dict[str, Any] = {
            "infiltrometro_id": device_id,
            "ensaio_id": session_id,
            "sequencia": sequence,
            "tempo_ms": elapsed_ms,
        }
        for campo, (inicio, passo) in self._parametros(device_id).items():
            leitura[campo] = round(inicio + passo * (sequence - 1), 4)
        if gateway_id is not None:
            leitura["gateway_id"] = gateway_id
        return leitura
