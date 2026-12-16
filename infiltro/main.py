"""Composition root: monta a aplicação Flask e suas dependências."""

from collections.abc import Callable
from threading import Thread
from typing import Any

from flask import Flask

from infiltro.config import Settings, code_version
from infiltro.modules.dashboard import api, pages
from infiltro.modules.dashboard.errors import register_error_handlers
from infiltro.modules.dashboard.runtime import EXTENSAO, Runtime
from infiltro.modules.dashboard.security import register_security


def create_app(storage_provider: Callable[[], Any], settings: Settings | None = None,
               simulations: list[Thread] | None = None) -> Flask:
    """Cria a aplicação com as rotas atuais (URLs inalteradas).

    ``storage_provider`` devolve o armazenamento a cada requisição; ``simulations``
    recebe as threads de simulação em tempo real iniciadas pelo painel.
    """
    settings = settings or Settings()
    app = Flask(__name__, template_folder=str(settings.template_folder),
                static_folder=str(settings.static_folder), static_url_path="/static")
    app.jinja_env.autoescape = True
    app.config["VERSAO_CODIGO"] = code_version()  # a que este processo carregou
    app.extensions[EXTENSAO] = Runtime(storage_provider, settings, simulations if simulations is not None else [])
    app.register_blueprint(pages.bp)
    app.register_blueprint(api.bp)
    register_error_handlers(app)
    register_security(app)
    return app
