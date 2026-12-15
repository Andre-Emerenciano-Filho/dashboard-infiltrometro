"""Simulação iniciada pelo painel, enviada pelas rotas /api desta mesma aplicação.

Comportamento movido sem mudança de ``app.py`` (A03). Será substituído pelo
``InProcessTransport`` e pelo ``SimulationRunner`` na A05 (ADR-0002).
"""

import logging

import requests
from flask import Flask

from simulador import simular_gateway

logger = logging.getLogger(__name__)


class _RespostaInterna:
    """Resposta do cliente de teste do Flask com a interface usada pelo simulador."""

    def __init__(self, resposta):
        self._resposta = resposta
        self.status_code = resposta.status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}: {self._resposta.get_json()}")

    def json(self):
        return self._resposta.get_json()


class ClienteInterno:
    """Envia as leituras do simulador pelas rotas /api deste mesmo servidor.

    Passa pela mesma validação e gravação das leituras do hardware, sem depender
    de rede nem de saber em que porta o painel está.
    """

    def __init__(self, app: Flask):
        self._cliente = app.test_client()

    def post(self, rota, json=None, timeout=None):
        return _RespostaInterna(self._cliente.post(rota, json=json))

    def __enter__(self):
        return self

    def __exit__(self, *erro):
        return False


def simular_em_segundo_plano(app: Flask, quantidade, intervalo, equipamentos, gateway, nome):
    """Corpo da thread de simulação em tempo real; registra falhas no log."""
    try:
        simular_gateway("", quantidade, intervalo, equipamentos, gateway, nome, ClienteInterno(app))
    except Exception:  # noqa: BLE001 - a thread não tem a quem devolver o erro
        logger.exception("Simulação em segundo plano interrompida (gateway=%s, equipamentos=%s)",
                         gateway, ",".join(equipamentos))
