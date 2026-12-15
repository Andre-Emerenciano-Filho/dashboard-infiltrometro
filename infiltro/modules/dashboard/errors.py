"""Tradução de erros para HTTP, num único lugar (ADR-0010, passo inicial da A03)."""

import logging

from flask import Flask, request
from werkzeug.exceptions import InternalServerError

from armazenamento import Conflito
from infiltro.core.exceptions import ConflictError, ValidationError

logger = logging.getLogger(__name__)


def register_error_handlers(app: Flask) -> None:
    """400 (validação, com log), 404 e 409 em JSON; 500 em JSON nas rotas ``/api`` e HTML nas páginas."""

    @app.errorhandler(404)
    @app.errorhandler(FileNotFoundError)
    def inexistente(erro):
        return {"erro": "Ensaio ou rota inexistente."}, 404

    @app.errorhandler(ValidationError)
    def invalido(erro):
        logger.warning("Payload recusado em %s %s: %s %s", request.method, request.path, erro, erro.context)
        return {"erro": str(erro)}, 400

    @app.errorhandler(Conflito)
    @app.errorhandler(ConflictError)
    def conflito(erro):
        return {"erro": str(erro)}, 409

    @app.errorhandler(InternalServerError)
    def erro_interno(erro):
        # O Flask já registra o traceback (app.logger); aqui fica o contexto da requisição.
        original = getattr(erro, "original_exception", None) or erro
        logger.error("Erro interno em %s %s: %s: %s", request.method, request.path, type(original).__name__, original)
        if request.path == "/api" or request.path.startswith("/api/"):
            return {"erro": "Erro interno do servidor.", "codigo": "erro_interno"}, 500
        return erro
