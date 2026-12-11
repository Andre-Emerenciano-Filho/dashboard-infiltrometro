from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import pytest
from werkzeug.serving import make_server

import app
from armazenamento import EnsaiosCSV
from simulador import simular


@pytest.fixture
def dados(tmp_path, monkeypatch):
    storage = EnsaiosCSV(tmp_path)
    monkeypatch.setattr(app, "dados", storage)
    return storage


def test_simulador_http(dados):
    servidor = make_server("127.0.0.1", 0, app.app, threaded=True)
    thread = Thread(target=servidor.serve_forever)
    thread.start()
    try:
        identificador = simular(f"http://127.0.0.1:{servidor.server_port}", 5, 0)
    finally:
        servidor.shutdown()
        thread.join()
        servidor.server_close()
    linhas = dados.ler(identificador)
    assert [int(r["sequencia"]) for r in linhas] == list(range(1, 6))
    assert [float(r["nivel_mm"]) for r in linhas] == [100, 99.5, 99, 98.5, 98]
    assert (dados.pasta / f"{identificador}.encerrado").exists()


def test_reenvios_e_encerramento(dados, monkeypatch):
    cliente = app.app.test_client()
    identificador = cliente.post("/api/ensaios").json["ensaio_id"]
    base = f"/api/ensaios/{identificador}"
    rota = base + "/medicoes"
    linha = dict(sequencia=1, tempo_ms=0, nivel_mm=30)

    def enviar(_):
        return app.app.test_client().post(rota, json=linha).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sorted(pool.map(enviar, range(12))) == [200] * 11 + [201]
    assert len(dados.ler(identificador)) == 1
    assert cliente.post(rota, json=dict(linha, nivel_mm=31)).status_code == 409
    assert cliente.post(base + "/encerrar").status_code == 200
    monkeypatch.setattr(app, "dados", EnsaiosCSV(dados.pasta))
    assert enviar(None) == 200
    assert cliente.post(rota, json=dict(linha, sequencia=2)).status_code == 409


def test_validacao(dados):
    cliente = app.app.test_client()
    identificador = cliente.post("/api/ensaios").json["ensaio_id"]
    rota = f"/api/ensaios/{identificador}/medicoes"
    linha = dict(sequencia=1, tempo_ms=0, nivel_mm=30)
    for invalido in [{}, dict(linha, sequencia=True), dict(linha, tempo_ms=-1),
                     dict(linha, nivel_mm="30"), dict(linha, nivel_mm=float("inf"))]:
        assert cliente.post(rota, json=invalido).status_code == 400
    assert cliente.post(rota, data="texto").status_code == 415
    assert cliente.post("/api/ensaios/invalido/medicoes", json=linha).status_code == 404
    assert dados.ler(identificador) == []
