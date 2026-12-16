"""Manutenção corretiva pós-auditoria: encerramento, formulário antigo, threads, inicialização e ocupação."""

import logging
import threading
import time

import pytest

from armazenamento import EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from infiltro.modules.gateway.mock_inventory import parse_layout
from infiltro.modules.gateway.simulation_runner import SimulationRunner


@pytest.fixture
def ambiente(tmp_path):
    threads: list[threading.Thread] = []
    dados = EnsaiosCSV(tmp_path)
    ajustes = Settings(gateways=("ESP-01", "ESP-02"),
                       simulated_inventory=parse_layout("ESP-01:5:0,ESP-02:5:0"))
    app = create_app(lambda: dados, ajustes, simulations=threads)
    yield app, app.test_client(), dados, threads
    app.extensions["infiltro"].simulation_runner.cancel_all()


def iniciar(cliente, ids=("INF-01",), envio="agora", gateway="ESP-01", **extra):
    return cliente.post("/painel/simular", data={"selecao": "cartoes", "gateway": gateway, "infiltrometro": list(ids),
                                                 "quantidade": "5", "envio": envio, "nome": "N", **extra})


def campanha_de(resposta):
    return resposta.location.rsplit("/", 1)[1]


def test_rota_antiga_de_encerramento_avisa_a_descontinuacao(ambiente, caplog):
    _app, cliente, _dados, _threads = ambiente
    campanha = campanha_de(iniciar(cliente, envio="tempo-real"))
    with caplog.at_level(logging.WARNING):
        resposta = cliente.post("/api/gateways/ESP-01/encerrar")
    assert resposta.status_code == 200 and set(resposta.json) == {"gateway_id", "encerrados"}  # contrato igual
    assert resposta.headers["Deprecation"].startswith("@")
    assert f"/api/campanhas/{campanha}/encerrar" in resposta.headers["Link"]
    assert "descontinuada" in caplog.text


def test_formulario_antigo_nao_entra_na_coleta_ativa(ambiente):
    _app, cliente, dados, _threads = ambiente
    campanha = campanha_de(iniciar(cliente, ["INF-02"], envio="tempo-real"))
    antes = len(dados.historico())
    recusa = cliente.post("/painel/simular", data={"quantidade": "5", "gateway": "ESP-01"})
    assert recusa.status_code == 409 and "em andamento" in recusa.json["erro"]
    assert len(dados.historico()) == antes
    assert cliente.get(f"/api/campanhas/{campanha}").json["ativa"]


def test_runner_nao_guarda_threads_terminadas():
    threads: list[threading.Thread] = []
    runner = SimulationRunner(threads, max_active=2)
    soltar = threading.Event()
    viva = runner.start("viva", lambda parar: soltar.wait(5))
    for n in range(5):
        runner.start(f"curta-{n}", lambda parar: None).join(2)
    assert threads == [viva] and runner.active() == 1
    soltar.set()
    viva.join(2)
    assert threads == []


def test_encerrar_durante_a_inicializacao_nao_deixa_simulacao_enviando(ambiente, caplog, monkeypatch):
    app, cliente, dados, threads = ambiente
    runner = app.extensions["infiltro"].simulation_runner
    abertos, partir = threading.Event(), threading.Event()
    original = runner.start

    def lento(label, work):
        abertos.set()  # ensaios já gravados, thread ainda não registrada
        partir.wait(5)
        return original(label, work)

    monkeypatch.setattr(runner, "start", lento)
    inicio = threading.Thread(target=iniciar, args=(app.test_client(), ["INF-01"], "tempo-real"))
    inicio.start()
    assert abertos.wait(5)
    campanha = next(e["campanha_id"] for e in dados.historico())
    respostas = []
    fim = threading.Thread(target=lambda: respostas.append(
        app.test_client().post(f"/api/campanhas/{campanha}/encerrar")))
    with caplog.at_level(logging.ERROR):
        fim.start()
        time.sleep(0.2)
        partir.set()
        inicio.join(5)
        fim.join(5)
        for t in list(threads):
            t.join(5)
    assert respostas[0].status_code == 200 and not any(t.is_alive() for t in threads)
    assert "interrompida" not in caplog.text
    assert all(e["encerrado"] for e in dados.historico())


def test_ocupacao_vale_para_a_esp_escolhida(ambiente):
    _app, cliente, _dados, _threads = ambiente
    assert iniciar(cliente, ["INF-06"], envio="tempo-real", gateway="ESP-02").status_code == 303
    assert 'data-ocupadas="ESP-02"' in cliente.get("/painel/real").text
    pagina = cliente.get("/painel/simulado?esp=ESP-02").text
    assert 'data-coleta="N"' in pagina and "ocupada pela coleta" in pagina
    assert "ocupada pela coleta" not in cliente.get("/painel/simulado?esp=ESP-01").text.split('id="novo-aviso"')[0]
