"""Dia 2: contrato JSON v0, vínculo infiltrômetro × ensaio e simulador com duas unidades."""

import csv
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import pytest
from werkzeug.serving import make_server

import app
from armazenamento import COLUNAS, EnsaiosCSV
from simulador import SERIES, leitura_simulada, nivel_simulado, simular_varios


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


def iniciar(cliente, infiltrometro="INF-01", **extra):
    resposta = cliente.post("/api/ensaios", json={"infiltrometro_id": infiltrometro, **extra})
    assert resposta.status_code == 201
    return resposta.json["ensaio_id"]


def test_dois_infiltrometros_simultaneos_em_csvs_separados(dados, servidor):
    ensaios = simular_varios(servidor, 20, 0)
    assert set(ensaios) == set(SERIES) and len(set(ensaios.values())) == len(SERIES)
    for infiltrometro, ensaio_id in ensaios.items():
        caminho = dados.pasta / infiltrometro / f"{ensaio_id}.csv"
        assert caminho.is_file() and caminho.with_suffix(".encerrado").exists()
        with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=";")
            assert tuple(leitor.fieldnames) == COLUNAS
            linhas = list(leitor)
        assert [int(r["sequencia"]) for r in linhas] == list(range(1, 21))
        assert {r["infiltrometro_id"] for r in linhas} == {infiltrometro}
        assert {r["ensaio_id"] for r in linhas} == {ensaio_id}
        assert [float(r["nivel_mm"]) for r in linhas] == [nivel_simulado(s, infiltrometro) for s in range(1, 21)]
        assert all(r["recebido_em"] for r in linhas)
        meta = dados.consultar(ensaio_id)
        assert meta["infiltrometro_id"] == infiltrometro and meta["origem"] == "simulado"
    # As séries são diferentes entre os equipamentos.
    assert nivel_simulado(5, "INF-01") != nivel_simulado(5, "INF-02")


def test_vinculo_entre_infiltrometro_e_ensaio(dados):
    cliente = app.app.test_client()
    ensaio_a = iniciar(cliente, "INF-01")
    leitura = leitura_simulada("INF-02", ensaio_a, 1, 0)
    resposta = cliente.post("/api/medicoes", json=leitura)
    assert resposta.status_code == 409 and "não pertence" in resposta.json["erro"]
    outro = dict(leitura_simulada("INF-01", "00000000-0000-4000-8000-000000000000", 1, 0))
    assert cliente.post("/api/medicoes", json=outro).status_code == 404
    assert dados.ler(ensaio_a) == []


def test_duplicatas_concorrentes_lacunas_e_encerramento(dados, monkeypatch):
    cliente = app.app.test_client()
    ensaio = iniciar(cliente)
    leitura = leitura_simulada("INF-01", ensaio, 1, 0)

    def enviar(_):
        return app.app.test_client().post("/api/medicoes", json=leitura).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sorted(pool.map(enviar, range(12))) == [200] * 11 + [201]
    assert len(dados.ler(ensaio)) == 1
    assert cliente.post("/api/medicoes", json=dict(leitura, nivel_mm=1.0)).status_code == 409

    # Sequência 4 chega antes de 2 e 3: grava sem inventar as ausentes.
    resposta = cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 4, 3000))
    assert resposta.status_code == 201 and resposta.json["sequencias_ausentes"] == 2
    assert dados.lacunas(ensaio) == [2, 3]
    assert [r["sequencia"] for r in dados.ler(ensaio)] == ["1", "4"]
    resposta = cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 2, 1000))
    assert resposta.json["sequencias_ausentes"] == 1

    assert cliente.post(f"/api/ensaios/{ensaio}/encerrar").status_code == 200
    monkeypatch.setattr(app, "dados", EnsaiosCSV(dados.pasta))  # simula reinício
    assert enviar(None) == 200
    novo = leitura_simulada("INF-01", ensaio, 3, 2000)
    assert app.app.test_client().post("/api/medicoes", json=novo).status_code == 409


def test_envios_simultaneos_de_dois_ensaios_nao_se_misturam(dados):
    cliente = app.app.test_client()
    ensaios = {i: iniciar(cliente, i) for i in SERIES}
    tarefas = [(i, s) for s in range(1, 51) for i in SERIES]

    def enviar(tarefa):
        i, s = tarefa
        return app.app.test_client().post("/api/medicoes", json=leitura_simulada(i, ensaios[i], s, s * 100)).status_code

    with ThreadPoolExecutor(max_workers=16) as pool:
        assert set(pool.map(enviar, tarefas)) == {201}
    for i, ensaio in ensaios.items():
        linhas = dados.ler(ensaio)
        assert sorted(int(r["sequencia"]) for r in linhas) == list(range(1, 51))
        assert {r["infiltrometro_id"] for r in linhas} == {i}


def test_validacao(dados):
    cliente = app.app.test_client()
    assert cliente.post("/api/ensaios").status_code == 400
    assert cliente.post("/api/ensaios", json={"infiltrometro_id": "../x"}).status_code == 400
    assert cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "origem": "outro"}).status_code == 400
    ensaio = iniciar(cliente)
    leitura = leitura_simulada("INF-01", ensaio, 1, 0)
    sem_nivel = {k: v for k, v in leitura.items() if k != "nivel_mm"}
    for invalido in [{}, dict(leitura, sequencia=True), dict(leitura, sequencia=0), dict(leitura, tempo_ms=-1),
                     dict(leitura, pressao_ar_kpa="101"), dict(leitura, pressao_coluna_agua_kpa=float("inf")),
                     dict(leitura, pressao_ar_kpa=10 ** 400), dict(leitura, nivel_mm=-1),
                     dict(leitura, ensaio_id="abc"), dict(leitura, infiltrometro_id=""),
                     dict(leitura, extra=1), sem_nivel | {"tempo_ms": None}]:
        assert cliente.post("/api/medicoes", json=invalido).status_code == 400, invalido
    assert cliente.post("/api/medicoes", data="texto").status_code == 415
    assert dados.ler(ensaio) == []
    # nivel_mm é opcional: a pressão chega sem conversão para nível.
    assert cliente.post("/api/medicoes", json=sem_nivel).status_code == 201
    assert dados.ler(ensaio)[0]["nivel_mm"] == ""
    assert cliente.post("/api/medicoes", json=sem_nivel).status_code == 200


def test_ensaio_antigo_continua_legivel(dados):
    antigo = dados.criar(("sequencia", "tempo_ms", "nivel_mm"), "Antigo",
                         [{"sequencia": 1, "tempo_ms": 0, "nivel_mm": 100.0}])
    assert dados.consultar(antigo)["nome"] == "Antigo"
    assert any(item["id"] == str(antigo) for item in dados.historico())
    resposta = app.app.test_client().get(f"/painel/{antigo}")
    assert resposta.status_code == 200 and "100.0" in resposta.text
