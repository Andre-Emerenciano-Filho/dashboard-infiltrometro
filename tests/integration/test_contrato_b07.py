"""B07: os exemplos do contrato de integração respondem como o documento diz."""

import json
import re
from pathlib import Path

from armazenamento import EnsaiosCSV
from infiltro.main import create_app

DOCUMENTO = Path(__file__).resolve().parents[2] / "docs" / "integracao" / "integration_contract.md"


def test_exemplos_do_contrato_de_integracao(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    cliente = create_app(storage_provider=lambda: dados).test_client()
    ensaio = cliente.post("/api/ensaios", json={
        "infiltrometro_id": "INF-01", "gateway_id": "ESP-01", "origem": "equipamento"}).json["ensaio_id"]
    descoberta = cliente.get("/api/gateways/ESP-01").json
    assert [(e["infiltrometro_id"], e["ensaio_id"]) for e in descoberta["ensaios_ativos"]] == [("INF-01", ensaio)]
    assert descoberta["campanha_ativa"]["origem"] == "equipamento"

    bloco = re.search(r"<!-- exemplos -->\n```json\n(.*?)\n```", DOCUMENTO.read_text(encoding="utf-8"), re.S)[1]
    exemplos = json.loads(bloco.replace("<ensaio_id>", ensaio))
    for exemplo in exemplos:
        resposta = cliente.post("/api/medicoes", json=exemplo["corpo"])
        assert resposta.status_code == exemplo["status"], (exemplo["caso"], resposta.json)
    assert [r["sequencia"] for r in dados.consultar(ensaio)["linhas"]] == ["2", "1"]
