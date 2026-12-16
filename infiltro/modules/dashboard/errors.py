"""Tradução de erros para HTTP, num único lugar (ADR-0010, passo inicial da A03)."""

import logging

from flask import Flask, request
from werkzeug.exceptions import InternalServerError

from infiltro.core.exceptions import ConflictError, StorageError, ValidationError

logger = logging.getLogger(__name__)


def register_error_handlers(app: Flask) -> None:
    """400 (corpo v0), 404, 409 e 503 em JSON (com ``codigo``); 500 em JSON nas rotas ``/api`` e HTML nas páginas."""

    @app.errorhandler(404)
    @app.errorhandler(FileNotFoundError)
    def inexistente(erro):
        return {"erro": "Ensaio ou rota inexistente.", "codigo": "inexistente"}, 404

    @app.errorhandler(403)
    def origem_recusada(erro):
        return {"erro": "Pedido de outra origem recusado.", "codigo": "origem_recusada"}, 403

    @app.errorhandler(413)
    def corpo_grande(erro):
        logger.warning("Recusado (413) em %s %s: corpo de %s bytes", request.method, request.path,
                       request.content_length)
        return {"erro": "Corpo da requisição grande demais.", "codigo": "corpo_muito_grande"}, 413

    @app.errorhandler(ValidationError)
    def invalido(erro):
        logger.warning("Payload recusado em %s %s: %s %s", request.method, request.path, erro, erro.context)
        return {"erro": str(erro)}, 400  # corpo v0 fixado por teste: sem "codigo"

    @app.errorhandler(ConflictError)
    def conflito(erro):
        logger.warning("Recusado (409) em %s %s: %s %s", request.method, request.path, erro, erro.context)
        return {"erro": str(erro), "codigo": erro.code}, 409

    @app.errorhandler(StorageError)
    def armazenamento_indisponivel(erro):
        logger.error("Falha de armazenamento em %s %s: %s %s", request.method, request.path, erro, erro.context,
                     exc_info=erro)
        return {"erro": "Falha temporária de armazenamento; nada foi confirmado. Tente novamente.",
                "codigo": erro.code}, 503

    @app.errorhandler(InternalServerError)
    def erro_interno(erro):
        # O Flask já registra o traceback (app.logger); aqui fica o contexto da requisição.
        original = getattr(erro, "original_exception", None) or erro
        logger.error("Erro interno em %s %s: %s: %s", request.method, request.path, type(original).__name__, original)
        if request.path == "/api" or request.path.startswith("/api/"):
            return {"erro": "Erro interno do servidor.", "codigo": "erro_interno"}, 500
        return erro
