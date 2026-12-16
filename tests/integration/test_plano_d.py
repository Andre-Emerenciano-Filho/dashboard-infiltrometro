"""Plano D: do JSON da ESP simulada ao CSV (recepção, confirmação, reenvio e exportação)."""

import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def cliente(dados):
    return create_app(storage_provider=lambda: dados).test_client()


def abrir(cliente, infiltrometro="INF-03", gateway="ESP-01"):
    resposta = cliente.post("/api/ensaios", json={"infiltrometro_id": infiltrometro, "gateway_id": gateway,
                                                  "origem": "simulado"})
    assert resposta.status_code == 201, resposta.json
    return resposta.json


def leitura(ensaio, sequencia=125, **mudancas):
    return {"gateway_id": "ESP-01", "infiltrometro_id": "INF-03", "ensaio_id": ensaio, "sequencia": sequencia,
            "tempo_ms": 125000, "pressao_ar_kpa": 101.325, "pressao_coluna_agua_kpa": 0.985, **mudancas}


def linhas(resposta):
    assert resposta.status_code == 200, resposta.data
    return list(csv.DictReader(io.StringIO(resposta.data.decode("utf-8-sig"), newline=""), delimiter=";"))


def gravadas(cliente, ensaio):
    consulta = cliente.get(f"/api/ensaios/{ensaio}/medicoes")
    return consulta.json["medicoes"]


def test_exemplo_do_contrato_e_descoberta(cliente):
    criado = abrir(cliente)
    ativos = cliente.get("/api/gateways/ESP-01").json
    assert {"infiltrometro_id": "INF-03", "ensaio_id": criado["ensaio_id"]} in [
        {k: e[k] for k in ("infiltrometro_id", "ensaio_id")} for e in ativos["ensaios_ativos"]]
    assert ativos["campanha_ativa"]["origem"] == "simulado"
    resposta = cliente.post("/api/medicoes", json=leitura(criado["ensaio_id"]))
    assert resposta.status_code == 201 and resposta.json["resultado"] == "gravada"


@pytest.mark.parametrize("mudanca", [
    {"tempo_ms": None}, {"tempo_ms": True}, {"tempo_ms": 1.0}, {"tempo_ms": "1"}, {"tempo_ms": -1},
    {"sequencia": 0}, {"sequencia": True},
    {"pressao_ar_kpa": "101.3"}, {"pressao_ar_kpa": None}, {"pressao_coluna_agua_kpa": True},
    {"infiltrometro_id": None}, {"infiltrometro_id": "../x"}, {"ensaio_id": 5}, {"gateway_id": 1},
    {"extra": 1},
])
def test_entrada_recusada_nao_grava_e_a_seguinte_e_aceita(cliente, mudanca):
    ensaio = abrir(cliente)["ensaio_id"]
    resposta = cliente.post("/api/medicoes", json=leitura(ensaio, **mudanca))
    assert resposta.status_code == 400 and resposta.json["erro"]
    assert gravadas(cliente, ensaio) == []
    assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 201


@pytest.mark.parametrize("corpo", ['{"sequencia":', "[1]", "null", "", "[" * 50_000,
                                   '{"tempo_ms": NaN}', '{"tempo_ms": 1e400}'])
def test_json_invalido_responde_400(cliente, corpo):
    resposta = cliente.post("/api/medicoes", data=corpo, content_type="application/json")
    assert resposta.status_code == 400 and resposta.json["erro"]


@pytest.mark.parametrize("texto", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_pressao_nao_finita_no_json_e_recusada(cliente, texto):
    ensaio = abrir(cliente)["ensaio_id"]
    corpo = json.dumps(leitura(ensaio)).replace("101.325", texto)
    assert cliente.post("/api/medicoes", data=corpo, content_type="application/json").status_code == 400
    assert gravadas(cliente, ensaio) == []


def test_reenvio_conflito_e_encerramento(cliente):
    ensaio = abrir(cliente)["ensaio_id"]
    assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 201
    assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 200
    assert cliente.post("/api/medicoes", json=leitura(ensaio, pressao_ar_kpa=1.0)).status_code == 409
    cliente.post(f"/api/ensaios/{ensaio}/encerrar", json={})
    assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 200  # resposta perdida
    assert cliente.post("/api/medicoes", json=leitura(ensaio, 126)).status_code == 409
    assert len(gravadas(cliente, ensaio)) == 1


def test_mesma_sequencia_em_ensaios_diferentes(cliente):
    a, b = abrir(cliente)["ensaio_id"], abrir(cliente, "INF-04")["ensaio_id"]
    assert cliente.post("/api/medicoes", json=leitura(a)).status_code == 201
    assert cliente.post("/api/medicoes", json=leitura(b, infiltrometro_id="INF-04")).status_code == 201
    assert cliente.post("/api/medicoes", json=leitura(b)).status_code == 409  # vínculo trocado


def test_fora_de_ordem_fecha_a_lacuna(cliente):
    ensaio = abrir(cliente)["ensaio_id"]
    assert cliente.post("/api/medicoes", json=leitura(ensaio, 2)).json["sequencias_ausentes"] == 1
    assert cliente.post("/api/medicoes", json=leitura(ensaio, 1)).json["sequencias_ausentes"] == 0


def test_requisicoes_identicas_simultaneas_gravam_uma_linha(dados):
    app = create_app(storage_provider=lambda: dados)
    ensaio = abrir(app.test_client())["ensaio_id"]
    with ThreadPoolExecutor(8) as pool:
        codigos = list(pool.map(lambda _: app.test_client().post("/api/medicoes", json=leitura(ensaio)).status_code,
                                range(8)))
    assert sorted(codigos) == [200] * 7 + [201]
    assert len(gravadas(app.test_client(), ensaio)) == 1


def test_quatro_downloads_conferem(cliente):
    a = abrir(cliente)
    b = abrir(cliente, "INF-04")
    assert a["campanha_id"] == b["campanha_id"]
    for ensaio, infiltrometro in ((a["ensaio_id"], "INF-03"), (b["ensaio_id"], "INF-04")):
        for seq in (2, 1):
            corpo = leitura(ensaio, seq, infiltrometro_id=infiltrometro, tempo_ms=seq * 1000,
                            pressao_ar_kpa=101.30000000000001)
            assert cliente.post("/api/medicoes", json=corpo).status_code == 201
    campanha = f"/api/campanhas/{a['campanha_id']}/csv"
    geral_bruto = linhas(cliente.get(campanha + "?formato=bruto"))
    geral = linhas(cliente.get(campanha))
    assert len(geral_bruto) == len(geral) == 4
    assert len({(r["ensaio_id"], r["sequencia"]) for r in geral_bruto}) == 4
    for ensaio, infiltrometro in ((a["ensaio_id"], "INF-03"), (b["ensaio_id"], "INF-04")):
        bruto = linhas(cliente.get(f"/api/ensaios/{ensaio}/csv?formato=bruto"))
        simples = linhas(cliente.get(f"/api/ensaios/{ensaio}/csv"))
        proprias = [r for r in geral_bruto if r["ensaio_id"] == ensaio]
        assert [{k: r[k] for k in bruto[0]} for r in proprias] == bruto
        assert {(r["campanha_id"], r["gateway_id"], r["origem"]) for r in proprias} == {
            (a["campanha_id"], "ESP-01", "simulado")}
        assert [{k: v for k, v in r.items() if k != "infiltrometro_id"}
                for r in geral if r["infiltrometro_id"] == infiltrometro] == simples
        assert [r["tempo_ms"] for r in simples] == ["1000", "2000"]
        assert simples[0]["pressao_ar_kpa"] == "101.30000000000001"
        assert bruto[0]["nivel_mm"] == "" and bruto[0]["recebido_em"]


@pytest.mark.parametrize("dano", ["metadados", "arquivo"])
def test_geral_nunca_sai_incompleto_em_silencio(cliente, dados, dano):
    a, b = abrir(cliente), abrir(cliente, "INF-04")
    cliente.post("/api/medicoes", json=leitura(a["ensaio_id"]))
    cliente.post("/api/medicoes", json=leitura(b["ensaio_id"], infiltrometro_id="INF-04"))
    pasta = dados.pasta / "INF-04"
    if dano == "metadados":
        (pasta / f"{b['ensaio_id']}.json").write_text("{quebrado", encoding="utf-8")
    else:
        (pasta / f"{b['ensaio_id']}.csv").rename(pasta / "guardado.bak")
    for formato in ("", "?formato=bruto"):
        resposta = cliente.get(f"/api/campanhas/{a['campanha_id']}/csv{formato}")
        assert resposta.status_code == 409 and b["ensaio_id"] in resposta.json["erro"]
    assert cliente.get(f"/api/ensaios/{a['ensaio_id']}/csv").status_code == 200
    assert cliente.get(f"/api/campanhas/{a['campanha_id']}/medicoes").status_code == 200
    assert cliente.get(f"/api/campanhas/{a['campanha_id']}").json["ensaios_ausentes"] == [b["ensaio_id"]]
    assert b["ensaio_id"] in cliente.get(f"/painel/campanhas/{a['campanha_id']}").get_data(as_text=True)


def test_falha_de_escrita_nao_confirma_e_o_reenvio_grava(cliente, monkeypatch):
    ensaio = abrir(cliente)["ensaio_id"]

    def falhar(*_):
        raise OSError("disco cheio")

    with monkeypatch.context() as contexto:
        contexto.setattr("infiltro.modules.storage.csv_repository.os.fsync", falhar)
        assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 503
    assert cliente.post("/api/medicoes", json=leitura(ensaio)).status_code == 201
    assert len(gravadas(cliente, ensaio)) == 1


def test_reinicio_reconhece_reenvio_e_recupera_linha_incompleta(dados):
    primeiro = create_app(storage_provider=lambda: dados).test_client()
    ensaio = abrir(primeiro)["ensaio_id"]
    primeiro.post("/api/medicoes", json=leitura(ensaio))
    with (dados.pasta / "INF-03" / f"{ensaio}.csv").open("ab") as arquivo:
        arquivo.write(b"2026-12-16T00:00:00;INF-03;")
    novo = EnsaiosCSV(dados.pasta)
    depois = create_app(storage_provider=lambda: novo).test_client()
    assert depois.post("/api/medicoes", json=leitura(ensaio)).status_code == 200
    assert depois.post("/api/medicoes", json=leitura(ensaio, 126)).status_code == 201
    assert len(gravadas(depois, ensaio)) == 2


def test_encerramento_concorrente_nao_perde_confirmacao(dados):
    app = create_app(storage_provider=lambda: dados)
    criado = abrir(app.test_client())
    ensaio = criado["ensaio_id"]

    def enviar(seq):
        return app.test_client().post("/api/medicoes", json=leitura(ensaio, seq)).status_code

    with ThreadPoolExecutor(8) as pool:
        futuros = [pool.submit(enviar, s) for s in range(1, 41)]
        app.test_client().post(f"/api/campanhas/{criado['campanha_id']}/encerrar", json={})
        codigos = [f.result() for f in futuros]
    assert set(codigos) <= {201, 409}
    assert len(gravadas(app.test_client(), ensaio)) == codigos.count(201)
