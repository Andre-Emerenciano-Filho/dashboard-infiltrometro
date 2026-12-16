"""Persistência (A08): locks por ensaio, durabilidade, recuperação de CSV incompleto e snapshots."""

import csv
import hashlib
import io
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.core.exceptions import ConflictError, SessionIntegrityError, StorageError
from infiltro.main import create_app

LEITURA = {"tempo_ms": 0, "pressao_ar_kpa": 101.25, "pressao_coluna_agua_kpa": 0.975, "nivel_mm": None}


def leitura(seq, **extra):
    return {**LEITURA, "sequencia": seq, "tempo_ms": (seq - 1) * 1000, **extra}


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


def novo(dados, device="INF-01"):
    return dados.criar(COLUNAS, "Ensaio", infiltrometro=device, origem="simulado")


def arquivo(dados, ensaio):
    return next(dados.pasta.glob(f"*/{ensaio}.csv"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def preparado(dados, n=3):
    ensaio = novo(dados)
    for seq in range(1, n + 1):
        dados.receber(ensaio, "INF-01", leitura(seq))
    return ensaio


@pytest.mark.parametrize("cauda", [
    b"2026-12-15T10:00:00.000-03:00;INF-01;abc;4;3000;101.2",  # linha cortada
    b"2026-12-15T10:00:00.000-03:00;",                          # corte logo apos o separador
    "2026;INF-01;á".encode()[:-1],                         # no meio de um caractere UTF-8
])
def test_cauda_incompleta_e_removida_com_copia_e_retransmissao(dados, cauda, caplog):
    ensaio = preparado(dados)
    caminho = arquivo(dados, ensaio)
    integro = caminho.read_bytes()
    with caminho.open("ab") as f:
        f.write(cauda)
    original = sha(caminho)
    reiniciado = EnsaiosCSV(dados.pasta)
    assert reiniciado.receber(ensaio, "INF-01", leitura(4))["resultado"] == "gravada"
    assert reiniciado.receber(ensaio, "INF-01", leitura(2))["resultado"] == "duplicada"
    assert caminho.read_bytes().startswith(integro)
    assert [r["sequencia"] for r in reiniciado.ler(ensaio)] == ["1", "2", "3", "4"]
    (copia,) = (dados.pasta / "_recuperacao" / str(ensaio)).glob("*.csv.orig")
    assert sha(copia) == original
    (relatorio,) = (dados.pasta / "_recuperacao" / str(ensaio)).glob("*.json")
    info = json.loads(relatorio.read_text(encoding="utf-8"))
    assert bytes.fromhex(info["bytes_removidos_hex"]) == cauda and info["infiltrometro_id"] == "INF-01"
    assert "recupera" in caplog.text.lower()
    assert [e["quantidade"] for e in reiniciado.historico()] == [4]


def test_cauda_nunca_e_exportada_nem_contada_antes_da_recuperacao(dados):
    ensaio = preparado(dados)
    with arquivo(dados, ensaio).open("ab") as f:
        f.write(b"2026;INF-01;x;4;3")
    lido = EnsaiosCSV(dados.pasta)
    assert len(lido.ler(ensaio)) == 3 and lido.historico()[0]["quantidade"] == 3
    assert not lido.exportar(ensaio).endswith(b";3") and lido.exportar(ensaio).endswith(b"\r\n")
    assert [int(r["sequencia"]) for r in lido.cauda(ensaio)] == [1, 2, 3]


@pytest.mark.parametrize("estrago", [
    lambda b: b.replace(b";101.25;", b";abc;", 1),                       # tipo invalido no meio
    lambda b: b.replace(b";INF-01;", b";INF-02;", 1),                    # linha de outro equipamento
    lambda b: b + b"linha;curta\r\n",                                    # colunas faltando
    lambda b: b + b"x" * 5000,                                           # cauda grande demais
    lambda b: b + b"\xff\xfe lixo",                                      # bytes invalidos
])
def test_corrupcao_ambigua_bloqueia_sem_alterar_e_isola(dados, estrago):
    ensaio, outro = preparado(dados), novo(dados, "INF-02")
    caminho = arquivo(dados, ensaio)
    caminho.write_bytes(estrago(caminho.read_bytes()))
    antes = sha(caminho)
    reiniciado = EnsaiosCSV(dados.pasta)
    for _ in range(2):
        with pytest.raises(SessionIntegrityError):
            reiniciado.receber(ensaio, "INF-01", leitura(4))
    assert sha(caminho) == antes
    assert reiniciado.receber(outro, "INF-02", leitura(1))["resultado"] == "gravada"


@pytest.mark.parametrize("conteudo", [b"", "﻿recebido_em;infil".encode()])
def test_cabecalho_ausente_ou_incompleto_bloqueia(dados, conteudo):
    ensaio = novo(dados)
    arquivo(dados, ensaio).write_bytes(conteudo)
    with pytest.raises(ConflictError):
        EnsaiosCSV(dados.pasta).receber(ensaio, "INF-01", leitura(1))
    assert arquivo(dados, ensaio).read_bytes() == conteudo


def test_falha_ao_copiar_nao_trunca(dados, monkeypatch):
    ensaio = preparado(dados)
    caminho = arquivo(dados, ensaio)
    with caminho.open("ab") as f:
        f.write(b"2026;INF")
    antes = sha(caminho)
    (dados.pasta / "_recuperacao").write_text("ocupado")  # impede criar a pasta de copias
    with pytest.raises(StorageError):
        EnsaiosCSV(dados.pasta).receber(ensaio, "INF-01", leitura(4))
    assert sha(caminho) == antes


def test_falha_de_fsync_nao_confirma_e_o_reenvio_grava(dados, monkeypatch):
    ensaio = preparado(dados, 1)
    antes = arquivo(dados, ensaio).read_bytes()
    real = os.fsync

    def falha(_fd):
        raise OSError(28, "disco cheio simulado")

    monkeypatch.setattr(os, "fsync", falha)
    with pytest.raises(StorageError):
        dados.receber(ensaio, "INF-01", leitura(2))
    monkeypatch.setattr(os, "fsync", real)
    assert arquivo(dados, ensaio).read_bytes() == antes
    assert dados.receber(ensaio, "INF-01", leitura(2))["resultado"] == "gravada"


def test_falha_de_disco_vira_503_com_codigo_e_log(dados, monkeypatch, caplog):
    cliente = create_app(storage_provider=lambda: dados).test_client()
    ensaio = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01"}).json["ensaio_id"]
    corpo = {"infiltrometro_id": "INF-01", "ensaio_id": ensaio, "sequencia": 1, "tempo_ms": 0,
             "pressao_ar_kpa": 101.0, "pressao_coluna_agua_kpa": 1.0}
    monkeypatch.setattr(os, "fsync", lambda _fd: (_ for _ in ()).throw(OSError("falha simulada")))
    resposta = cliente.post("/api/medicoes", json=corpo)
    assert resposta.status_code == 503 and resposta.json["codigo"] == "falha_de_armazenamento"
    assert ensaio in caplog.text
    abrir = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-02"})
    assert abrir.status_code == 503
    monkeypatch.undo()
    assert cliente.get("/api/infiltrometros/INF-02").status_code == 404 or not list(dados.pasta.glob("INF-02/*.csv"))
    assert cliente.post("/api/medicoes", json=corpo).status_code == 201


def test_gravacoes_em_ensaios_diferentes_nao_se_bloqueiam(dados, monkeypatch):
    a, b = novo(dados, "INF-01"), novo(dados, "INF-02")
    barreira = threading.Barrier(2, timeout=5)
    real = os.fsync

    def fsync_em_paralelo(fd):
        barreira.wait()  # so passa se as duas gravacoes estiverem dentro do fsync ao mesmo tempo
        real(fd)

    monkeypatch.setattr(os, "fsync", fsync_em_paralelo)
    with ThreadPoolExecutor(2) as pool:
        resultados = list(pool.map(lambda par: dados.receber(par[0], par[1], leitura(1))["resultado"],
                                   [(a, "INF-01"), (b, "INF-02")]))
    assert resultados == ["gravada", "gravada"]


def test_snapshot_de_varios_ensaios_e_consistente_durante_a_coleta(dados):
    ensaios = [novo(dados, f"INF-0{i}") for i in (1, 2, 3)]
    parar = threading.Event()

    def coletar(indice):
        seq = 1
        while not parar.is_set() and seq < 400:
            dados.receber(ensaios[indice], f"INF-0{indice + 1}", leitura(seq))
            seq += 1

    threads = [threading.Thread(target=coletar, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    try:
        for _ in range(30):
            for conteudo in dados.snapshot_many(ensaios).values():
                linhas = list(csv.DictReader(io.StringIO(conteudo.decode("utf-8-sig")), delimiter=";"))
                assert conteudo.endswith(b"\r\n")
                assert [int(r["sequencia"]) for r in linhas] == list(range(1, len(linhas) + 1))
    finally:
        parar.set()
        for t in threads:
            t.join()


def test_metadados_e_marcador_sao_atomicos(dados):
    ensaio = novo(dados)
    dados.encerrar(ensaio)
    pasta = arquivo(dados, ensaio).parent
    assert not list(pasta.glob("*.tmp")) and (pasta / f"{ensaio}.encerrado").exists()
