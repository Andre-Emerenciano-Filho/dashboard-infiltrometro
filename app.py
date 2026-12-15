"""Fachada de compatibilidade (ADR-0012).

A aplicação é montada por :func:`infiltro.main.create_app`. Este módulo mantém a
superfície usada pelo lançador, pelos scripts e pelos testes existentes:
``app.app``, ``app.dados`` (substituível, inclusive por ``monkeypatch``),
``app.simulacoes``, ``app.INFILTROMETROS``, ``app.GATEWAYS`` e
``app.LEITURAS_PERMITIDAS``. Código novo deve usar o pacote ``infiltro``.
"""

from armazenamento import EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from simulador import GATEWAYS, INFILTROMETROS

dados = EnsaiosCSV()
simulacoes = []  # threads das simulações em tempo real (consultadas pelos testes)
_settings = Settings()
LEITURAS_PERMITIDAS = _settings.allowed_readings


def _dados_atuais():
    """Lê ``dados`` a cada requisição, para que a substituição de ``app.dados`` tenha efeito."""
    return dados


app = create_app(storage_provider=_dados_atuais, settings=_settings, simulations=simulacoes)

__all__ = ["GATEWAYS", "INFILTROMETROS", "LEITURAS_PERMITIDAS", "app", "dados", "simulacoes"]
