"""DataRouter (A09): encaminhamento ao ensaio certo, rejeições rastreáveis e nenhum falso sucesso."""

import logging
import os
import threading
from uuid import UUID, uuid4

import pytest

from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.core.exceptions import ConflictError, StorageError
from infiltro.core.measurement import Measurement
from infiltro.main import create_app
from infiltro.modules.distribution.data_router import DataRouter
from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.transport import GatewayRejectedError, InProcessTransport


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


def abrir(dados, device):
    return dados.criar(COLUNAS, "e", infiltrometro=device, origem="simulado", gateway="ESP-01")


def medida(ensaio, device="INF-01", seq=1, ar=101.0):
    return Measurement(device, UUID(str(ensaio)), seq, (seq - 1) * 1000, ar, 1.0, "ESP-01")


def test_intercaladas_vao_cada_uma_para_o_seu_instrumento_uma_unica_vez(dados):
    router = DataRouter(dados)
    ensaios = {f"INF-0{i}": abrir(dados, f"INF-0{i}") for i in range(1, 6)}
    for seq in (1, 2):
        for device, ensaio in ensaios.items():
            assert router.route(medida(ensaio, device, seq)).status == "gravada"
    repetida = router.route(medida(ensaios["INF-03"], "INF-03", 2))
    assert repetida.status == "duplicada" and repetida.received_at is None
    for device, ensaio in ensaios.items():
        linhas = dados.ler(ensaio)
        assert [r["sequencia"] for r in linhas] == ["1", "2"]
        assert {r["infiltrometro_id"] for r in linhas} == {device}


def test_rejeicoes_carregam_contexto(dados):
    router = DataRouter(dados)
    ensaio = abrir(dados, "INF-01")
    router.route(medida(ensaio))
    with pytest.raises(ConflictError) as conflito:
        router.route(medida(ensaio, ar=99.0))
    assert conflito.value.context == {"infiltrometro_id": "INF-01", "ensaio_id": str(ensaio), "sequencia": 1,
                                      "gateway_id": "ESP-01"}
    with pytest.raises(ConflictError):
        router.route(medida(ensaio, "INF-09", 2))


def test_ensaio_desconhecido_e_registrado(dados, caplog):
    with caplog.at_level(logging.WARNING), pytest.raises(FileNotFoundError):
        DataRouter(dados).route(medida(uuid4(), "INF-07", 3))
    assert "INF-07" in caplog.text and "sequencia" in caplog.text


def test_falha_de_disco_nao_confirma(dados, monkeypatch):
    ensaio = abrir(dados, "INF-01")
    monkeypatch.setattr(os, "fsync", lambda _fd: (_ for _ in ()).throw(OSError("simulada")))
    with pytest.raises(StorageError) as erro:
        DataRouter(dados).route(medida(ensaio))
    assert erro.value.context["sequencia"] == 1
    monkeypatch.undo()
    assert dados.ler(ensaio) == []


def test_encerramento_concorrente_nao_perde_nem_aceita_depois(dados):
    router, ensaio = DataRouter(dados), abrir(dados, "INF-01")
    confirmadas, iniciou = [], threading.Event()

    def enviar():
        for seq in range(1, 500):
            try:
                router.route(medida(ensaio, seq=seq))
            except ConflictError:
                return
            confirmadas.append(seq)
            iniciou.set()

    thread = threading.Thread(target=enviar)
    thread.start()
    iniciou.wait(5)
    dados.encerrar(ensaio)
    thread.join(20)
    assert [int(r["sequencia"]) for r in dados.ler(ensaio)] == confirmadas


def test_gateway_reenvia_503_e_nao_repete_outros_erros(dados, monkeypatch):
    app = create_app(storage_provider=lambda: dados)
    real, falhas = os.fsync, {"restantes": 0}

    def fsync(fd):
        if falhas["restantes"]:
            falhas["restantes"] -= 1
            raise OSError("transitória")
        real(fd)

    monkeypatch.setattr(os, "fsync", fsync)
    esp = MockGateway("ESP-01", ["INF-01"], InProcessTransport(app), sleep=lambda _s: None)
    original = esp._transport.post

    def post(path, body):
        if path == "/api/medicoes" and body["sequencia"] == 2 and not falhas.get("usada"):
            falhas.update(restantes=1, usada=True)
        return original(path, body)

    esp._transport.post = post
    resultado = esp.run(3)
    assert [r["sequencia"] for r in dados.ler(resultado.sessions["INF-01"])] == ["1", "2", "3"]
    with pytest.raises(GatewayRejectedError):
        esp._send({"infiltrometro_id": "INF-01", "ensaio_id": str(uuid4()), "sequencia": 9, "tempo_ms": 0,
                   "pressao_ar_kpa": 1.0, "pressao_coluna_agua_kpa": 1.0})


def test_content_type_errado_e_registrado(dados, caplog):
    cliente = create_app(storage_provider=lambda: dados).test_client()
    with caplog.at_level(logging.WARNING):
        resposta = cliente.post("/api/medicoes", data="x", content_type="text/plain")
    assert resposta.status_code == 415 and resposta.json["codigo"] == "tipo_de_conteudo"
    assert "415" in caplog.text
