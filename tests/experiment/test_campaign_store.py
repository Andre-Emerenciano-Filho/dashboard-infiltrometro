"""Campanhas em dados/_campanha-<id>.json, gravadas de forma atômica (ADR-0003)."""

import json
import logging

from infiltro.modules.experiment.campaign_store import JsonCampaignStore
from infiltro.modules.experiment.models import Campaign


def campanha(cid="00000000-0000-4000-8000-000000000001", **extra):
    base = dict(campaign_id=cid, name="Parcela A", gateway_id="ESP-01", origin="equipamento",
                created_at="2026-12-15T12:00:00.000-03:00", created_by="painel")
    return Campaign(**{**base, **extra})


def test_grava_le_e_atualiza(tmp_path):
    loja = JsonCampaignStore(tmp_path / "dados")
    assert loja.list() == [] and not (tmp_path / "dados").exists()
    c = campanha()
    loja.save(c)
    assert loja.get(c.campaign_id) == c and loja.list() == [c]
    fechada = c.close("2026-12-15T13:00:00.000-03:00")
    loja.save(fechada)
    dados = json.loads((tmp_path / "dados" / f"_campanha-{c.campaign_id}.json").read_text(encoding="utf-8"))
    assert dados["campanha_id"] == c.campaign_id and dados["encerrada_em"] == "2026-12-15T13:00:00.000-03:00"
    assert not list((tmp_path / "dados").glob("*.tmp"))


def test_id_invalido_nao_vira_caminho(tmp_path):
    loja = JsonCampaignStore(tmp_path / "dados")
    assert loja.get("../../etc/passwd") is None and loja.get("x") is None


def test_arquivo_corrompido_e_ignorado_com_aviso(tmp_path, caplog):
    loja = JsonCampaignStore(tmp_path / "dados")
    loja.save(campanha())
    (tmp_path / "dados" / "_campanha-00000000-0000-4000-8000-000000000002.json").write_text("{", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert [c.campaign_id for c in loja.list()] == ["00000000-0000-4000-8000-000000000001"]
    assert "000000000002" in caplog.text
