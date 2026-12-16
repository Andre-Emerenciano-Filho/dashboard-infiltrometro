"""Exceções específicas do domínio (ADR-0010). A camada HTTP as traduz em respostas."""

from typing import Any


class InfiltroError(Exception):
    """Base das exceções do projeto. ``context`` identifica a medição ou o pedido no log."""

    context: dict[str, Any] = {}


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

    code = "conflito"


class SessionIntegrityError(ConflictError):
    """Arquivo de um ensaio com defeito ambíguo: exige intervenção do operador (ADR-0008)."""

    code = "ensaio_requer_intervencao"


class StorageError(InfiltroError):
    """Falha de I/O do armazenamento; nada foi confirmado e o reenvio é seguro (HTTP 503)."""

    code = "falha_de_armazenamento"
