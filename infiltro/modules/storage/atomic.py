"""Escrita durável: arquivo temporário, ``fsync``, ``os.replace`` e ``fsync`` da pasta."""

import os
import tempfile
from pathlib import Path


def sync_folder(folder: Path) -> None:
    """Persiste as entradas da pasta; ignorado onde abrir pasta não é permitido (Windows)."""
    try:
        descritor = os.open(folder, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descritor)
    finally:
        os.close(descritor)


def write_bytes_atomic(path: Path, content: bytes, prefix: str = ".tmp-") -> None:
    """Grava o arquivo inteiro ou nada: nunca deixa conteúdo pela metade em ``path``."""
    descritor, temporario = tempfile.mkstemp(dir=path.parent, prefix=prefix, suffix=".tmp")
    try:
        with os.fdopen(descritor, "wb") as arquivo:
            arquivo.write(content)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, path)
    except BaseException:
        Path(temporario).unlink(missing_ok=True)
        raise
    sync_folder(path.parent)
