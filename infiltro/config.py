"""Configuração da aplicação e do logging, centralizada para o composition root."""

import logging
from dataclasses import dataclass
from pathlib import Path

from selecao import MINIMO_EQUIPAMENTOS
from infiltro.modules.gateway.series import DEFAULT_GATEWAY_IDS, KNOWN_DEVICE_IDS

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
FORMATO_LOG = "%(asctime)s %(levelname)s %(name)s: %(message)s"


@dataclass(frozen=True)
class Settings:
    """Parâmetros de montagem do servidor.

    Os padrões reproduzem o comportamento anterior à A03: equipamentos e gateways
    conhecidos vêm das séries do gateway simulado e as quantidades de leituras do formulário são fixas.
    """

    devices: tuple[str, ...] = KNOWN_DEVICE_IDS
    gateways: tuple[str, ...] = DEFAULT_GATEWAY_IDS
    allowed_readings: tuple[int, ...] = (5, 10, 20)
    minimum_devices: int = MINIMO_EQUIPAMENTOS
    max_simulations: int = 4  # simulações do painel em tempo real ao mesmo tempo (ADR-0002)
    template_folder: Path = RAIZ_PROJETO / "web" / "templates"
    static_folder: Path = RAIZ_PROJETO / "web" / "assets"


def configure_logging(level: int = logging.INFO) -> None:
    """Configura o logging do processo (console). Chamar só em pontos de entrada."""
    logging.basicConfig(level=level, format=FORMATO_LOG)
