"""CSV bruto geral da campanha (C06): cada linha persistida dos brutos individuais, uma vez, com o texto original."""

import csv
import io

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app
from infiltro.modules.export.csv_exporter import RAW_COLUMNS, RAW_GENERAL_COLUMNS


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


@pytest.fixture
def cliente(dados):
    return create_app(storage_provider=lambda: dados).test_client()


def abrir(cliente, device, origem=None):
    corpo = {"infiltrometro_id": device, "gateway_id": "ESP-01", **({"origem": origem} if origem else {})}
    resposta = cliente.post("/api/ensaios", json=corpo)
    assert resposta.status_code == 201
    return resposta.json["ensaio_id"], resposta.json["campanha_id"]


def enviar(cliente, device, ensaio, seq, tempo, ar=101.25, agua=0.975, **extra):
    return cliente.post("/api/medicoes", json={
        "infiltrometro_id": device, "ensaio_id": ensaio, "sequencia": seq, "tempo_ms": tempo,
        "pressao_ar_kpa": ar, "pressao_coluna_agua_kpa": agua, "gateway_id": "ESP-01", **extra})


def tabela(resposta):
    assert resposta.status_code == 200, resposta.json
    texto = resposta.data.decode("utf-8")
    assert texto.startswith("﻿") and "\r\n" in texto  # BOM e fim de linha do arquivo interno
    leitor = csv.DictReader(io.StringIO(texto.lstrip("﻿"), newline=""), delimiter=";")
    return leitor.fieldnames, list(leitor)


def test_bruto_geral_reune_os_individuais_sem_perder_nem_duplicar(cliente):
    a, campanha = abrir(cliente, "INF-01", "simulado")
    b, _ = abrir(cliente, "INF-02", "simulado")
    # Chegadas intercaladas e fora de ordem, um reenvio idêntico e um nivel_mm legado gravado.
    for device, ensaio, seq in (("INF-02", b, 3), ("INF-01", a, 1), ("INF-02", b, 1), ("INF-01", a, 2),
                                ("INF-02", b, 2)):
        assert enviar(cliente, device, ensaio, seq, seq * 1000, ar=100 + seq / 8).status_code == 201
    assert enviar(cliente, "INF-01", a, 1, 1000, ar=100 + 1 / 8).status_code == 200  # reenvio: não regrava
    assert enviar(cliente, "INF-01", a, 3, 3000, nivel_mm=99.5).status_code == 201
    colunas, geral = tabela(cliente.get(f"/api/campanhas/{campanha}/csv?formato=bruto"))
    assert tuple(colunas) == RAW_GENERAL_COLUMNS
    individuais = {e: tabela(cliente.get(f"/api/ensaios/{e}/csv?formato=bruto"))[1] for e in (a, b)}
    assert len(geral) == sum(map(len, individuais.values())) == 6
    for ensaio, linhas in individuais.items():  # projeção idêntica, inclusive na ordem de chegada
        assert [{c: r[c] for c in RAW_COLUMNS} for r in geral if r["ensaio_id"] == ensaio] == linhas
    assert {(r["campanha_id"], r["gateway_id"], r["origem"]) for r in geral} == {(campanha, "ESP-01", "simulado")}
    assert [(r["infiltrometro_id"], r["sequencia"]) for r in geral] == [
        ("INF-01", "1"), ("INF-01", "2"), ("INF-01", "3"), ("INF-02", "3"), ("INF-02", "1"), ("INF-02", "2")]
    assert {r["nivel_mm"] for r in geral} == {"", "99.5"} and "100.125" in {r["pressao_ar_kpa"] for r in geral}


def test_nome_formatos_e_campanhas_isoladas(cliente):
    a, c1 = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", a, 1, 0)
    cliente.post(f"/api/ensaios/{a}/encerrar")
    b, c2 = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", b, 1, 0, ar=7.5)
    resposta = cliente.get(f"/api/campanhas/{c2}/csv?formato=bruto")
    assert f"real_campanha_{c2}_geral_bruto.csv" in resposta.headers["Content-Disposition"]
    assert [r["ensaio_id"] for r in tabela(resposta)[1]] == [b]
    assert cliente.get(f"/api/campanhas/{c1}/csv?formato=simplificado").data == \
        cliente.get(f"/api/campanhas/{c1}/csv").data
    desconhecido = cliente.get(f"/api/campanhas/{c1}/csv?formato=xyz")
    assert desconhecido.status_code == 400 and "simplificado ou bruto" in desconhecido.json["erro"]


def test_repeticao_do_mesmo_instrumento_e_sem_leituras(cliente):
    a, campanha = abrir(cliente, "INF-01")
    abrir(cliente, "INF-02")  # mantém a campanha ativa, sem leituras
    enviar(cliente, "INF-01", a, 1, 0)
    cliente.post(f"/api/ensaios/{a}/encerrar")
    b, mesma = abrir(cliente, "INF-01")
    enviar(cliente, "INF-01", b, 1, 0)
    assert mesma == campanha
    _, geral = tabela(cliente.get(f"/api/campanhas/{campanha}/csv?formato=bruto"))
    assert [r["ensaio_id"] for r in geral] == [a, b]  # ensaios distinguidos, na ordem de abertura


def test_arquivo_defeituoso_bloqueia_o_consolidado_e_mantem_os_individuais(cliente, dados):
    a, campanha = abrir(cliente, "INF-01")
    b, _ = abrir(cliente, "INF-02")
    enviar(cliente, "INF-01", a, 1, 0)
    enviar(cliente, "INF-02", b, 1, 0)
    caminho = dados.pasta / "INF-01" / f"{a}.csv"
    caminho.write_bytes(caminho.read_bytes() + b"linha;curta\r\n")
    novo = create_app(storage_provider=lambda: EnsaiosCSV(dados.pasta)).test_client()
    resposta = novo.get(f"/api/campanhas/{campanha}/csv?formato=bruto")
    assert resposta.status_code == 409 and resposta.json["codigo"] == "ensaio_requer_intervencao"
    assert novo.get(f"/api/ensaios/{b}/csv?formato=bruto").status_code == 200
    pagina = novo.get(f"/painel/campanhas/{campanha}").text
    assert "O CSV geral está bloqueado enquanto INF-01 exigir intervenção" in pagina
    assert f"/api/ensaios/{b}/csv?formato=bruto" in pagina and "formato=bruto\" id=\"baixar-bruto-geral" not in pagina
    novo.post(f"/api/campanhas/{campanha}/encerrar")
    assert "Consolidado bloqueado: INF-01 requer intervenção" in novo.get(f"/painel/campanhas/{campanha}").text
