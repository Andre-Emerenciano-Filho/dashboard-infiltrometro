"""Contrato HTTP v0 depois da centralização da validação (A04): respostas e logs."""

import logging

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app


@pytest.fixture
def ambiente(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    cliente = create_app(storage_provider=lambda: dados).test_client()
    ensaio = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"}).json
    return dados, cliente, ensaio["ensaio_id"]


def _leitura(ensaio, **alteracoes):
    return {"infiltrometro_id": "INF-01", "ensaio_id": ensaio, "sequencia": 1, "tempo_ms": 0,
            "pressao_ar_kpa": 101.30000000000001, "pressao_coluna_agua_kpa": 1e-07, **alteracoes}


@pytest.mark.parametrize(("alteracao", "mensagem"), [
    ({"tempo_ms": -1}, "tempo_ms deve ser um inteiro não negativo."),
    ({"sequencia": 0}, "sequencia deve ser um inteiro positivo."),
    ({"pressao_ar_kpa": "101"}, "pressao_ar_kpa deve ser um número finito."),
    ({"gateway_id": "ESP 01"}, "gateway_id inválido."),
    ({"ensaio_id": "abc"}, "ensaio_id deve ser o identificador devolvido ao iniciar o ensaio."),
])
def test_mensagens_de_erro_v0_preservadas(ambiente, alteracao, mensagem):
    _, cliente, ensaio = ambiente
    resposta = cliente.post("/api/medicoes", json=_leitura(ensaio, **alteracao))
    assert resposta.status_code == 400 and resposta.json == {"erro": mensagem}


def test_recusa_estrutural_gera_log_com_contexto(ambiente, caplog):
    _, cliente, ensaio = ambiente
    with caplog.at_level(logging.WARNING):
        cliente.post("/api/medicoes", json=_leitura(ensaio, sequencia=0))
    registro = next(r for r in caplog.records if "Payload recusado" in r.getMessage())
    assert ensaio in registro.getMessage() and "INF-01" in registro.getMessage()


def test_valores_gravados_sem_transformacao(ambiente):
    dados, cliente, ensaio = ambiente
    assert cliente.post("/api/medicoes", json=_leitura(ensaio)).status_code == 201
    linha = dados.ler(ensaio)[0]
    assert (linha["pressao_ar_kpa"], linha["pressao_coluna_agua_kpa"]) == ("101.30000000000001", "1e-07")
    assert linha["nivel_mm"] == ""


def test_nivel_mm_legado_aceito_e_gravado(ambiente):
    dados, cliente, ensaio = ambiente
    assert cliente.post("/api/medicoes", json=_leitura(ensaio, nivel_mm=12.5)).status_code == 201
    assert dados.ler(ensaio)[0]["nivel_mm"] == "12.5"


def test_reenvio_identico_e_conflito_preservados(ambiente):
    _, cliente, ensaio = ambiente
    assert cliente.post("/api/medicoes", json=_leitura(ensaio)).status_code == 201
    repetida = cliente.post("/api/medicoes", json=_leitura(ensaio))
    assert repetida.status_code == 200 and repetida.json["resultado"] == "duplicada"
    assert cliente.post("/api/medicoes", json=_leitura(ensaio, tempo_ms=5)).status_code == 409
