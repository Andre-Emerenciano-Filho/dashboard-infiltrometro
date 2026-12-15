"""Estrutura da A03: factory Flask, injeção do armazenamento, erros JSON e fronteiras de import."""

import ast
import logging
from pathlib import Path

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def armazenamento(tmp_path):
    return EnsaiosCSV(tmp_path)


def test_create_app_usa_o_armazenamento_injetado(armazenamento):
    app = create_app(storage_provider=lambda: armazenamento)
    cliente = app.test_client()
    criado = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-09"})
    assert criado.status_code == 201
    assert (armazenamento.pasta / "INF-09").is_dir()


def test_apps_criados_pela_factory_sao_independentes(tmp_path):
    a, b = EnsaiosCSV(tmp_path / "a"), EnsaiosCSV(tmp_path / "b")
    create_app(storage_provider=lambda: a).test_client().post("/api/ensaios", json={"infiltrometro_id": "INF-01"})
    resposta = create_app(storage_provider=lambda: b).test_client().get("/api/infiltrometros/INF-01")
    assert resposta.json["lista_ensaios"] == []


class _ArmazenamentoQuebrado:
    def __getattr__(self, nome):
        def falhar(*args, **kwargs):
            raise RuntimeError("falha simulada")
        return falhar


def test_erro_inesperado_na_api_responde_json_e_registra_log(caplog):
    app = create_app(storage_provider=_ArmazenamentoQuebrado)
    with caplog.at_level(logging.ERROR):
        resposta = app.test_client().get("/api/infiltrometros")
    assert resposta.status_code == 500
    assert resposta.is_json
    assert resposta.json == {"erro": "Erro interno do servidor.", "codigo": "erro_interno"}
    assert any("GET /api/infiltrometros" in r.getMessage() for r in caplog.records)


def test_erro_inesperado_em_pagina_continua_html():
    app = create_app(storage_provider=_ArmazenamentoQuebrado)
    resposta = app.test_client().get("/painel")
    assert resposta.status_code == 500
    assert not resposta.is_json


def test_fachada_app_reexporta_a_superficie_publica():
    import app as fachada

    for nome in ("app", "dados", "simulacoes", "INFILTROMETROS", "LEITURAS_PERMITIDAS", "GATEWAYS"):
        assert hasattr(fachada, nome), nome


def _imports(arquivo):
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            yield from (a.name for a in no.names)
        elif isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
            yield no.module


def test_pacote_nao_depende_da_fachada_nem_do_lancador():
    proibidos = {"app", "iniciar_painel"}
    for arquivo in (RAIZ / "infiltro").rglob("*.py"):
        usados = {nome.split(".")[0] for nome in _imports(arquivo)}
        assert not usados & proibidos, f"{arquivo} importa {usados & proibidos}"


def test_sem_dependencias_circulares_no_pacote():
    modulos = {}
    for arquivo in (RAIZ / "infiltro").rglob("*.py"):
        nome = ".".join(arquivo.relative_to(RAIZ).with_suffix("").parts).removesuffix(".__init__")
        modulos[nome] = {m for m in _imports(arquivo) if m.startswith("infiltro")}
    visitando, concluidos = set(), set()

    def visitar(modulo, caminho):
        if modulo in visitando:
            pytest.fail("Ciclo de import: " + " -> ".join([*caminho, modulo]))
        if modulo in concluidos or modulo not in modulos:
            return
        visitando.add(modulo)
        for dependencia in modulos[modulo]:
            visitar(dependencia, [*caminho, modulo])
        visitando.discard(modulo)
        concluidos.add(modulo)

    for modulo in modulos:
        visitar(modulo, [])
