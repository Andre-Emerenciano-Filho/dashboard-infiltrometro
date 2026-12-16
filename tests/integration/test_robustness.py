"""Integração ponta a ponta (A14): HTTP real, falhas, reinício, N variável e segurança local."""

import csv
import io
import os
import re
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

import pytest
import requests
from werkzeug.serving import make_server

import iniciar_painel
from armazenamento import EnsaiosCSV
from infiltro.main import create_app
from infiltro.modules.gateway.mock_gateway import FaultScenario, MockGateway
from infiltro.modules.gateway.transport import HttpTransport

RAIZ = Path(__file__).resolve().parents[2]


def aplicacao(pasta):
    dados = EnsaiosCSV(pasta)
    return create_app(storage_provider=lambda: dados)


@contextmanager
def servidor(pasta):
    srv = make_server("127.0.0.1", 0, aplicacao(pasta), threaded=True)
    thread = Thread(target=srv.serve_forever)
    thread.start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}"
    finally:
        srv.shutdown()
        thread.join()
        srv.server_close()


def tabela(resposta):
    assert resposta.status_code == 200, resposta.text
    return list(csv.DictReader(io.StringIO(resposta.content.decode("utf-8-sig"), newline=""), delimiter=";"))


@pytest.mark.parametrize("n", [1, 2, 4, 5, 12])
def test_coleta_sem_navegador_com_falhas_reinicio_e_consistencia(tmp_path, n):
    ids = [f"INF-{i:02d}" for i in range(1, n + 1)]
    falhas = FaultScenario(dropped={ids[0]: frozenset({3})}, resent={ids[-1]: frozenset({2})})
    with servidor(tmp_path) as url, HttpTransport(url) as transporte:
        resultado = MockGateway("ESP-01", ids, transporte, step_ms=1000, scenario=falhas).run(6)
    # Reinício: novo processo lógico sobre os mesmos arquivos.
    with servidor(tmp_path) as url:
        campanha = requests.get(url + "/api/campanhas", timeout=5).json()["campanhas"][0]
        assert campanha["infiltrometros"] == ids and campanha["encerrada_em"]
        geral = tabela(requests.get(f"{url}/api/campanhas/{campanha['campanha_id']}/csv", timeout=5))
        total = 0
        for device, ensaio in resultado.sessions.items():
            individual = tabela(requests.get(f"{url}/api/ensaios/{ensaio}/csv", timeout=5))
            assert individual == [{k: v for k, v in r.items() if k != "infiltrometro_id"}
                                  for r in geral if r["infiltrometro_id"] == device]
            total += len(individual)
        assert total == len(geral) == 6 * n - 1  # uma leitura perdida, nenhuma duplicada
        assert requests.get(url + "/painel", timeout=5).status_code == 200


def test_pacote_invalido_grande_e_cabecalhos(tmp_path):
    cliente = aplicacao(tmp_path).test_client()
    assert cliente.post("/api/medicoes", data="{", content_type="application/json").status_code == 400
    grande = cliente.post("/api/medicoes", data="x" * 70_000, content_type="application/json")
    assert grande.status_code == 413 and grande.json["codigo"] == "corpo_muito_grande"
    for rota in ("/painel", "/api/campanhas", "/static/painel.js"):
        cabecalhos = cliente.get(rota).headers
        assert cabecalhos["X-Content-Type-Options"] == "nosniff"
        assert "default-src 'self'" in cabecalhos["Content-Security-Policy"]
        assert cabecalhos["Referrer-Policy"] == "same-origin"  # senão os formulários saem com Origin: null


def test_post_de_outra_origem_e_recusado(tmp_path):
    cliente = aplicacao(tmp_path).test_client()
    estranho = {"Origin": "http://exemplo.invalid"}
    for rota in ("/api/gateways/ESP-01/encerrar", "/painel/ensaios", "/painel/simular", "/api/ensaios"):
        assert cliente.post(rota, headers=estranho).status_code == 403, rota
    proprio = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01"},
                           headers={"Origin": "http://localhost"})
    assert proprio.status_code == 201


def test_paginas_sem_dependencias_externas_nem_scripts_embutidos():
    for arquivo in (RAIZ / "web").rglob("*"):
        if arquivo.suffix not in {".jinja", ".js", ".css"}:
            continue
        texto = arquivo.read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"(https?:)?//[\w.-]+\.\w{2,}", texto), arquivo
        assert "@import" not in texto, arquivo
        if arquivo.suffix == ".jinja":
            assert not re.search(r"<script(?![^>]*\bsrc=)|\sstyle=|\son\w+=", texto), arquivo


@pytest.mark.parametrize("host", ["8.8.8.8", "nao-e-ip", "0.0.0.0"])
def test_host_invalido_e_recusado(host):
    with pytest.raises(ValueError):
        iniciar_painel.validar_host(host)


def test_host_local_e_aceito():
    assert iniciar_painel.validar_host("127.0.0.1") == "127.0.0.1"


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.skipif(os.name == "nt", reason="sinais POSIX")
def test_lancador_inicia_e_encerra_simulacoes_no_ctrl_c(tmp_path):
    porta = porta_livre()
    processo = subprocess.Popen([sys.executable, "iniciar_painel.py", "--host", "127.0.0.1", "--porta", str(porta)],
                                cwd=RAIZ, env={**os.environ, "BROWSER": "true", "PYTHONUNBUFFERED": "1"},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        url = f"http://127.0.0.1:{porta}/"
        for _ in range(100):
            try:
                assert requests.get(url, timeout=1).json()["servico"] == "Infiltrômetros"
                break
            except requests.ConnectionError:
                time.sleep(0.1)
        else:
            pytest.fail("o lançador não respondeu")
        processo.send_signal(signal.SIGINT)
        assert processo.wait(timeout=10) == 0
    finally:
        if processo.poll() is None:
            processo.kill()
