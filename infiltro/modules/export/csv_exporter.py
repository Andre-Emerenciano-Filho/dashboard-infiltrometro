"""Projeções de análise: CSV individual e CSV geral da campanha. Nada é gravado em disco.

Os valores saem com o **texto exato** do CSV interno; números só são lidos para
ordenar. O geral é montado a partir de um corte consistente dos individuais.
"""

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol

from infiltro.core.exceptions import SessionIntegrityError
from infiltro.modules.devices.device import natural_key
from infiltro.modules.experiment.models import Campaign

INDIVIDUAL_COLUMNS = ("tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")
GENERAL_COLUMNS = ("infiltrometro_id", *INDIVIDUAL_COLUMNS)


class ExportRepository(Protocol):
    """Leitura de que o exportador precisa."""

    def history(self) -> list[dict[str, Any]]: ...

    def index(self, session_id: Any) -> dict[int, tuple]: ...

    def describe(self, path: Any) -> dict[str, Any]: ...

    def path(self, session_id: Any) -> Any: ...

    def snapshot_many(self, session_ids: Iterable[Any]) -> dict[Any, bytes]: ...


@dataclass(frozen=True)
class ExportFile:
    filename: str
    content: bytes


def _rows(content: bytes) -> list[dict[str, str]]:
    """Linhas do snapshot, em ordem de ``tempo_ms`` e ``sequencia``, com o texto original."""
    linhas = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""), delimiter=";")
    return sorted(linhas, key=lambda r: (int(r["tempo_ms"]), int(r["sequencia"])))


def _csv(columns: tuple[str, ...], rows: Iterable[dict[str, str]]) -> bytes:
    texto = io.StringIO(newline="")
    escritor = csv.DictWriter(texto, columns, delimiter=";", extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(rows)
    return texto.getvalue().encode("utf-8-sig")


class CsvExporter:
    """Consulta o armazenamento e devolve arquivos prontos para download."""

    def __init__(self, repository: ExportRepository):
        self._repo = repository

    def individual(self, session_id: Any) -> ExportFile:
        self._repo.index(session_id)  # recusa formato legado e arquivo que exige intervenção
        descricao = self._repo.describe(self._repo.path(session_id))
        (conteudo,) = self._repo.snapshot_many([session_id]).values()
        nome = f"{descricao['infiltrometro_id']}_{descricao['id']}_simplificado.csv"
        return ExportFile(nome, _csv(INDIVIDUAL_COLUMNS, _rows(conteudo)))

    def general(self, campaign: Campaign) -> ExportFile:
        """Ordem: ``infiltrometro_id``, ensaio (ordem de abertura), ``tempo_ms``, ``sequencia``."""
        linhas = [{**linha, "infiltrometro_id": ensaio["infiltrometro_id"]}
                  for ensaio, ensaio_linhas in self.sessions_with_rows(campaign) for linha in ensaio_linhas]
        return ExportFile(f"campanha_{campaign.campaign_id}_geral.csv", _csv(GENERAL_COLUMNS, linhas))

    def campaign_sessions(self, campaign_id: str) -> list[dict[str, Any]]:
        ensaios = [s for s in self._repo.history() if s["campanha_id"] == campaign_id]
        return sorted(ensaios, key=lambda s: (natural_key(s["infiltrometro_id"]), s["criado_em"] or "", s["id"]))

    def sessions_with_rows(self, campaign: Campaign, strict: bool = True,
                           ) -> list[tuple[dict[str, Any], list[dict[str, str]]]]:
        """Ensaios da campanha com as linhas de um mesmo corte.

        Com ``strict`` (exportação), um ensaio defeituoso recusa tudo; sem ele (visão
        geral), os demais seguem e o defeituoso volta com ``defeito`` para o operador.
        """
        ensaios = self.campaign_sessions(campaign.campaign_id)
        for ensaio in ensaios:
            try:
                self._repo.index(ensaio["id"])  # nenhum ensaio é omitido em silêncio
            except SessionIntegrityError as erro:
                if strict:
                    raise
                ensaio["defeito"] = str(erro)
        conteudos = {str(i): c for i, c in self._repo.snapshot_many([s["id"] for s in ensaios]).items()}
        return [(ensaio, _rows(conteudos[ensaio["id"]])) for ensaio in ensaios]
