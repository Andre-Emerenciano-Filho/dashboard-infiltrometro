"""MockGateway pela API real: mesmo caminho de validação e gravação do hardware (A05).

O ponto a ponto com ``DataRouter`` fica para a A09; aqui o mock passa pelas
rotas ``/api`` atuais, em processo (``InProcessTransport``) ou por HTTP real.
"""

import csv
import subprocess
import sys
from pathlib import Path
from threading import Thread

import pytest
from werkzeug.serving import make_server

import app
from armazenamento import EnsaiosCSV
from infiltro.modules.gateway.mock_gateway import FaultScenario, MockGateway
from infiltro.modules.gateway.series import default_device_ids
from infiltro.modules.gateway.transport import HttpTransport, InProcessTransport

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def dados(tmp_path, monkeypatch):
    storage = EnsaiosCSV(tmp_path)
    monkeypatch.setattr(app, "dados", storage)
    return storage


@pytest.fixture
def servidor(dados):
    srv = make_server("127.0.0.1", 0, app.app, threaded=True)
    thread = Thread(target=srv.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    thread.join()
    srv.server_close()


def linhas(dados, infiltrometro, ensaio):
    with (dados.pasta / infiltrometro / f"{ensaio}.csv").open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def sem_ids_volateis(dados, sessoes):
    return {i: [{k: v for k, v in r.items() if k not in ("recebido_em", "ensaio_id")}
                for r in linhas(dados, i, e)] for i, e in sessoes.items()}


def test_cinco_infiltrometros_em_csvs_separados_sem_nivel(dados):
    devices = default_device_ids(5)
    resultado = MockGateway("ESP-01", devices, InProcessTransport(app.app), step_ms=1000).run(4)
    for infiltrometro, ensaio in resultado.sessions.items():
        registros = linhas(dados, infiltrometro, ensaio)
        assert [int(r["sequencia"]) for r in registros] == [1, 2, 3, 4]
        assert {r["infiltrometro_id"] for r in registros} == {infiltrometro}
        assert {r["nivel_mm"] for r in registros} == {""}
        assert (dados.pasta / infiltrometro / f"{ensaio}.encerrado").exists()
        meta = dados.consultar(ensaio)
        assert meta["origem"] == "simulado" and meta["gateway_id"] == "ESP-01"


def test_falhas_simuladas_nao_duplicam_nem_misturam(dados):
    cenario = FaultScenario(resent={"INF-01": frozenset({1, 2})}, dropped={"INF-02": frozenset({2})},
                            delayed={"INF-03": frozenset({1})})
    resultado = MockGateway("ESP-01", default_device_ids(3), InProcessTransport(app.app), step_ms=1000,
                            scenario=cenario).run(3)
    assert resultado.results["INF-01"]["duplicada"] == 2
    seqs = {i: [int(r["sequencia"]) for r in linhas(dados, i, e)] for i, e in resultado.sessions.items()}
    assert seqs == {"INF-01": [1, 2, 3], "INF-02": [1, 3], "INF-03": [2, 1, 3]}


def test_mesmo_resultado_em_processo_e_por_http(dados, servidor, tmp_path):
    devices = default_device_ids(4)
    com_http = MockGateway("ESP-01", devices, HttpTransport(servidor), step_ms=500).run(3)
    esperado = sem_ids_volateis(dados, com_http.sessions)
    outro = EnsaiosCSV(tmp_path / "outro")
    app.dados = outro  # monkeypatch da fixture restaura no fim
    em_processo = MockGateway("ESP-01", devices, InProcessTransport(app.app), step_ms=500).run(3)
    assert sem_ids_volateis(outro, em_processo.sessions) == esperado


def test_linha_de_comando_com_cinco_equipamentos_gerados(dados, servidor):
    comando = [sys.executable, str(RAIZ / "simulador.py"), "--url", servidor, "--total", "5",
               "--quantidade", "2", "--intervalo", "0", "--seed", "3"]
    saida = subprocess.run(comando, capture_output=True, text=True, cwd=RAIZ, timeout=60)
    assert saida.returncode == 0, saida.stderr
    for infiltrometro in default_device_ids(5):
        (ensaio,) = dados.infiltrometro(infiltrometro)["lista_ensaios"]
        assert ensaio["quantidade"] == 2 and ensaio["encerrado"]


def test_linha_de_comando_recusa_total_invalido():
    comando = [sys.executable, str(RAIZ / "simulador.py"), "--url", "http://127.0.0.1:9", "--quantidade", "1"]
    for extra in (["--total", "0"], ["--total", "3", "--equipamentos", "2"], ["--infiltrometros", "../x"]):
        assert subprocess.run(comando + extra, capture_output=True, text=True, cwd=RAIZ).returncode == 2
