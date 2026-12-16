"""Endurecimento sem login (ADR-0011): limite de corpo, cabeçalhos e recusa de POST de outra origem.

Não substitui autenticação: quem alcança o servidor na rede pode usá-lo.
"""

import logging
from urllib.parse import urlsplit

from flask import Flask, Response, abort, request

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    # "no-referrer" faria o navegador enviar "Origin: null" nos formulários do próprio painel.
    "Referrer-Policy": "same-origin",
}


def register_security(app: Flask) -> None:
    app.config["MAX_CONTENT_LENGTH"] = MAX_BODY_BYTES

    @app.before_request
    def verificar() -> None:
        if (request.content_length or 0) > MAX_BODY_BYTES:
            abort(413)
        origem = request.headers.get("Origin")
        # Navegadores enviam Origin em POST; a ESP e os scripts, não.
        if request.method not in ("GET", "HEAD", "OPTIONS") and origem and urlsplit(origem).netloc != request.host:
            logger.warning("Recusado (403) em %s %s: origem %r", request.method, request.path, origem)
            abort(403)

    @app.after_request
    def cabecalhos(resposta: Response) -> Response:
        for nome, valor in HEADERS.items():
            resposta.headers.setdefault(nome, valor)
        return resposta
