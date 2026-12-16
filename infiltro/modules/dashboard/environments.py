"""Ambientes do painel (B02): a origem dos dados decide rótulo, título e o que aparece.

A aparência fica no CSS (``data-ambiente``); aqui ficam só textos e o filtro de origem.
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Environment:
    key: str
    origin: str | None
    label: str
    title: str


REAL = Environment("real", "equipamento", "REAL", "Coleta em campo")
SIMULATED = Environment("simulado", "simulado", "SIMULADO", "Simulação de ensaio")
UNKNOWN = Environment("desconhecido", None, "ORIGEM NÃO IDENTIFICADA", "Ensaio sem origem identificada")
SELECTABLE = (REAL, SIMULATED)


def by_origin(origin: str | None) -> Environment:
    """Ambiente dos dados com a origem gravada; sem origem confiável, ``UNKNOWN``."""
    return next((e for e in SELECTABLE if e.origin == origin), UNKNOWN)


def by_key(key: str | None) -> Environment | None:
    return next((e for e in SELECTABLE if e.key == key), None)


def collection_state(environment: Environment, gateways: list[dict[str, Any]]) -> str:
    """Estado da coleta do ambiente, a partir dos gateways já filtrados pela origem."""
    active = any(g["ensaios_ativos"] for g in gateways)
    if environment is SIMULATED:
        return "Simulação em andamento" if active else "Simulação parada"
    if any(g["online"] for g in gateways):
        return "Coleta em andamento" if active else "Equipamento conectado"
    if any(g["ultima_leitura"] for g in gateways):
        return "Coleta aberta, equipamento offline" if active else "Equipamento offline"
    return "Coleta aberta, aguardando equipamento" if active else "Aguardando equipamento"
