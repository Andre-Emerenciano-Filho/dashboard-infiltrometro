"""Configuração da aplicação e do logging, centralizada para o composition root."""

import logging
from dataclasses import dataclass
from pathlib import Path

from selecao import MINIMO_EQUIPAMENTOS
from simulador import GATEWAYS, INFILTROMETROS

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
FORMATO_LOG = "%(asctime)s %(levelname)s %(name)s: %(message)s"


@dataclass(frozen=True)
class Settings:
    """Parâmetros de montagem do servidor.

    Os padrões reproduzem o comportamento anterior à A03: equipamentos e gateways
    conhecidos vêm do simulador e as quantidades de leituras do formulário são fixas.
    """

    devices: tuple[str, ...] = tuple(INFILTROMETROS)
    gateways: tuple[str, ...] = tuple(GATEWAYS)
    allowed_readings: tuple[int, ...] = (5, 10, 20)
    minimum_devices: int = MINIMO_EQUIPAMENTOS
    template_folder: Path = RAIZ_PROJETO / "web" / "templates"
    static_folder: Path = RAIZ_PROJETO / "web" / "assets"


def configure_logging(level: int = logging.INFO) -> None:
    """Configura o logging do processo (console). Chamar só em pontos de entrada."""
    logging.basicConfig(level=level, format=FORMATO_LOG)
