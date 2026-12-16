"""Transporte entre o gateway e o servidor (ADR-0002).

``GatewayTransport`` é a fronteira substituível entre a fonte de dados e a API
de ingestão: o ``MockGateway`` não sabe se fala por HTTP real ou em processo.
"""

from typing import Any, Protocol

import requests
from flask import Flask

from infiltro.core.exceptions import InfiltroError


class GatewayTransportError(InfiltroError):
    """Falha de comunicação sem resposta do servidor (timeout, conexão). Pode ser repetida."""


class GatewayRejectedError(InfiltroError):
    """O servidor respondeu com erro HTTP (4xx/5xx). Não é repetida automaticamente."""

    def __init__(self, status: int, body: Any):
        super().__init__(f"HTTP {status}: {body}")
        self.status = status
        self.body = body


class GatewayTransport(Protocol):
    """Envia um corpo JSON a uma rota da API (``/api/...``) e devolve o JSON da resposta."""

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]: ...


class HttpTransport:
    """Transporte HTTP real (``requests``), o mesmo caminho que a ESP usará na rede local."""

    def __init__(self, base_url: str, session: Any = None, timeout: float = 5.0):
        self._base = base_url.rstrip("/")
        self._own_session = session is None
        self._session = requests.Session() if session is None else session
        self._timeout = timeout

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._request("post", path, json=body)

    def get(self, path: str) -> dict[str, Any]:
        """Consulta (descoberta dos ensaios ativos)."""
        return self._request("get", path)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            resposta = getattr(self._session, method)(self._base + path, timeout=self._timeout, **kwargs)
        except requests.RequestException as erro:
            raise GatewayTransportError(f"Sem resposta de {self._base}{path}: {erro}") from erro
        if resposta.status_code >= 400:
            try:
                corpo = resposta.json()
            except ValueError:
                corpo = resposta.text
            raise GatewayRejectedError(resposta.status_code, corpo)
        try:
            return resposta.json()
        except ValueError as erro:  # resposta cortada: não há confirmação
            raise GatewayTransportError(f"Resposta ilegível de {self._base}{path}: {erro}") from erro

    def close(self) -> None:
        if self._own_session:
            self._session.close()

    def __enter__(self) -> "HttpTransport":
        return self

    def __exit__(self, *_erro: object) -> None:
        self.close()


class InProcessTransport:
    """Envia pelas rotas ``/api`` da própria aplicação, sem rede (simulação do painel).

    Passa pela mesma validação, deduplicação e gravação de ``POST /api/medicoes``.
    Usa o cliente WSGI do Flask; a chamada direta ao ``DataRouter`` fica para a A09.
    """

    def __init__(self, app: Flask):
        self._client = app.test_client()

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        resposta = self._client.post(path, json=body)
        if resposta.status_code >= 400:
            raise GatewayRejectedError(resposta.status_code, resposta.get_json(silent=True))
        return resposta.get_json()
