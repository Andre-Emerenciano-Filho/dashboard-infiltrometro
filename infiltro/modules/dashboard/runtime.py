"""Dependências da camada HTTP, registradas pela factory e lidas pelas rotas."""

from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Thread
from typing import Any

from flask import current_app

from infiltro.config import Settings

EXTENSAO = "infiltro"


@dataclass
class Runtime:
    """Armazenamento (via provedor), configuração e simulações em andamento de uma aplicação.

    O armazenamento é obtido a cada requisição por ``storage_provider`` para que a
    fachada ``app.py`` continue permitindo substituir ``app.dados`` (testes atuais).
    """

    storage_provider: Callable[[], Any]
    settings: Settings
    simulations: list[Thread] = field(default_factory=list)

    @property
    def storage(self) -> Any:
        return self.storage_provider()


def runtime() -> Runtime:
    """Dependências da aplicação Flask ativa."""
    return current_app.extensions[EXTENSAO]
