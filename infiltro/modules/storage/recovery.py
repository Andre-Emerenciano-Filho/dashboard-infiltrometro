"""Leitura íntegra e recuperação conservadora de um CSV interrompido (ADR-0008).

Só a cauda sem terminador, curta e decodificável, é removida, e apenas depois de
copiar o arquivo inteiro. Qualquer outro defeito bloqueia o ensaio. Nenhuma
medição é inventada ou corrigida.
"""

import csv
import io
import json
import logging
import math
import os
from datetime import datetime
from pathlib import Path

from infiltro.core.exceptions import SessionIntegrityError, StorageError
from infiltro.modules.storage.atomic import write_bytes_atomic
from infiltro.modules.storage.schema import COLUMNS

logger = logging.getLogger(__name__)

MAX_TAIL = 4096
RECOVERY_FOLDER = "_recuperacao"


def committed_length(content: bytes) -> int:
    """Bytes até o último fim de linha; o que vem depois é escrita incompleta."""
    return content.rfind(b"\n") + 1


def _tail_is_removable(tail: bytes) -> bool:
    if len(tail) > MAX_TAIL:
        return False
    try:
        tail.decode("utf-8")
    except UnicodeDecodeError as erro:
        # Só é plausível o corte no meio do último caractere multibyte.
        return erro.reason == "unexpected end of data" and erro.end == len(tail)
    return True


def parse_rows(content: bytes, session_id: str, device_id: str) -> dict[int, tuple]:
    """Índice ``sequencia → valores`` das linhas completas; defeito levanta ``SessionIntegrityError``."""
    indice: dict[int, tuple] = {}
    try:
        linhas = list(csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), delimiter=";", strict=True))
        for numero, linha in enumerate(linhas[1:], start=2):
            if len(linha) != len(COLUMNS):
                raise ValueError(f"linha {numero} com {len(linha)} colunas")
            campos = dict(zip(COLUMNS, linha, strict=True))
            if campos["infiltrometro_id"] != device_id or campos["ensaio_id"] != session_id:
                raise ValueError(f"linha {numero} pertence a outro equipamento ou ensaio")
            sequencia, tempo = int(campos["sequencia"]), int(campos["tempo_ms"])
            ar, agua = float(campos["pressao_ar_kpa"]), float(campos["pressao_coluna_agua_kpa"])
            nivel = float(campos["nivel_mm"]) if campos["nivel_mm"] != "" else None
            if sequencia < 1 or tempo < 0 or not all(math.isfinite(v) for v in (ar, agua, nivel or 0.0)):
                raise ValueError(f"linha {numero} com valor fora do contrato")
            valores = (tempo, ar, agua, nivel)
            if indice.setdefault(sequencia, valores) != valores:
                raise ValueError(f"sequência {sequencia} repetida com valores diferentes")
    except (UnicodeDecodeError, csv.Error, ValueError) as erro:
        raise SessionIntegrityError(f"Ensaio {session_id} requer intervenção: {erro}.") from erro
    return indice


def find_defect(content: bytes, session_id: str, device_id: str) -> str | None:
    """Defeito das linhas de um CSV do contrato, sem alterar o arquivo (``None``: íntegro ou outro formato)."""
    fim = committed_length(content)
    cabecalho = content[:fim].split(b"\n", 1)[0].decode("utf-8-sig", errors="replace").rstrip("\r")
    if tuple(cabecalho.split(";")) != COLUMNS:
        return None
    try:
        if content[fim:] and not _tail_is_removable(content[fim:]):
            raise SessionIntegrityError(f"Ensaio {session_id} requer intervenção: fim do arquivo ambíguo.")
        parse_rows(content[:fim], session_id, device_id)
    except SessionIntegrityError as erro:
        return str(erro)
    return None


def recover(path: Path, data_folder: Path, session_id: str, device_id: str) -> dict[int, tuple]:
    """Verifica o arquivo do ensaio, remove a cauda incompleta com cópia e devolve o índice."""
    try:
        with path.open("r+b") as arquivo:
            os.fsync(arquivo.fileno())  # o que for indexado precisa estar durável
            content = arquivo.read()
    except OSError as erro:
        raise StorageError(f"Falha ao ler o ensaio {session_id}: {erro}") from erro
    fim = committed_length(content)
    cabecalho = content[:fim].split(b"\n", 1)[0].decode("utf-8-sig", errors="replace").rstrip("\r")
    if tuple(cabecalho.split(";")) != COLUMNS:
        raise SessionIntegrityError(f"Ensaio {session_id} requer intervenção: cabeçalho ausente ou incompleto.")
    cauda = content[fim:]
    if cauda and not _tail_is_removable(cauda):
        raise SessionIntegrityError(f"Ensaio {session_id} requer intervenção: fim do arquivo ambíguo "
                                    f"({len(cauda)} bytes sem terminador).")
    indice = parse_rows(content[:fim], session_id, device_id)
    if cauda:
        _truncate_with_backup(path, data_folder, content, fim, session_id, device_id)
    return indice


def _truncate_with_backup(path: Path, data_folder: Path, content: bytes, cut: int, session_id: str,
                          device_id: str) -> None:
    agora = datetime.now().astimezone()
    pasta = data_folder / RECOVERY_FOLDER / session_id
    nome = agora.strftime("%Y%m%dT%H%M%S%f")
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        write_bytes_atomic(pasta / f"{nome}.csv.orig", content)
        relatorio = {"ensaio_id": session_id, "infiltrometro_id": device_id, "tamanho_original": len(content),
                     "offset_de_corte": cut, "bytes_removidos_hex": content[cut:].hex(),
                     "horario": agora.isoformat(timespec="milliseconds")}
        write_bytes_atomic(pasta / f"{nome}.json", json.dumps(relatorio, indent=2).encode("utf-8"))
        with path.open("r+b") as arquivo:
            arquivo.truncate(cut)
            arquivo.flush()
            os.fsync(arquivo.fileno())
    except OSError as erro:
        raise StorageError(f"Falha na recuperação do ensaio {session_id}: {erro}") from erro
    logger.warning("Recuperação do ensaio %s (infiltrômetro %s): %d bytes incompletos removidos; original em %s",
                   session_id, device_id, len(content) - cut, pasta / f"{nome}.csv.orig")
