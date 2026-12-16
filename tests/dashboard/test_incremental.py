"""B03: consulta incremental por cursor de chegada, sem depender de tempo ou sequência."""

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app


@pytest.fixture
def cliente(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    return create_app(storage_provider=lambda: dados).test_client()


def abrir(cliente, ids=("INF-01",)):
    abertos = [cliente.post("/api/ensaios", json={"infiltrometro_id": i, "gateway_id": "ESP-01"}).json for i in ids]
    return abertos[0]["campanha_id"], [a["ensaio_id"] for a in abertos]


def enviar(cliente, ensaio, sequencia, infiltrometro="INF-01"):
    return cliente.post("/api/medicoes", json={
        "infiltrometro_id": infiltrometro, "ensaio_id": ensaio, "sequencia": sequencia, "tempo_ms": sequencia * 10,
        "pressao_ar_kpa": 1.5, "pressao_coluna_agua_kpa": 2.5}).json["resultado"]


def consultar(cliente, ensaio, desde=None, **extra):
    query = {**({"desde": desde} if desde else {}), "limite": 1000, **extra}
    return cliente.get(f"/api/ensaios/{ensaio}/medicoes", query_string=query).json


def sequencias(corpo):
    return [m["sequencia"] for m in corpo["medicoes"]]


def test_chegada_fora_de_ordem_reenvio_e_consulta_sem_novidades(cliente):
    _, (ensaio,) = abrir(cliente)
    assert enviar(cliente, ensaio, 3) == "gravada"
    primeiro = consultar(cliente, ensaio)
    assert sequencias(primeiro) == [3] and primeiro["total"] == 1 and not primeiro["reiniciar"]
    enviar(cliente, ensaio, 1)
    enviar(cliente, ensaio, 2)
    segundo = consultar(cliente, ensaio, primeiro["cursor"])
    assert sequencias(segundo) == [1, 2] and segundo["total"] == 3
    assert enviar(cliente, ensaio, 1) == "duplicada"
    nada = consultar(cliente, ensaio, segundo["cursor"])
    assert nada["medicoes"] == [] and nada["cursor"] == segundo["cursor"] and not nada["reiniciar"]


def test_recorte_inicial_e_fatias_recompoem_a_serie(cliente):
    _, (ensaio,) = abrir(cliente)
    for s in range(1, 8):
        enviar(cliente, ensaio, s)
    recebidas, cursor = [], None
    for _ in range(3):
        corpo = consultar(cliente, ensaio, cursor, limite=3)
        recebidas += sequencias(corpo)
        cursor = corpo["cursor"]
    assert recebidas == list(range(1, 8)) and len(recebidas) == corpo["total"]


@pytest.mark.parametrize("cursor", ["99-99", "1-77", "lixo"])
def test_cursor_que_nao_confere_ressincroniza_do_inicio(cliente, cursor):
    _, (ensaio,) = abrir(cliente)
    enviar(cliente, ensaio, 1)
    enviar(cliente, ensaio, 2)
    corpo = consultar(cliente, ensaio, cursor)
    assert corpo["reiniciar"] and sequencias(corpo) == [1, 2]


def test_campanha_usa_um_cursor_por_ensaio(cliente):
    campanha, (a, b) = abrir(cliente, ("INF-01", "INF-02"))
    enviar(cliente, a, 1)
    enviar(cliente, b, 1, "INF-02")
    rota = f"/api/campanhas/{campanha}/medicoes"
    primeiro = cliente.get(rota, query_string={"limite": 1000}).json["ensaios"]
    enviar(cliente, b, 2, "INF-02")
    desde = [f"{e['ensaio_id']}:{e['cursor']}" for e in primeiro]
    segundo = cliente.get(rota, query_string={"desde": desde, "limite": 1000}).json["ensaios"]
    assert [sequencias(e) for e in segundo] == [[], [2]]


def test_sem_parametros_a_resposta_nao_muda(cliente):
    campanha, (ensaio,) = abrir(cliente)
    enviar(cliente, ensaio, 1)
    assert "cursor" not in cliente.get(f"/api/ensaios/{ensaio}/medicoes").json
    assert "cursor" not in cliente.get(f"/api/campanhas/{campanha}/medicoes").json["ensaios"][0]
    assert cliente.get(f"/api/ensaios/{ensaio}/medicoes?limite=0").status_code == 400
