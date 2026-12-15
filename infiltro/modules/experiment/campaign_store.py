"""Campanhas em ``dados/_campanha-<campanha_id>.json``, com escrita atômica (ADR-0003).

Arquivos na raiz da pasta de dados, e não numa subpasta ``_campanhas/``, para que
``dados/`` continue contendo só uma pasta por infiltrômetro (comportamento verificado
pelos testes atuais). O prefixo ``_`` não é válido em ID nem em ``ensaio_id``, então
não se confunde com ensaios ou equipamentos. Migra para o armazenamento na A08.
"""

import json
import logging
import os
import tempfile
from pathlib import Path
from uuid import UUID

from infiltro.modules.experiment.models import Campaign

logger = logging.getLogger(__name__)

PREFIX = "_campanha-"


class JsonCampaignStore:
    """Lê e grava campanhas; um arquivo JSON por campanha."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def _path(self, campaign_id: str) -> Path | None:
        """Caminho do JSON, só para UUID canônico (nunca um caminho vindo de fora)."""
        try:
            uid = UUID(str(campaign_id))
        except ValueError:
            return None
        if str(uid) != str(campaign_id):
            return None
        return self.folder / f"{PREFIX}{uid}.json"

    def get(self, campaign_id: str) -> Campaign | None:
        caminho = self._path(campaign_id)
        if caminho is None or not caminho.is_file():
            return None
        return self._load(caminho)

    def list(self) -> list[Campaign]:
        if not self.folder.is_dir():
            return []
        campanhas = (self._load(p) for p in sorted(self.folder.glob(f"{PREFIX}*.json"))
                     if self._path(p.stem.removeprefix(PREFIX)))
        return [c for c in campanhas if c is not None]

    def save(self, campaign: Campaign) -> None:
        """Grava em arquivo temporário, ``fsync`` e ``os.replace`` (nunca deixa JSON pela metade)."""
        caminho = self._path(campaign.campaign_id)
        if caminho is None:
            raise ValueError(f"campanha_id inválido: {campaign.campaign_id!r}")
        self.folder.mkdir(parents=True, exist_ok=True)
        descritor, temporario = tempfile.mkstemp(dir=self.folder, prefix=PREFIX, suffix=".tmp")
        try:
            with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
                json.dump(campaign.to_json(), arquivo, ensure_ascii=False, indent=2)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temporario, caminho)
        except BaseException:
            Path(temporario).unlink(missing_ok=True)
            raise
        try:
            pasta = os.open(self.folder, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(pasta)
        finally:
            os.close(pasta)

    def _load(self, caminho: Path) -> Campaign | None:
        try:
            return Campaign.from_json(json.loads(caminho.read_text(encoding="utf-8")))
        except (OSError, ValueError, KeyError, TypeError) as erro:
            logger.warning("Campanha ignorada: %s ilegível (%s)", caminho.name, erro)
            return None
