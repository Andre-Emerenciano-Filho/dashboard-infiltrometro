"""Consulta incremental (B03): cursor de chegada de um ensaio.

O CSV só cresce, então a posição da linha é a ordem de chegada. O cursor é
``<linhas>-<sequência da última linha>``; se não conferir com o arquivo (cópia
restaurada, ensaio trocado), a série volta do início. O servidor não guarda estado.
"""

from typing import Any

from infiltro.core.exceptions import ValidationError

MAX_LIMIT = 5000


def parse_limit(value: str | None) -> int | None:
    if value is None:
        return None
    if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= MAX_LIMIT:
        raise ValidationError(f"limite deve ser um inteiro entre 1 e {MAX_LIMIT}.")
    return int(value)


def _cursor(rows: list[dict[str, str]], position: int) -> str:
    return f"{position}-{rows[position - 1].get('sequencia', '')}" if position else "0-"


def slice_rows(rows: list[dict[str, str]], cursor: str | None, limit: int) -> tuple[list[dict], dict[str, Any]]:
    """Linhas depois do cursor (no máximo ``limit``) e os campos que descrevem o corte."""
    start, restart = 0, False
    if cursor:
        position = cursor.partition("-")[0]
        if position.isascii() and position.isdigit() and int(position) <= len(rows) \
                and _cursor(rows, int(position)) == cursor:
            start = int(position)
        else:
            restart = True
    end = min(start + limit, len(rows))
    return rows[start:end], {"cursor": _cursor(rows, end), "total": len(rows), "reiniciar": restart}
