"""B01: origem das medições, do formulário à tela; simulações novas sem ``nivel_mm``."""

import sys
from threading import Thread

import pytest
from werkzeug.serving import make_server

import simulador
from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.main import create_app

SELO_SIMULADO = '<span class="selo">Dados simulados</span>'


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def app(dados):
    return create_app(storage_provider=lambda: dados)


def conferir_simulacao(dados, esperados):
    ensaios = dados.historico()
    assert sorted(e["infiltrometro_id"] for e in ensaios) == esperados
    for ensaio in ensaios:
        assert ensaio["origem"] == "simulado"
        linhas = dados.ler(ensaio["id"])
        assert linhas and all(linha["nivel_mm"] == "" for linha in linhas)
        assert all(linha["pressao_ar_kpa"] and linha["pressao_coluna_agua_kpa"] for linha in linhas)


def test_simulacao_do_painel_so_tempo_e_pressoes_e_nunca_como_coleta_real(app, dados):
    cliente = app.test_client()
    cliente.post("/painel/simular", data={"infiltrometros": "INF-01, INF-05", "quantidade": "5"})
    conferir_simulacao(dados, ["INF-01", "INF-05"])
    for ensaio in dados.historico():
        pagina = cliente.get(f"/painel/{ensaio['id']}").text
        assert "Dados simulados" in pagina and "Nível" not in pagina
    assert {c["origem"] for c in cliente.get("/api/campanhas").json["campanhas"]} == {"simulado"}


@pytest.mark.parametrize("modo", [["--sem-gateway"], ["--gateway", "ESP-01"]])
def test_simulacao_da_linha_de_comando_so_tempo_e_pressoes(app, dados, monkeypatch, modo):
    servidor = make_server("127.0.0.1", 0, app, threaded=True)
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        monkeypatch.setattr(sys, "argv", ["simulador.py", "--url", f"http://127.0.0.1:{servidor.server_port}",
                                          "--equipamentos", "2", "--quantidade", "3", "--intervalo", "0", *modo])
        simulador.main()
    finally:
        servidor.shutdown()
        servidor.server_close()
    conferir_simulacao(dados, ["INF-01", "INF-02"])


def test_historico_sem_origem_e_identificado_sem_reclassificar(app, dados):
    ensaio = dados.criar(COLUNAS, "antigo", infiltrometro="INF-03")
    cliente = app.test_client()
    for rota in ("/painel", f"/painel/{ensaio}", "/painel/infiltrometros/INF-03"):
        pagina = cliente.get(rota).text
        assert "Origem não identificada" in pagina and SELO_SIMULADO not in pagina, rota
    assert dados.consultar(ensaio)["origem"] is None


def test_coleta_de_equipamento_nao_herda_o_selo_de_simulacao_anterior(app, dados):
    cliente = app.test_client()
    cliente.post("/painel/simular", data={"infiltrometros": "INF-02", "quantidade": "5"})
    real = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-02", "origem": "equipamento"}).json
    pagina = cliente.get(f"/painel/infiltrometros/INF-02?ensaio={real['ensaio_id']}").text
    assert SELO_SIMULADO not in pagina and "Origem não identificada" not in pagina
