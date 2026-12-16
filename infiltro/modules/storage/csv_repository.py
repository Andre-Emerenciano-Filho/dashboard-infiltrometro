"""Repositório CSV: ``dados/<infiltrometro_id>/<ensaio_id>.csv`` é a única fonte persistente (ADR-0004).

Ao lado do CSV (dados brutos) ficam ``<ensaio_id>.json`` (metadados) e o marcador
``<ensaio_id>.encerrado``. Ensaios antigos, sem infiltrômetro, continuam em
``dados/<ensaio_id>.csv`` com o nome em ``<ensaio_id>.nome``. Um lock por ensaio
serializa gravação, encerramento e snapshot sem bloquear os demais.
"""

import csv
import io
import json
import logging
import os
import threading
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from infiltro.core.exceptions import ConflictError, SessionIntegrityError, StorageError
from infiltro.core.identifiers import DEVICE_ID_PATTERN, GATEWAY_ID_PATTERN
from infiltro.modules.storage import recovery
from infiltro.modules.storage.atomic import sync_folder, write_bytes_atomic
from infiltro.modules.storage.schema import COLUMNS, CONTRACT

logger = logging.getLogger(__name__)

_TAIL_BLOCK = 8192


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class CsvRepository:
    """Cria, grava, encerra e lê ensaios. Só confirma o que o sistema operacional gravou."""

    def __init__(self, folder: Path, clock: Callable[[], str] = _now):
        self.pasta = Path(folder)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._paths: dict[UUID, Path] = {}
        self._indexes: dict[UUID, dict[int, tuple]] = {}  # reconstruídos do CSV quando preciso
        self._counts: dict[Path, tuple[tuple[int, int], int]] = {}
        self._blocked: set[UUID] = set()
        self._locks: dict[UUID, threading.RLock] = {}
        self._locks_guard = threading.Lock()

    def _lock(self, session_id: UUID) -> threading.RLock:
        with self._locks_guard:
            return self._locks.setdefault(session_id, threading.RLock())

    # ------------------------------------------------------------------ criação e encerramento
    def create(self, columns: Iterable[str], name: str | None = None, rows: Iterable[dict] = (),
               device_id: str | None = None, origin: str | None = None, gateway_id: str | None = None,
               campaign_id: str | None = None) -> UUID:
        columns = tuple(columns)
        if not columns or not all(isinstance(c, str) and c.strip() for c in columns):
            raise ValueError("Informe nomes de colunas preenchidos.")
        if len(set(columns)) != len(columns):
            raise ValueError("Os nomes das colunas devem ser únicos.")
        if device_id is not None and not DEVICE_ID_PATTERN.fullmatch(device_id):
            raise ValueError("ID de infiltrômetro inválido.")
        if gateway_id is not None and (not device_id or not GATEWAY_ID_PATTERN.fullmatch(gateway_id)):
            raise ValueError("ID de gateway inválido ou sem infiltrômetro.")
        session_id = uuid4()
        folder = self.pasta / device_id if device_id else self.pasta
        path = folder / f"{session_id}.csv"
        texto = io.StringIO(newline="")
        escritor = csv.DictWriter(texto, columns, delimiter=";")
        escritor.writeheader()
        escritor.writerows(rows)
        with self._lock(session_id):
            try:
                folder.mkdir(parents=True, exist_ok=True)
                # Metadados antes do CSV: um CSV visível sempre tem o seu vínculo.
                if device_id:
                    meta = {"ensaio_id": str(session_id), "infiltrometro_id": device_id, "nome": name,
                            "origem": origin, "criado_em": self._clock(), "contrato": CONTRACT,
                            "gateway_id": gateway_id}
                    if campaign_id is not None:
                        meta["campanha_id"] = str(campaign_id)  # só nos ensaios novos (ADR-0003)
                    write_bytes_atomic(path.with_suffix(".json"),
                                       json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))
                elif name:
                    write_bytes_atomic(path.with_suffix(".nome"), name.encode("utf-8"))
                write_bytes_atomic(path, texto.getvalue().encode("utf-8-sig"))
            except OSError as erro:
                for sufixo in (".csv", ".json", ".nome"):
                    path.with_suffix(sufixo).unlink(missing_ok=True)
                raise StorageError(f"Falha ao criar o ensaio de {device_id}: {erro}") from erro
            self._paths[session_id] = path
        return session_id

    def close(self, session_id: Any) -> None:
        session_id = UUID(str(session_id))
        with self._lock(session_id):
            path = self.path(session_id)
            try:
                marcador = path.with_suffix(".encerrado")
                marcador.touch()
                sync_folder(marcador.parent)
            except OSError as erro:
                raise StorageError(f"Falha ao encerrar o ensaio {session_id}: {erro}") from erro
            self._indexes.pop(session_id, None)

    # ------------------------------------------------------------------ gravação
    def receive(self, session_id: Any, device_id: str, reading: dict, gateway_id: str | None = None) -> dict:
        """Grava uma leitura já validada; só retorna depois do ``fsync``.

        Retransmissão idêntica não gera linha nova; a mesma sequência com outros
        valores é recusada. ``gateway_id``, se vier, deve ser o do ensaio.
        """
        session_id = UUID(str(session_id))
        with self._lock(session_id):
            path = self.path(session_id)
            descricao = self.describe(path)
            if descricao.get("defeito"):
                raise SessionIntegrityError(descricao["defeito"])
            if descricao["infiltrometro_id"] != device_id:
                raise ConflictError(f"O ensaio {session_id} não pertence ao infiltrômetro {device_id}.")
            if gateway_id is not None and descricao["gateway_id"] != gateway_id:
                raise ConflictError(f"O ensaio {session_id} não está vinculado ao gateway {gateway_id}.")
            indice = self.index(session_id)
            sequencia = reading["sequencia"]
            valores = (reading["tempo_ms"], reading["pressao_ar_kpa"], reading["pressao_coluna_agua_kpa"],
                       reading["nivel_mm"])
            if sequencia in indice:
                if indice[sequencia] != valores:
                    raise ConflictError("Sequência já utilizada com valores diferentes.")
                resultado = {"resultado": "duplicada", "recebido_em": None}
            else:
                if path.with_suffix(".encerrado").exists():
                    raise ConflictError("Ensaio encerrado.")
                recebido_em = self._clock()
                self._append(session_id, path, {**reading, "recebido_em": recebido_em,
                                                "infiltrometro_id": device_id, "ensaio_id": str(session_id)})
                indice[sequencia] = valores
                resultado = {"resultado": "gravada", "recebido_em": recebido_em}
            # Sequências únicas e positivas: o que falta até a maior é lacuna.
            resultado["sequencias_ausentes"] = max(indice) - len(indice)
            return resultado

    def _append(self, session_id: UUID, path: Path, row: dict) -> None:
        texto = io.StringIO(newline="")
        csv.DictWriter(texto, COLUMNS, delimiter=";").writerow(row)
        anterior = None
        try:
            anterior = path.stat().st_size
            with path.open("ab") as arquivo:
                arquivo.write(texto.getvalue().encode("utf-8"))
                arquivo.flush()
                os.fsync(arquivo.fileno())
        except OSError as erro:
            # Sem confirmação: desfaz o que possa ter sido escrito e reindexa no próximo acesso.
            self._indexes.pop(session_id, None)
            if anterior is not None:
                try:
                    os.truncate(path, anterior)
                except OSError:
                    logger.error("Ensaio %s: não foi possível desfazer a escrita que falhou", session_id)
            raise StorageError(f"Falha ao gravar no ensaio {session_id}, sequência {row['sequencia']}: "
                               f"{erro}") from erro

    def index(self, session_id: UUID) -> dict[int, tuple]:
        """Índice de sequências do ensaio; na primeira vez verifica e recupera o arquivo."""
        with self._lock(session_id):
            if session_id not in self._indexes:
                path = self.path(session_id)
                with path.open("rb") as arquivo:
                    cabecalho = arquivo.readline()
                nomes = cabecalho.decode("utf-8-sig", errors="replace").rstrip("\r\n").split(";")
                if cabecalho.endswith(b"\n") and tuple(nomes) != COLUMNS:
                    raise ConflictError("Este ensaio usa um formato de CSV anterior ao contrato atual.")
                try:
                    self._indexes[session_id] = recovery.recover(
                        path, self.pasta, str(session_id), self.describe(path)["infiltrometro_id"])
                except SessionIntegrityError as erro:
                    descricao = self.describe(path)
                    nivel = logging.DEBUG if session_id in self._blocked else logging.ERROR
                    self._blocked.add(session_id)
                    logger.log(nivel, "%s Infiltrômetro %s, campanha %s, arquivo %s", erro,
                               descricao["infiltrometro_id"], descricao["campanha_id"], path)
                    raise
            return self._indexes[session_id]

    def gaps(self, session_id: Any) -> list[int]:
        session_id = UUID(str(session_id))
        with self._lock(session_id):
            indice = self.index(session_id)
            return sorted(set(range(1, max(indice, default=0) + 1)) - set(indice))

    def append_row(self, session_id: Any, row: dict) -> None:
        """Acrescenta uma linha a um CSV de colunas livres (uso anterior ao contrato v0)."""
        with self.path(session_id).open("r+", newline="", encoding="utf-8-sig") as arquivo:
            colunas = next(csv.reader(arquivo, delimiter=";"))
            if set(row) != set(colunas):
                raise ValueError("Os campos da medição devem corresponder às colunas do ensaio.")
            arquivo.seek(0, 2)
            csv.DictWriter(arquivo, colunas, delimiter=";").writerow(row)

    # ------------------------------------------------------------------ leitura
    def path(self, session_id: Any) -> Path:
        """CSV do ensaio; ``FileNotFoundError`` se não existir. Só aceita UUID."""
        session_id = UUID(str(session_id))
        caminho = self._paths.get(session_id)
        if caminho is None or not caminho.exists():
            candidatos = [self.pasta / f"{session_id}.csv", *self.pasta.glob(f"*/{session_id}.csv")]
            caminho = next((c for c in candidatos if c.is_file()), None)
            if caminho is None:
                raise FileNotFoundError(session_id)
            self._paths[session_id] = caminho
        return caminho

    def describe(self, path: Path) -> dict[str, Any]:
        meta_arquivo, nome = path.with_suffix(".json"), path.with_suffix(".nome")
        meta, defeito = {}, None
        try:
            if meta_arquivo.exists():
                meta = json.loads(meta_arquivo.read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    raise ValueError("o conteúdo não é um objeto JSON")
            if not meta.get("nome") and nome.exists():
                meta["nome"] = nome.read_text(encoding="utf-8")
        except (OSError, ValueError) as erro:
            # O equipamento ainda é conhecido pela pasta; o ensaio aparece e não recebe leituras.
            pasta = path.parent.name if path.parent != self.pasta else ""
            meta = {"infiltrometro_id": pasta if DEVICE_ID_PATTERN.fullmatch(pasta) else None}
            defeito = f"Ensaio {path.stem} requer intervenção: metadados ilegíveis ({meta_arquivo.name})."
            logger.debug("%s %s", defeito, erro)
        descricao = {"id": path.stem, "nome": meta.get("nome") or "Ensaio",
                "infiltrometro_id": meta.get("infiltrometro_id"), "origem": meta.get("origem"),
                "gateway_id": meta.get("gateway_id"), "campanha_id": meta.get("campanha_id"),
                "encerrado": path.with_suffix(".encerrado").exists(), "criado_em": meta.get("criado_em")}
        return {**descricao, "defeito": defeito} if defeito else descricao

    def snapshot(self, session_id: Any) -> bytes:
        """Bytes das linhas completas do ensaio num instante (nunca uma linha pela metade)."""
        return self.snapshot_many([session_id])[UUID(str(session_id))]

    def snapshot_many(self, session_ids: Iterable[Any]) -> dict[UUID, bytes]:
        """Corte consistente de vários ensaios (ADR-0004).

        Os locks são tomados em ordem de ``ensaio_id`` (sem *deadlock*) só para medir
        cada arquivo; como eles só crescem, o trecho medido é lido depois, sem bloqueio.
        """
        ids = sorted({UUID(str(i)) for i in session_ids}, key=str)
        locks = [self._lock(i) for i in ids]
        for lock in locks:
            lock.acquire()
        try:
            sizes = {i: self.path(i).stat().st_size for i in ids}
        finally:
            for lock in reversed(locks):
                lock.release()
        conteudos = {}
        for i in ids:
            with self.path(i).open("rb") as arquivo:
                content = arquivo.read(sizes[i])
            conteudos[i] = content[:recovery.committed_length(content)]
        return conteudos

    def read(self, session_id: Any) -> list[dict[str, str]]:
        texto = self.snapshot(session_id).decode("utf-8-sig", errors="replace")
        return list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))

    def raw_export(self, session_id: Any) -> bytes:
        content = self.snapshot(session_id)
        if content.count(b"\n") < 2:
            raise ConflictError("Este ensaio ainda não tem medições para exportar.")
        return content

    def defect(self, session_id: UUID, path: Path, description: dict[str, Any], content: bytes) -> str | None:
        """Motivo para o operador intervir neste ensaio, ou ``None``. Não altera o arquivo."""
        if description.get("defeito"):
            return description["defeito"]
        dispositivo = description["infiltrometro_id"]
        if not dispositivo or session_id in self._indexes:  # legado, ou já verificado e em gravação
            return None
        return recovery.find_defect(content, str(session_id), dispositivo)

    def consult(self, session_id: Any) -> dict[str, Any]:
        session_id = UUID(str(session_id))
        with self._lock(session_id):
            path = self.path(session_id)
            descricao = self.describe(path)
            defeito = self.defect(session_id, path, descricao, path.read_bytes())
            return {**descricao, "linhas": self.read(session_id), **({"defeito": defeito} if defeito else {})}

    def history(self) -> list[dict[str, Any]]:
        ensaios = []
        for caminho in [*self.pasta.glob("*.csv"), *self.pasta.glob("*/*.csv")]:
            if caminho.parent != self.pasta and caminho.parent.name.startswith("_"):
                continue  # pastas internas (_recuperacao) não são infiltrômetros
            try:
                session_id = UUID(caminho.stem)
            except ValueError:
                continue
            if caminho.stem != str(session_id):
                continue
            with self._lock(session_id):
                if not caminho.is_file():
                    continue
                estado = caminho.stat()
                descricao = self.describe(caminho)
                quantidade, defeito = self._inspect(session_id, caminho, descricao, estado)
                ensaios.append({**descricao, "quantidade": quantidade, **({"defeito": defeito} if defeito else {}),
                                "gravacao": datetime.fromtimestamp(estado.st_mtime)})
        return sorted(ensaios, key=lambda item: item["gravacao"], reverse=True)

    def _inspect(self, session_id: UUID, path: Path, description: dict[str, Any],
                 state: os.stat_result) -> tuple[int, str | None]:
        """Linhas completas e defeito do CSV, em cache enquanto tamanho e ``mtime`` não mudam."""
        chave = (state.st_size, state.st_mtime_ns)
        guardado = self._counts.get(path)
        if guardado is None or guardado[0] != chave:
            try:
                content = path.read_bytes()
                texto = content[:recovery.committed_length(content)].decode("utf-8-sig", errors="replace")
                quantidade = sum(1 for _ in csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))
                defeito = self.defect(session_id, path, description, content)
            except (OSError, csv.Error) as erro:
                quantidade, defeito = 0, f"Ensaio {session_id} requer intervenção: arquivo ilegível ({erro})."
            guardado = (chave, quantidade, defeito)
            self._counts[path] = guardado
        return guardado[1], description.get("defeito") or guardado[2]

    def tail_of(self, path: Path, quantity: int = 6) -> list[dict[str, str]]:
        """Últimas linhas completas do CSV, sem ler o arquivo inteiro."""
        with path.open("rb") as arquivo:
            cabecalho = arquivo.readline().decode("utf-8-sig", errors="replace").rstrip("\r\n")
            inicio = arquivo.tell()
            tamanho = arquivo.seek(0, 2)
            bloco = min(tamanho - inicio, _TAIL_BLOCK)
            arquivo.seek(tamanho - bloco)
            content = arquivo.read(bloco)
        linhas = content[:recovery.committed_length(content)].decode("utf-8", errors="replace").splitlines()
        if bloco < tamanho - inicio:
            linhas = linhas[1:]  # primeira linha do bloco pode estar cortada
        linhas = [linha for linha in linhas if linha.strip()][-quantity:]
        return list(csv.DictReader(linhas, fieldnames=next(csv.reader([cabecalho], delimiter=";")),
                                   delimiter=";"))

    def tail(self, session_id: Any, quantity: int = 6) -> list[dict[str, str]]:
        session_id = UUID(str(session_id))
        with self._lock(session_id):
            return self.tail_of(self.path(session_id), quantity)
