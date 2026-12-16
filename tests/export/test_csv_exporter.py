"""CSV individual simplificado e CSV geral por campanha (A10/A11): projeção textual e snapshot."""

import csv
import hashlib
import io
import threading
import uuid

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app

INDIVIDUAL = ["tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa"]


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def cliente(dados):
    return create_app(storage_provider=lambda: dados).test_client()


def abrir(cliente, device, gateway="ESP-01"):
    resposta = cliente.post("/api/ensaios", json={"infiltrometro_id": device, "gateway_id": gateway})
    assert resposta.status_code == 201
    return resposta.json["ensaio_id"], resposta.json["campanha_id"]


def enviar(cliente, device, ensaio, seq, tempo, ar=101.0, agua=1.0):
    assert cliente.post("/api/medicoes", json={
        "infiltrometro_id": device, "ensaio_id": ensaio, "sequencia": seq, "tempo_ms": tempo,
        "pressao_ar_kpa": ar, "pressao_coluna_agua_kpa": agua}).status_code == 201


def linhas(resposta):
    assert resposta.status_code == 200, resposta.json
    assert resposta.data.startswith(b"\xef\xbb\xbf") and resposta.mimetype == "text/csv"
    texto = resposta.data.decode("utf-8-sig")
    assert texto.endswith("\r\n")
    return list(csv.reader(io.StringIO(texto, newline=""), delimiter=";"))


def test_geral_igual_a_soma_dos_individuais_na_ordem_documentada(cliente):
    ensaios = {}
    for device in ("INF-10", "INF-2", "INF-1"):
        ensaios[device], campanha = abrir(cliente, device)
    valores = {1: 101.30000000000001, 2: 1e-07, 3: -0.0, 4: 5e-324, 5: 1.7976931348623157e+308}
    for seq in (3, 1, 5, 2, 4):  # chegada fora de ordem
        for device, ensaio in ensaios.items():
            enviar(cliente, device, ensaio, seq, seq * 100, ar=valores[seq])
    geral = linhas(cliente.get(f"/api/campanhas/{campanha}/csv"))
    assert geral[0] == ["infiltrometro_id", *INDIVIDUAL]
    assert [r[0] for r in geral[1:]] == ["INF-1"] * 5 + ["INF-2"] * 5 + ["INF-10"] * 5
    total = 0
    for device, ensaio in ensaios.items():
        individual = linhas(cliente.get(f"/api/ensaios/{ensaio}/csv"))
        assert individual[0] == INDIVIDUAL
        assert [r[1] for r in individual[1:]] == [repr(valores[s]) for s in (1, 2, 3, 4, 5)]
        assert individual[1:] == [r[1:] for r in geral[1:] if r[0] == device]
        total += len(individual) - 1
    assert total == len(geral) - 1 == 15


def test_bruto_e_copia_exata_e_nomes_de_arquivo(cliente, dados):
    ensaio, campanha = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", ensaio, 1, 0)
    original = (dados.pasta / "INF-01" / f"{ensaio}.csv").read_bytes()
    bruto = cliente.get(f"/api/ensaios/{ensaio}/csv?formato=bruto")
    assert bruto.data == original
    assert f"{ensaio}.csv" in bruto.headers["Content-Disposition"]
    simples = cliente.get(f"/api/ensaios/{ensaio}/csv")
    assert f"INF-01_{ensaio}_simplificado.csv" in simples.headers["Content-Disposition"]
    geral = cliente.get(f"/api/campanhas/{campanha}/csv")
    assert f"campanha_{campanha}_geral.csv" in geral.headers["Content-Disposition"]
    assert hashlib.sha256((dados.pasta / "INF-01" / f"{ensaio}.csv").read_bytes()).hexdigest() == \
        hashlib.sha256(original).hexdigest()


def test_campanhas_nao_se_misturam_e_vazios(cliente):
    a, c1 = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", a, 1, 0, ar=1.5)
    cliente.post(f"/api/ensaios/{a}/encerrar")
    b, c2 = abrir(cliente, "INF-01")
    assert c1 != c2
    assert len(linhas(cliente.get(f"/api/campanhas/{c2}/csv"))) == 1  # só o cabeçalho
    assert len(linhas(cliente.get(f"/api/ensaios/{b}/csv"))) == 1
    assert cliente.get(f"/api/ensaios/{b}/csv?formato=bruto").status_code == 409
    assert linhas(cliente.get(f"/api/campanhas/{c1}/csv"))[1] == ["INF-01", "0", "1.5", "1.0"]


def test_repeticao_do_mesmo_instrumento_na_campanha_fica_contigua(cliente):
    a, campanha = abrir(cliente, "INF-01")
    abrir(cliente, "INF-02")  # mantém a campanha ativa
    enviar(cliente, "INF-01", a, 1, 0, ar=1.0)
    enviar(cliente, "INF-01", a, 2, 1000, ar=2.0)
    cliente.post(f"/api/ensaios/{a}/encerrar")
    b, mesma = abrir(cliente, "INF-01")
    assert mesma == campanha
    enviar(cliente, "INF-01", b, 1, 0, ar=3.0)
    assert [r[2] for r in linhas(cliente.get(f"/api/campanhas/{campanha}/csv"))[1:]] == ["1.0", "2.0", "3.0"]


def test_ids_invalidos_inexistentes_formato_e_legado(cliente, dados):
    for rota in ("/api/campanhas/..%2F..%2Fetc/csv", "/api/campanhas/abc/csv", f"/api/campanhas/{uuid.uuid4()}/csv",
                 f"/api/ensaios/{uuid.uuid4()}/csv", "/api/ensaios/..%2Fx/csv"):
        assert cliente.get(rota).status_code == 404, rota
    ensaio, _ = abrir(cliente, "INF-01")
    assert cliente.get(f"/api/ensaios/{ensaio}/csv?formato=xml").status_code == 400
    antigo = dados.criar(("sequencia", "tempo_ms", "nivel_mm"), "Antigo",
                         [{"sequencia": 1, "tempo_ms": 0, "nivel_mm": 100.0}])
    assert cliente.get(f"/api/ensaios/{antigo}/csv").status_code == 409
    assert cliente.get(f"/api/ensaios/{antigo}/csv?formato=bruto").status_code == 200


def test_ensaio_bloqueado_nao_sai_do_geral_em_silencio(cliente, dados):
    a, campanha = abrir(cliente, "INF-01")
    b, _ = abrir(cliente, "INF-02")
    enviar(cliente, "INF-01", a, 1, 0)
    caminho = dados.pasta / "INF-01" / f"{a}.csv"
    caminho.write_bytes(caminho.read_bytes() + b"linha;curta\r\n")
    novo = create_app(storage_provider=lambda: EnsaiosCSV(dados.pasta)).test_client()
    resposta = novo.get(f"/api/campanhas/{campanha}/csv")
    assert resposta.status_code == 409 and resposta.json["codigo"] == "ensaio_requer_intervencao"
    assert novo.get(f"/api/ensaios/{a}/csv?formato=bruto").status_code == 200
    assert novo.get(f"/api/ensaios/{b}/csv").status_code == 200


def test_downloads_durante_a_coleta_sao_sempre_validos(dados):
    app = create_app(storage_provider=lambda: dados)
    cliente = app.test_client()
    ensaios = {}
    for device in ("INF-01", "INF-02", "INF-03"):
        ensaios[device], campanha = abrir(cliente, device)

    def coletar(device):
        outro = app.test_client()
        for seq in range(1, 80):
            enviar(outro, device, ensaios[device], seq, seq)

    threads = [threading.Thread(target=coletar, args=(d,)) for d in ensaios]
    for t in threads:
        t.start()
    for _ in range(15):
        corpo = linhas(cliente.get(f"/api/campanhas/{campanha}/csv"))
        for device in ensaios:
            tempos = [int(r[1]) for r in corpo[1:] if r[0] == device]
            assert tempos == list(range(1, len(tempos) + 1))
    for t in threads:
        t.join()


def test_lista_e_series_da_campanha(cliente):
    a, campanha = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", a, 2, 10, ar=2.0)
    enviar(cliente, "INF-01", a, 1, 0, ar=1.0)
    (item,) = cliente.get("/api/campanhas").json["campanhas"]
    assert item["campanha_id"] == campanha and item["infiltrometros"] == ["INF-01"] and item["medicoes"] == 2
    series = cliente.get(f"/api/campanhas/{campanha}/medicoes").json
    assert series["campanha_id"] == campanha and series["origem"] == "equipamento"
    (ensaio,) = series["ensaios"]
    assert ensaio["infiltrometro_id"] == "INF-01" and ensaio["encerrado"] is False
    assert [(m["tempo_ms"], m["pressao_ar_kpa"]) for m in ensaio["medicoes"]] == [(0, 1.0), (10, 2.0)]
    assert set(ensaio["medicoes"][0]) == {"sequencia", "tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa",
                                          "recebido_em"}
