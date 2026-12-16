"""Configuração da aplicação e do logging, centralizada para o composition root."""

import hashlib
import logging
from logging.handlers import RotatingFileHandler
from dataclasses import dataclass
from pathlib import Path

from selecao import MINIMO_EQUIPAMENTOS
from infiltro.modules.gateway.mock_inventory import DEFAULT_LAYOUT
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
    # ESPs simuladas e quantos infiltrômetros cada uma informa (online, offline): demonstração da C03.
    simulated_inventory: tuple[tuple[str, int, int], ...] = DEFAULT_LAYOUT
    template_folder: Path = RAIZ_PROJETO / "web" / "templates"
    static_folder: Path = RAIZ_PROJETO / "web" / "assets"


def code_version() -> str:
    """Marca do código e das páginas em disco, para reconhecer um servidor iniciado antes de uma atualização."""
    arquivos = [*RAIZ_PROJETO.glob("*.py"), *RAIZ_PROJETO.glob("infiltro/**/*.py"), *RAIZ_PROJETO.glob("web/**/*")]
    marcas = sorted(f"{a.relative_to(RAIZ_PROJETO)}:{a.stat().st_mtime_ns}" for a in arquivos if a.is_file())
    return hashlib.sha1("\n".join(marcas).encode("utf-8")).hexdigest()[:12]


def configure_logging(level: int = logging.INFO, folder: Path | None = None) -> None:
    """Console e, com ``folder``, arquivo rotativo local (1 MiB e 5 anteriores). Só em pontos de entrada.

    O registro de requisições do Werkzeug fica fora do arquivo, para não expulsar as falhas.
    """
    logging.basicConfig(level=level, format=FORMATO_LOG)
    if folder is None:
        return
    folder.mkdir(parents=True, exist_ok=True)
    arquivo = RotatingFileHandler(folder / "painel.log", maxBytes=1_048_576, backupCount=5, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter(FORMATO_LOG))
    arquivo.addFilter(lambda registro: registro.name != "werkzeug")
    logging.getLogger().addHandler(arquivo)
