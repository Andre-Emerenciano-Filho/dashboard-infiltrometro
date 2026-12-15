"""Campanhas e ensaios pela API v0 e pelo painel, com armazenamento real temporário (A07)."""

import hashlib

import pytest

from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.transport import InProcessTransport


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def app(dados):
    return create_app(lambda: dados, Settings())


@pytest.fixture
def cliente(app):
    return app.test_client()


def abrir(cliente, infiltrometro, **extra):
    return cliente.post("/api/ensaios", json={"infiltrometro_id": infiltrometro, **extra})


def leitura(ensaio, infiltrometro="INF-01", seq=1, **extra):
    return {"infiltrometro_id": infiltrometro, "ensaio_id": ensaio, "sequencia": seq, "tempo_ms": 0,
            "pressao_ar_kpa": 101.0, "pressao_coluna_agua_kpa": 1.0, **extra}


def test_segundo_ensaio_ativo_pela_api_recebe_409_com_o_id_ativo(cliente):
    primeiro = abrir(cliente, "INF-01")
    assert primeiro.status_code == 201 and primeiro.json["campanha_id"]
    segundo = abrir(cliente, "INF-01")
    assert segundo.status_code == 409 and primeiro.json["ensaio_id"] in segundo.json["erro"]
    cliente.post(f"/api/ensaios/{primeiro.json['ensaio_id']}/encerrar")
    assert abrir(cliente, "INF-01").status_code == 201


def test_ensaios_do_mesmo_gateway_compartilham_a_campanha(cliente, dados):
    a = abrir(cliente, "INF-01", gateway_id="ESP-01", origem="simulado").json
    b = abrir(cliente, "INF-02", gateway_id="ESP-01", origem="simulado").json
    assert a["campanha_id"] == b["campanha_id"]
    esp = cliente.get("/api/gateways/ESP-01").json
    assert esp["campanha_ativa"]["campanha_id"] == a["campanha_id"]
    assert dados.consultar(a["ensaio_id"])["campanha_id"] == a["campanha_id"]
    misto = abrir(cliente, "INF-03", gateway_id="ESP-01", origem="equipamento")
    assert misto.status_code == 409 and not (dados.pasta / "INF-03").exists()


def test_encerrar_gateway_encerra_a_campanha(cliente):
    a = abrir(cliente, "INF-01", gateway_id="ESP-01").json
    abrir(cliente, "INF-02", gateway_id="ESP-01")
    encerrados = cliente.post("/api/gateways/ESP-01/encerrar").json["encerrados"]
    assert len(encerrados) == 2 and a["ensaio_id"] in encerrados
    assert cliente.get("/api/gateways/ESP-01").json["campanha_ativa"] is None
    novo = abrir(cliente, "INF-01", gateway_id="ESP-01").json
    assert novo["campanha_id"] != a["campanha_id"]


def test_pacote_tardio_ou_de_sessao_errada_e_recusado(cliente, dados):
    a = abrir(cliente, "INF-01", gateway_id="ESP-01").json
    b = abrir(cliente, "INF-02", gateway_id="ESP-01").json
    assert cliente.post("/api/medicoes", json=leitura(a["ensaio_id"], gateway_id="ESP-01")).status_code == 201
    errado = cliente.post("/api/medicoes", json=leitura(b["ensaio_id"], "INF-01", gateway_id="ESP-01"))
    assert errado.status_code == 409
    cliente.post(f"/api/ensaios/{a['ensaio_id']}/encerrar")
    tardio = cliente.post("/api/medicoes", json=leitura(a["ensaio_id"], seq=2, gateway_id="ESP-01"))
    assert tardio.status_code == 409
    assert len(dados.ler(a["ensaio_id"])) == 1 and dados.ler(b["ensaio_id"]) == []


def test_ensaio_legado_sem_campanha_continua_visivel_e_intacto(cliente, dados):
    antigo = dados.criar(COLUNAS, "Antigo", infiltrometro="INF-05", origem="equipamento", gateway="ESP-01")
    arquivos = sorted((dados.pasta / "INF-05").iterdir())
    antes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in arquivos}
    abrir(cliente, "INF-01", gateway_id="ESP-01")
    assert dados.consultar(antigo)["campanha_id"] is None
    assert cliente.get("/api/infiltrometros/INF-05").status_code == 200
    assert cliente.get("/painel").status_code == 200
    depois = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in arquivos}
    assert antes == depois
    assert [u["infiltrometro_id"] for u in cliente.get("/api/infiltrometros").json["infiltrometros"]
            if u["infiltrometro_id"].startswith("_")] == []


def test_painel_abre_ensaios_na_campanha_e_recusa_misturar_simulado(cliente, dados):
    resposta = cliente.post("/painel/ensaios", data={"gateway": "ESP-01", "equipamentos": "2", "nome": "Campo"})
    assert resposta.status_code == 303
    campanha = cliente.get("/api/gateways/ESP-01").json["campanha_ativa"]
    assert campanha["nome"] == "Campo" and campanha["origem"] == "equipamento"
    simulacao = cliente.post("/painel/simular", data={"gateway": "ESP-01", "equipamentos": "3", "quantidade": "5"})
    assert simulacao.status_code == 409
    assert not (dados.pasta / "INF-03").exists()


def test_cada_execucao_do_gateway_simulado_e_uma_campanha(app, dados):
    r1 = MockGateway("ESP-01", ["INF-01", "INF-02"], InProcessTransport(app), step_ms=1000).run(2)
    r2 = MockGateway("ESP-01", ["INF-01", "INF-02"], InProcessTransport(app), step_ms=1000).run(2)
    c1 = {dados.consultar(e)["campanha_id"] for e in r1.sessions.values()}
    c2 = {dados.consultar(e)["campanha_id"] for e in r2.sessions.values()}
    assert len(c1) == len(c2) == 1 and c1 != c2
    assert app.test_client().get("/api/gateways/ESP-01").json["campanha_ativa"] is None
