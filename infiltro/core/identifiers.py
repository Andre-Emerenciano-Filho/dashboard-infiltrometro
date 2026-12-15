"""Formatos de identificadores do contrato v0.

O formato limita IDs a letras, números, ``-`` e ``_`` (1 a 32 caracteres,
começando por letra ou número), o que também os torna seguros como nomes de pasta.
"""

import re
from typing import Any
from uuid import UUID

DEVICE_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
GATEWAY_ID_PATTERN = DEVICE_ID_PATTERN  # mesmo formato para a ESP que repassa as leituras


def is_valid_device_id(value: Any) -> bool:
    """``True`` se ``value`` é um ``infiltrometro_id`` válido."""
    return isinstance(value, str) and DEVICE_ID_PATTERN.fullmatch(value) is not None


def is_valid_gateway_id(value: Any) -> bool:
    """``True`` se ``value`` é um ``gateway_id`` válido."""
    return isinstance(value, str) and GATEWAY_ID_PATTERN.fullmatch(value) is not None


def parse_session_id(value: Any) -> UUID | None:
    """Converte o texto de um ``ensaio_id`` em UUID; ``None`` se não for um UUID em texto."""
    if not isinstance(value, str):
        return None
    try:
        return UUID(value)
    except ValueError:
        return None
