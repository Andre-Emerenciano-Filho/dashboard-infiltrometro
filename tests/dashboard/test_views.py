"""Visões geral e individual (A12, A13): pressões e tempo, sem nível nas visualizações novas."""

import pytest

from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.main import create_app


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def cliente(dados):
    return create_app(storage_provider=lambda: dados).test_client()


def abrir(cliente, device):
    return cliente.post("/api/ensaios", json={"infiltrometro_id": device, "gateway_id": "ESP-01"}).json


def enviar(cliente, device, ensaio, **extra):
    assert cliente.post("/api/medicoes", json={
        "infiltrometro_id": device, "ensaio_id": ensaio, "sequencia": 1, "tempo_ms": 0,
        "pressao_ar_kpa": 101.0, "pressao_coluna_agua_kpa": 1.0, **extra}).status_code == 201


def test_painel_vazio_tem_estado_vazio_sem_erro(cliente):
    pagina = cliente.get("/painel").text
    assert 'id="visao-geral"' in pagina and "Nenhuma campanha registrada" in pagina
    assert 'type="module"' in pagina


def test_visao_geral_oferece_csv_geral_da_campanha(cliente):
    aberto = abrir(cliente, "INF-01")
    pagina = cliente.get("/painel").text
    assert f'/api/campanhas/{aberto["campanha_id"]}/csv' in pagina and "Baixar CSV geral" in pagina


def test_nivel_nao_aparece_sem_dado_legado(cliente):
    aberto = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", aberto["ensaio_id"])
    for rota in ("/painel", f"/painel/{aberto['ensaio_id']}", "/painel/infiltrometros/INF-01"):
        assert "Nível" not in cliente.get(rota).text, rota
    individual = cliente.get("/painel/infiltrometros/INF-01").text
    assert f'/api/ensaios/{aberto["ensaio_id"]}/csv' in individual


def test_nivel_gravado_aparece_apenas_como_coluna_legada(cliente):
    aberto = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", aberto["ensaio_id"], nivel_mm=42.0)
    pagina = cliente.get("/painel/infiltrometros/INF-01").text
    assert "Nível (mm, legado)" in pagina and "42.0" in pagina and "grafico-nivel" not in pagina


def test_duplicidade_herdada_e_sinalizada(cliente, dados):
    for _ in range(2):
        dados.criar(COLUNAS, "antigo", infiltrometro="INF-03", origem="equipamento")
    pagina = cliente.get("/painel").text
    assert "Ensaios ativos em duplicidade" in pagina
    assert "Sem campanha (histórico)" in pagina


def test_ensaio_com_arquivo_defeituoso_continua_consultavel(cliente, dados):
    aberto = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", aberto["ensaio_id"])
    caminho = dados.path(aberto["ensaio_id"])
    caminho.write_bytes(caminho.read_bytes().replace(b";101.0;", b";abc;"))
    resposta = cliente.get(f"/api/ensaios/{aberto['ensaio_id']}/medicoes")
    assert resposta.status_code == 200 and resposta.json["medicoes"][0]["pressao_ar_kpa"] == "abc"
