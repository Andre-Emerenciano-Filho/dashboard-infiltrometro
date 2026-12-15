"""Exceções específicas do domínio (ADR-0010). A camada HTTP as traduz em respostas."""

from typing import Any


class InfiltroError(Exception):
    """Base das exceções do projeto."""


class ValidationError(InfiltroError):
    """Payload ou valor estruturalmente inválido (HTTP 400).

    ``context`` guarda os identificadores já conhecidos (infiltrômetro, ensaio,
    sequência) para o log, sem o payload completo.
    """

    def __init__(self, message: str, context: dict[str, Any] | None = None):
        super().__init__(message)
        self.context = context or {}


class ConflictError(InfiltroError):
    """Operação incompatível com o estado atual, como um segundo ensaio ativo (HTTP 409)."""
