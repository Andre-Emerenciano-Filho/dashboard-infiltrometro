"""Controle de ensaios com uma única ESP (gateway) repassando as leituras de todos os infiltrômetros."""

import csv
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import app
from armazenamento import EnsaiosCSV
from selecao import SelecaoInvalida, selecionar_gateway
from simulador import GATEWAYS, INFILTROMETROS, leitura_simulada

RAIZ = Path(__file__).resolve().parent.parent
ESP = GATEWAYS[0]


@pytest.fixture
def dados(tmp_path, monkeypatch):
    storage = EnsaiosCSV(tmp_path)
    monkeypatch.setattr(app, "dados", storage)
    return storage


@pytest.fixture
def cliente(dados):
    return app.app.test_client()


def _linhas(dados, infiltrometro):
    (arquivo,) = (dados.pasta / infiltrometro).glob("*.csv")
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        return arquivo.stem, list(csv.DictReader(f, delimiter=";"))


def test_selecao_do_gateway():
    assert selecionar_gateway(None, ("ESP-01",)) == "ESP-01"  # só há uma ESP: vale ela
    assert selecionar_gateway(" ESP-02 ", ("ESP-01", "ESP-02")) == "ESP-02"
    for invalido in ("ESP-09", 1, ["ESP-01"]):
        with pytest.raises(SelecaoInvalida):
            selecionar_gateway(invalido, ("ESP-01",))
    with pytest.raises(SelecaoInvalida, match="Escolha o gateway"):
        selecionar_gateway("", ("ESP-01", "ESP-02"))


def test_api_aceita_gateway_opcional_e_valida_o_vinculo(cliente, dados):
    com = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": ESP})
    assert com.status_code == 201 and com.json["gateway_id"] == ESP
    ensaio = com.json["ensaio_id"]
    assert dados.consultar(ensaio)["gateway_id"] == ESP
    assert cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 1, 0, ESP)).status_code == 201
    # Sem gateway_id na leitura continua valendo (contrato anterior).
    assert cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 2, 1000)).status_code == 201
    outra = cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 3, 2000, "ESP-99"))
    assert outra.status_code == 409 and "gateway" in outra.json["erro"]
    invalida = cliente.post("/api/medicoes", json=leitura_simulada("INF-01", ensaio, 3, 2000, "x y"))
    assert invalida.status_code == 400
    assert cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": 7}).status_code == 400
    # Ensaio criado sem gateway (fluxo antigo) não aceita leituras atribuídas a uma ESP.
    antigo = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-02"}).json["ensaio_id"]
    assert dados.consultar(antigo)["gateway_id"] is None
    assert cliente.post("/api/medicoes", json=leitura_simulada("INF-02", antigo, 1, 0, ESP)).status_code == 409
    _, linhas = _linhas(dados, "INF-01")
    assert [r["sequencia"] for r in linhas] == ["1", "2"]
    assert "gateway_id" not in linhas[0]  # o CSV de dados brutos não mudou de formato


@pytest.mark.parametrize("quantidade", [1, 3])
def test_simulacao_usa_uma_esp_e_mantem_dados_separados(cliente, dados, quantidade):
    resposta = cliente.post("/painel/simular", data={"gateway": ESP, "equipamentos": quantidade, "quantidade": 5})
    assert resposta.status_code == 303
    escolhidos = INFILTROMETROS[:quantidade]
    for infiltrometro in escolhidos:
        ensaio, linhas = _linhas(dados, infiltrometro)
        assert {r["infiltrometro_id"] for r in linhas} == {infiltrometro}
        assert {r["nivel_mm"] for r in linhas} == {""}
        assert [float(r["pressao_ar_kpa"]) for r in linhas] == [
            leitura_simulada(infiltrometro, "", s, 0)["pressao_ar_kpa"] for s in range(1, 6)]
        assert dados.consultar(ensaio)["gateway_id"] == ESP
    (esp,) = cliente.get("/api/gateways").json["gateways"]
    assert esp["gateway_id"] == ESP and esp["online"] and esp["simulado"]
    assert esp["infiltrometros"] == list(escolhidos) and esp["ensaios_ativos"] == []
    real = cliente.get("/painel").text
    assert "Aguardando equipamento" in real and f"Repassa {quantidade} infiltrômetro" not in real
    pagina = cliente.get("/painel/simulado").text
    assert "Gateway · ESP" in pagina and f"Repassa {quantidade} infiltrômetro" in pagina
    assert f"via {ESP}" in pagina  # cartões dos infiltrômetros mostram por onde chegam
    individual = cliente.get(f"/painel/infiltrometros/{escolhidos[-1]}").text
    assert f"repassadas pela ESP <strong>{ESP}</strong>" in individual


def test_controle_de_ensaios_com_quantidade_e_gateway(cliente, dados):
    pagina = cliente.get("/painel").text
    assert "Coletas em andamento" in pagina
    controle = pagina.split('id="config"', 1)[1]  # configuração manual (C03)
    seletor = controle.split('name="equipamentos"', 1)[1].split("</select>", 1)[0]
    valores = [int(t.split('"', 1)[0]) for t in seletor.split('<option value="')[1:]]
    assert valores == list(range(1, len(INFILTROMETROS) + 1))
    assert f'<option value="{ESP}">' in controle.split('name="gateway"', 1)[1]

    resposta = cliente.post("/painel/ensaios", data={"gateway": ESP, "equipamentos": "2", "nome": "Parcela A"})
    assert resposta.status_code == 303 and "/painel/campanhas/" in resposta.location
    esp = cliente.get(f"/api/gateways/{ESP}").json
    ativos = {a["infiltrometro_id"]: a["ensaio_id"] for a in esp["ensaios_ativos"]}
    assert list(ativos) == ["INF-01", "INF-02"] and not esp["online"]
    for _infiltrometro, ensaio in ativos.items():
        meta = dados.consultar(ensaio)
        assert meta["origem"] == "equipamento" and meta["nome"] == "Parcela A" and meta["linhas"] == []
    assert not (dados.pasta / "INF-03").exists()
    lista = cliente.get("/painel").text
    assert "Parcela A</strong></a> <small class=\"codigo-curto\">via ESP-01 · 2 ensaios ativos" in lista

    # Um infiltrômetro com ensaio ativo não ganha outro: a ESP não saberia qual usar.
    repetido = cliente.post("/painel/ensaios", data={"gateway": ESP, "equipamentos": "3", "nome": "B"})
    assert repetido.status_code == 409 and "INF-01, INF-02" in repetido.json["erro"]
    assert not (dados.pasta / "INF-03").exists()

    # A ESP intercala as leituras; cada uma vai para o CSV do próprio infiltrômetro.
    for seq in (1, 2):
        for infiltrometro, ensaio in ativos.items():
            corpo = leitura_simulada(infiltrometro, ensaio, seq, (seq - 1) * 1000, ESP)
            assert cliente.post("/api/medicoes", json=corpo).status_code == 201
    for infiltrometro in ativos:
        assert [r["infiltrometro_id"] for r in _linhas(dados, infiltrometro)[1]] == [infiltrometro] * 2
    assert cliente.get(f"/api/gateways/{ESP}").json["infiltrometros_online"] == ["INF-01", "INF-02"]

    encerrar = cliente.post(f"/api/gateways/{ESP}/encerrar")
    assert encerrar.status_code == 200 and sorted(encerrar.json["encerrados"]) == sorted(ativos.values())
    assert cliente.get(f"/api/gateways/{ESP}").json["ensaios_ativos"] == []
    assert all(dados.consultar(e)["encerrado"] for e in ativos.values())


def test_controle_com_um_equipamento_abre_o_ensaio(cliente, dados):
    resposta = cliente.post("/painel/ensaios", data={"equipamentos": "1", "nome": "Só um"})
    assert resposta.status_code == 303 and "/painel/campanhas/" in resposta.location
    pagina = cliente.get(resposta.location).text
    assert "via <strong>ESP-01</strong> · 1 infiltrômetro" in pagina and 'data-id="INF-01"' in pagina


@pytest.mark.parametrize("campos", [
    {"gateway": "ESP-09", "equipamentos": "2", "nome": "A"},
    {"gateway": ESP, "equipamentos": "0", "nome": "A"},
    {"gateway": ESP, "equipamentos": "2", "nome": ""},
    {"gateway": ESP, "equipamentos": "2", "nome": "a\nb"},
])
def test_controle_recusa_escolha_invalida_sem_gravar(cliente, dados, campos):
    resposta = cliente.post("/painel/ensaios", data=campos)
    assert resposta.status_code == 400 and resposta.json["erro"]
    assert not list(dados.pasta.iterdir())


def test_gateway_fica_offline_e_desconhecido_da_404(cliente, dados):
    cliente.post("/painel/simular", data={"equipamentos": "2", "quantidade": "5"})
    (esp,) = dados.gateways(GATEWAYS)
    assert esp["online"]
    (depois,) = dados.gateways(GATEWAYS, momento=datetime.now().astimezone() + timedelta(minutes=5))
    assert not depois["online"] and depois["ultima_leitura"] == esp["ultima_leitura"]
    assert cliente.get("/api/gateways/ESP-77").status_code == 404
    assert cliente.post("/api/gateways/ESP-77/encerrar").status_code == 404
    vazio = cliente.get(f"/api/gateways/{ESP}").json
    assert vazio["infiltrometros"] == ["INF-01", "INF-02"]


def test_simulador_de_linha_de_comando_aceita_gateway():
    comando = [sys.executable, str(RAIZ / "simulador.py"), "--url", "http://127.0.0.1:9", "--quantidade", "1"]
    ambos = subprocess.run(comando + ["--gateway", ESP, "--sem-gateway"], capture_output=True, text=True, cwd=RAIZ)
    assert ambos.returncode == 2
    ajuda = subprocess.run([sys.executable, str(RAIZ / "simulador.py"), "--help"], capture_output=True, text=True,
                           cwd=RAIZ)
    assert "--gateway" in ajuda.stdout and "--sem-gateway" in ajuda.stdout
