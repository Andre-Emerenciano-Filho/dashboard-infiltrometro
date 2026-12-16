"""B04: falhas isoladas, reinício, defeitos em arquivo e metadados, falha de gravação e retransmissão."""

import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app
from infiltro.modules.storage import csv_repository

RAIZ = Path(__file__).resolve().parents[2]


def aplicacao(pasta):
    dados = EnsaiosCSV(pasta)
    return create_app(storage_provider=lambda: dados).test_client(), dados


def abrir(cliente, ids=("INF-01", "INF-02")):
    abertos = [cliente.post("/api/ensaios", json={"infiltrometro_id": i, "gateway_id": "ESP-01"}).json for i in ids]
    return abertos[0]["campanha_id"], {a["infiltrometro_id"]: a["ensaio_id"] for a in abertos}


def leitura(infiltrometro, ensaio, sequencia):
    return {"infiltrometro_id": infiltrometro, "ensaio_id": ensaio, "sequencia": sequencia, "tempo_ms": sequencia,
            "pressao_ar_kpa": 1.0, "pressao_coluna_agua_kpa": 2.0}


def enviar(cliente, infiltrometro, ensaio, sequencia):
    return cliente.post("/api/medicoes", json=leitura(infiltrometro, ensaio, sequencia))


def arquivo(pasta, infiltrometro, ensaio, sufixo=".csv"):
    return pasta / infiltrometro / f"{ensaio}{sufixo}"


def test_reinicio_mantem_ensaios_ativos_e_reenvio_nao_duplica(tmp_path):
    cliente, _ = aplicacao(tmp_path / "dados")
    _, ensaios = abrir(cliente)
    for s in (1, 2):
        assert enviar(cliente, "INF-01", ensaios["INF-01"], s).status_code == 201
    shutil.copytree(tmp_path / "dados", tmp_path / "copia")  # backup e restauração: copiar a pasta
    for pasta in ("dados", "copia"):
        novo, dados = aplicacao(tmp_path / pasta)
        assert not dados.consultar(ensaios["INF-01"])["encerrado"]
        assert enviar(novo, "INF-01", ensaios["INF-01"], 2).json["resultado"] == "duplicada"
        assert enviar(novo, "INF-01", ensaios["INF-01"], 3).json["resultado"] == "gravada"
        assert [r["sequencia"] for r in dados.consultar(ensaios["INF-01"])["linhas"]] == ["1", "2", "3"]


def test_cauda_parcial_e_removida_com_copia_e_retransmissao_completa(tmp_path):
    cliente, _ = aplicacao(tmp_path)
    _, ensaios = abrir(cliente)
    enviar(cliente, "INF-01", ensaios["INF-01"], 1)
    caminho = arquivo(tmp_path, "INF-01", ensaios["INF-01"])
    with caminho.open("ab") as f:
        f.write(b"2;2;1.0;")  # queda no meio da linha
    novo, dados = aplicacao(tmp_path)
    assert enviar(novo, "INF-01", ensaios["INF-01"], 2).json["resultado"] == "gravada"
    assert [r["sequencia"] for r in dados.consultar(ensaios["INF-01"])["linhas"]] == ["1", "2"]
    assert list((tmp_path / "_recuperacao").rglob("*.csv*"))


def defeituoso(tmp_path, estrago):
    cliente, _ = aplicacao(tmp_path)
    campanha, ensaios = abrir(cliente)
    for i, e in ensaios.items():
        enviar(cliente, i, e, 1)
        enviar(cliente, i, e, 2)
    estrago(ensaios["INF-01"])
    novo, dados = aplicacao(tmp_path)
    return novo, dados, campanha, ensaios


def corromper_linha(tmp_path, valor=b"abc"):
    def estrago(ensaio):
        caminho = arquivo(tmp_path, "INF-01", ensaio)
        original = caminho.read_bytes().split(b"\r\n")
        original[2] = original[2].replace(b";1.0;", b";" + valor + b";")
        caminho.write_bytes(b"\r\n".join(original))
    return estrago


@pytest.mark.parametrize("valor", [b"abc", b"nan", b"inf"])
def test_leitura_ilegivel_e_identificada_sem_virar_zero(tmp_path, valor):
    cliente, dados, campanha, ensaios = defeituoso(tmp_path, corromper_linha(tmp_path, valor))
    antes = arquivo(tmp_path, "INF-01", ensaios["INF-01"]).read_bytes()
    medicoes = cliente.get(f"/api/ensaios/{ensaios['INF-01']}/medicoes")
    assert medicoes.status_code == 200 and b"NaN" not in medicoes.data and b"Infinity" not in medicoes.data
    assert medicoes.json["medicoes"][1]["pressao_ar_kpa"] == valor.decode()
    assert "requer intervenção" in medicoes.json["defeito"]
    for rota in (f"/painel/{ensaios['INF-01']}", f"/painel/infiltrometros/INF-01?ensaio={ensaios['INF-01']}"):
        pagina = cliente.get(rota).text
        assert f"⚠ ilegível: {valor.decode()}" in pagina and "O arquivo original foi preservado" in pagina
    assert "requerem intervenção" in cliente.get("/painel").text
    assert arquivo(tmp_path, "INF-01", ensaios["INF-01"]).read_bytes() == antes


def test_ensaio_defeituoso_nao_interrompe_os_demais(tmp_path):
    cliente, dados, campanha, ensaios = defeituoso(tmp_path, corromper_linha(tmp_path))
    recusa = enviar(cliente, "INF-01", ensaios["INF-01"], 3)
    assert recusa.status_code == 409 and recusa.json["codigo"] == "ensaio_requer_intervencao"
    assert enviar(cliente, "INF-02", ensaios["INF-02"], 3).status_code == 201
    visao = cliente.get(f"/api/campanhas/{campanha}/medicoes").json["ensaios"]
    assert [len(e["medicoes"]) for e in visao] == [2, 3] and "defeito" in visao[0] and "defeito" not in visao[1]
    assert cliente.get(f"/api/campanhas/{campanha}/csv").status_code == 409  # sem omissão silenciosa
    assert cliente.get(f"/api/ensaios/{ensaios['INF-02']}/csv").status_code == 200
    assert cliente.post(f"/api/ensaios/{ensaios['INF-01']}/encerrar").status_code == 200


@pytest.mark.parametrize("conteudo", [b"{", b"[1]", b"\xff\xfe"])
def test_metadados_ilegiveis_nao_derrubam_o_painel(tmp_path, conteudo):
    def estrago(ensaio):
        arquivo(tmp_path, "INF-01", ensaio, ".json").write_bytes(conteudo)

    cliente, dados, _, ensaios = defeituoso(tmp_path, estrago)
    for rota in ("/painel", "/painel/simulado", "/api/infiltrometros", "/api/gateways", "/api/campanhas",
                 f"/painel/{ensaios['INF-01']}", "/painel/infiltrometros/INF-01"):
        assert cliente.get(rota).status_code == 200, rota
    assert "metadados ilegíveis" in cliente.get("/painel").text
    assert enviar(cliente, "INF-01", ensaios["INF-01"], 3).json["codigo"] == "ensaio_requer_intervencao"
    assert enviar(cliente, "INF-02", ensaios["INF-02"], 3).status_code == 201
    assert cliente.post(f"/api/ensaios/{ensaios['INF-01']}/encerrar").status_code == 200


def test_falha_de_gravacao_nao_confirma_e_o_reenvio_e_seguro(tmp_path, monkeypatch):
    cliente, dados = aplicacao(tmp_path)
    _, ensaios = abrir(cliente)

    def disco_cheio(_descritor):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as m:
        m.setattr(csv_repository.os, "fsync", disco_cheio)
        falha = enviar(cliente, "INF-01", ensaios["INF-01"], 1)
    assert falha.status_code == 503 and falha.json["codigo"] == "falha_de_armazenamento"
    assert dados.consultar(ensaios["INF-01"])["linhas"] == []
    assert enviar(cliente, "INF-02", ensaios["INF-02"], 1).status_code == 201
    assert enviar(cliente, "INF-01", ensaios["INF-01"], 1).json["resultado"] == "gravada"


def test_queda_abrupta_do_processo_preserva_o_confirmado(tmp_path):
    codigo = ("import sys; from werkzeug.serving import make_server; from armazenamento import EnsaiosCSV\n"
              "from infiltro.main import create_app\n"
              "d = EnsaiosCSV(sys.argv[1]); s = make_server('127.0.0.1', 0, create_app(lambda: d), threaded=True)\n"
              "print(s.server_port, flush=True); s.serve_forever()")

    def subir():
        processo = subprocess.Popen([sys.executable, "-c", codigo, str(tmp_path)], cwd=RAIZ,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        return processo, f"http://127.0.0.1:{int(processo.stdout.readline())}"

    def post(url, corpo):
        import json
        pedido = urllib.request.Request(url, json.dumps(corpo).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(pedido, timeout=5) as r:
            return json.load(r)

    processo, url = subir()
    try:
        ensaio = post(url + "/api/ensaios", {"infiltrometro_id": "INF-01"})["ensaio_id"]
        for s in range(1, 21):
            post(url + "/api/medicoes", leitura("INF-01", ensaio, s))
        processo.send_signal(signal.SIGKILL)
        processo.wait()
        with pytest.raises(urllib.error.URLError):
            post(url + "/api/medicoes", leitura("INF-01", ensaio, 21))
        processo, url = subir()
        time.sleep(0.1)
        respostas = [post(url + "/api/medicoes", leitura("INF-01", ensaio, s))["resultado"] for s in (20, 21)]
        assert respostas == ["duplicada", "gravada"]
        assert len(EnsaiosCSV(tmp_path).consultar(ensaio)["linhas"]) == 21
    finally:
        processo.kill()
        processo.wait()
