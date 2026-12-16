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
from infiltro.modules.storage.schema import COLUMNS
from infiltro.modules.experiment.models import Campaign

INDIVIDUAL_COLUMNS = ("tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")
GENERAL_COLUMNS = ("infiltrometro_id", *INDIVIDUAL_COLUMNS)
# Bruto geral (C06): colunas v0 do arquivo interno, na mesma ordem, e o contexto dos metadados.
RAW_COLUMNS = COLUMNS
RAW_GENERAL_COLUMNS = (*RAW_COLUMNS, "campanha_id", "gateway_id", "origem")
FILE_PREFIX = {"simulado": "simulado", "equipamento": "real"}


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


def _arrival_rows(content: bytes, errors: str = "strict") -> list[dict[str, str]]:
    """Linhas do snapshot na ordem de chegada (a do arquivo), com o texto original."""
    texto = content.decode("utf-8-sig", errors=errors)
    return list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))


def _rows(content: bytes) -> list[dict[str, str]]:
    """Linhas do snapshot, em ordem de ``tempo_ms`` e ``sequencia``, com o texto original."""
    try:
        return sorted(_arrival_rows(content), key=lambda r: (int(r["tempo_ms"]), int(r["sequencia"])))
    except (TypeError, ValueError) as erro:  # arquivo alterado depois de verificado
        raise SessionIntegrityError("Há uma linha sem tempo ou sequência legível: o ensaio requer intervenção. "
                                    "O arquivo bruto continua disponível.") from erro


def _rows_for_view(content: bytes) -> list[dict[str, str]]:
    """Como ``_rows``, mas uma linha sem tempo legível vai para o fim em vez de interromper a leitura.

    Só para a visão geral: os arquivos exportados continuam recusando o que não dá para ordenar.
    """
    def chave(row: dict[str, str]) -> tuple[int, int, int]:
        try:
            return 0, int(row["tempo_ms"]), int(row["sequencia"])
        except (TypeError, ValueError):
            return 1, 0, 0

    return sorted(_arrival_rows(content, errors="replace"), key=chave)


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

    def general_raw(self, campaign: Campaign) -> ExportFile:
        """Bruto consolidado: cada linha persistida dos individuais, com o texto original, uma vez.

        Ensaios na ordem do geral simplificado; dentro de cada ensaio, a ordem de chegada do bruto
        individual, para que a projeção de um ensaio seja idêntica ao arquivo dele. ``campanha_id``,
        ``gateway_id`` e ``origem`` vêm dos metadados do ensaio; o que não estiver gravado fica vazio.
        """
        linhas = [{**linha, "campanha_id": campaign.campaign_id, "gateway_id": ensaio["gateway_id"] or "",
                   "origem": ensaio["origem"] or ""}
                  for ensaio, ensaio_linhas in self.sessions_with_rows(campaign, order=_arrival_rows)
                  for linha in ensaio_linhas]
        prefixo = FILE_PREFIX.get(campaign.origin, "origem_desconhecida")
        return ExportFile(f"{prefixo}_campanha_{campaign.campaign_id}_geral_bruto.csv",
                          _csv(RAW_GENERAL_COLUMNS, linhas))

    def campaign_sessions(self, campaign_id: str) -> list[dict[str, Any]]:
        ensaios = [s for s in self._repo.history() if s["campanha_id"] == campaign_id]
        return sorted(ensaios, key=lambda s: (natural_key(s["infiltrometro_id"]), s["criado_em"] or "", s["id"]))

    def sessions_with_rows(self, campaign: Campaign, strict: bool = True, order=None,
                           ) -> list[tuple[dict[str, Any], list[dict[str, str]]]]:
        """Ensaios da campanha com as linhas de um mesmo corte.

        Com ``strict`` (exportação), um ensaio defeituoso recusa tudo; sem ele (visão
        geral), os demais seguem e o defeituoso volta com ``defeito`` para o operador.
        """
        ensaios = self.campaign_sessions(campaign.campaign_id)
        ausentes = sorted(set(campaign.sessions) - {e["id"] for e in ensaios})
        if strict and ausentes:
            raise SessionIntegrityError(
                "O consolidado sairia incompleto: ensaio(s) desta coleta sem arquivo ou metadados legíveis: "
                f"{', '.join(ausentes)}. Os downloads individuais íntegros continuam disponíveis.")
        for ensaio in ensaios:
            try:
                self._repo.index(ensaio["id"])  # nenhum ensaio é omitido em silêncio
            except SessionIntegrityError as erro:
                if strict:
                    raise
                ensaio["defeito"] = str(erro)
        conteudos = {str(i): c for i, c in self._repo.snapshot_many([s["id"] for s in ensaios]).items()}
        order = order or (_rows if strict else _rows_for_view)
        return [(ensaio, order(conteudos[ensaio["id"]])) for ensaio in ensaios]
