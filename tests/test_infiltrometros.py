"""Navegação por infiltrômetro: lista, página individual, API e estado online/offline."""

import json
from datetime import datetime, timedelta

import pytest

import app
import armazenamento
from armazenamento import EnsaiosCSV
from simulador import leitura_simulada


@pytest.fixture
def dados(tmp_path, monkeypatch):
    storage = EnsaiosCSV(tmp_path)
    monkeypatch.setattr(app, "dados", storage)
    return storage


@pytest.fixture
def cliente(dados):
    return app.app.test_client()


def iniciar(cliente, infiltrometro, nome):
    resposta = cliente.post("/api/ensaios", json={"infiltrometro_id": infiltrometro, "nome": nome,
                                                  "origem": "simulado"})
    assert resposta.status_code == 201
    return resposta.json["ensaio_id"]


def enviar(cliente, infiltrometro, ensaio, quantidade):
    for seq in range(1, quantidade + 1):
        leitura = leitura_simulada(infiltrometro, ensaio, seq, (seq - 1) * 1000)
        assert cliente.post("/api/medicoes", json=leitura).status_code == 201


def test_lista_infiltrometros_com_estado_e_ensaio_ativo(cliente):
    e1 = iniciar(cliente, "INF-01", "Parcela A")
    e2 = iniciar(cliente, "INF-02", "Parcela B")
    enviar(cliente, "INF-01", e1, 3)
    enviar(cliente, "INF-02", e2, 4)
    # Unidade nova, fora da lista do simulador, aparece por ter dados gravados.
    e3 = iniciar(cliente, "INF-07", "Extra")
    lista = {u["infiltrometro_id"]: u for u in cliente.get("/api/infiltrometros").json["infiltrometros"]}
    assert set(lista) == {*app.INFILTROMETROS, "INF-07"}
    assert lista["INF-01"]["online"] and lista["INF-02"]["online"]
    assert lista["INF-01"]["ensaio_ativo"] == {"id": e1, "nome": "Parcela A"}
    assert lista["INF-02"]["ultimo_nivel_mm"] == 150 - 3 * 1.2
    assert lista["INF-07"]["ultima_leitura"] is None and not lista["INF-07"]["online"]
    assert lista["INF-07"]["ensaio_ativo"]["id"] == e3
    pagina = cliente.get("/painel/simulado").text
    assert 'id="infiltrometros"' in pagina
    assert all(f"/painel/infiltrometros/{i}" in pagina for i in ("INF-01", "INF-02", "INF-07"))
    assert all(f"/painel/infiltrometros/{i}" in cliente.get("/painel").text for i in app.INFILTROMETROS)


def test_pagina_individual_nao_mistura_infiltrometros(cliente):
    e1 = iniciar(cliente, "INF-01", "Parcela A")
    e2 = iniciar(cliente, "INF-02", "Parcela B")
    enviar(cliente, "INF-01", e1, 2)
    enviar(cliente, "INF-02", e2, 5)
    pagina = cliente.get("/painel/infiltrometros/INF-02")
    assert pagina.status_code == 200
    # O seletor lista todas as unidades; daqui para baixo, só o INF-02.
    texto = pagina.text.split('aria-label="Indicadores', 1)[1]
    assert "Parcela B" in texto and "Parcela A" not in texto
    assert f'data-ensaio="{e2}"' in pagina.text and "Dados simulados" in pagina.text
    assert "145.2" in texto  # último nível do INF-02 (150 − 4 × 1,2)
    assert "100.0" not in texto  # primeiro nível do INF-01
    assert texto.count("<tr><td>") == 5
    # Os dados de cada unidade pela API, também separados.
    m = cliente.get(f"/api/ensaios/{e1}/medicoes").json
    assert m["infiltrometro_id"] == "INF-01" and [x["sequencia"] for x in m["medicoes"]] == [1, 2]
    assert m["medicoes"][1]["nivel_mm"] == 99.5 and isinstance(m["medicoes"][1]["tempo_ms"], int)
    detalhe = cliente.get("/api/infiltrometros/INF-01").json
    assert [e["id"] for e in detalhe["lista_ensaios"]] == [e1]


def test_escolher_ensaio_anterior_do_mesmo_infiltrometro(cliente):
    antigo = iniciar(cliente, "INF-01", "Repetição 1")
    enviar(cliente, "INF-01", antigo, 3)
    cliente.post(f"/api/ensaios/{antigo}/encerrar")
    novo = iniciar(cliente, "INF-01", "Repetição 2")
    padrao = cliente.get("/painel/infiltrometros/INF-01").text
    assert f'data-ensaio="{novo}"' in padrao  # o ensaio ativo é o padrão
    assert "Repetição 1" in padrao  # e o anterior aparece na lista
    escolhido = cliente.get(f"/painel/infiltrometros/INF-01?ensaio={antigo}").text
    assert f'data-ensaio="{antigo}"' in escolhido and escolhido.count("<tr><td>") == 3
    outro = iniciar(cliente, "INF-02", "Outro")
    # Um ensaio de outro infiltrômetro não pode ser aberto nesta página.
    assert cliente.get(f"/painel/infiltrometros/INF-01?ensaio={outro}").status_code == 404


def test_infiltrometro_inexistente_ou_sem_dados(cliente):
    assert cliente.get("/painel/infiltrometros/INF-99").status_code == 404
    assert cliente.get("/api/infiltrometros/INF-99").status_code == 404
    assert cliente.get("/painel/infiltrometros/..%2Fx").status_code == 404
    vazio = cliente.get("/painel/infiltrometros/INF-02")  # conhecido, ainda sem ensaios
    assert vazio.status_code == 200 and "Sem leituras" in vazio.text


def test_offline_segue_a_frequencia_de_envio(dados, cliente, monkeypatch):
    ensaio = iniciar(cliente, "INF-01", "Frequência")
    base = datetime(2026, 12, 14, 10, 0, 0).astimezone()
    horarios = iter(base + timedelta(seconds=20 * i) for i in range(10))
    monkeypatch.setattr(armazenamento, "agora", lambda: next(horarios).isoformat(timespec="milliseconds"))
    enviar(cliente, "INF-01", ensaio, 4)  # uma leitura a cada 20 s, última em +60 s
    ultima = base + timedelta(seconds=60)
    resumo = dados.infiltrometro("INF-01", momento=ultima + timedelta(seconds=59))
    assert resumo["limite_s"] == 60 and resumo["online"]
    assert not dados.infiltrometro("INF-01", momento=ultima + timedelta(seconds=61))["online"]
    # Leituras rápidas usam o piso do limite.
    rapido = iniciar(cliente, "INF-02", "Rápido")
    horarios2 = iter(base + timedelta(seconds=i) for i in range(10))
    monkeypatch.setattr(armazenamento, "agora", lambda: next(horarios2).isoformat(timespec="milliseconds"))
    enviar(cliente, "INF-02", rapido, 3)
    assert dados.infiltrometro("INF-02", momento=base)["limite_s"] == armazenamento.LIMITE_MINIMO_S


def test_cauda_le_arquivo_grande_sem_carregar_tudo(dados):
    ensaio = dados.criar(armazenamento.COLUNAS, "Grande", infiltrometro="INF-01", origem="simulado")
    for seq in range(1, 2001):
        leitura = leitura_simulada("INF-01", str(ensaio), seq, seq * 1000)
        del leitura["infiltrometro_id"], leitura["ensaio_id"]
        dados.receber(ensaio, "INF-01", leitura)
    cauda = dados._cauda(dados._arquivo(ensaio))
    assert [int(linha["sequencia"]) for linha in cauda] == list(range(1995, 2001))
    resumo = dados.infiltrometros(("INF-01",))[0]
    assert resumo["ultimo_nivel_mm"] == 0.0 and resumo["online"]
    json.dumps(resumo)  # serializável para a API
