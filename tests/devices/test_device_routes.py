"""Painel e API com N configurável e IDs informados explicitamente (A06, ADR-0006)."""

import pytest

from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from infiltro.modules.gateway.series import default_device_ids


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


def montar(dados, devices=("INF-01", "INF-02", "INF-03", "INF-04")):
    return create_app(lambda: dados, Settings(devices=tuple(devices))).test_client()


@pytest.mark.parametrize("n", [1, 10])
def test_configuracao_com_1_ou_10_equipamentos(dados, n):
    cliente = montar(dados, default_device_ids(n))
    pagina = cliente.get("/painel").get_data(as_text=True)
    assert f'<option value="{n}">' in pagina and f'<option value="{n + 1}">' not in pagina
    lista = cliente.get("/api/infiltrometros").json["infiltrometros"]
    assert [u["infiltrometro_id"] for u in lista] == list(default_device_ids(n))
    resposta = cliente.post("/painel/simular", data={"equipamentos": str(n), "quantidade": "5"})
    assert resposta.status_code == 303
    assert sorted(p.name for p in dados.pasta.iterdir() if p.is_dir()) == sorted(default_device_ids(n))


def test_lista_em_ordem_natural(dados):
    for i in ("INF-10", "INF-2", "INF-1"):
        dados.criar(COLUNAS, "x", infiltrometro=i, origem="equipamento", gateway="ESP-01")
    cliente = montar(dados, ())
    lista = cliente.get("/api/infiltrometros").json["infiltrometros"]
    assert [u["infiltrometro_id"] for u in lista] == ["INF-1", "INF-2", "INF-10"]
    (esp,) = cliente.get("/api/gateways").json["gateways"]
    assert esp["infiltrometros"] == ["INF-1", "INF-2", "INF-10"]


def test_controle_abre_ensaios_para_ids_informados(dados):
    cliente = montar(dados)
    resposta = cliente.post("/painel/ensaios", data={"gateway": "ESP-01", "nome": "Campo",
                                                     "infiltrometros": "SOLO_7, INF-12"})
    assert resposta.status_code == 303
    lista = {u["infiltrometro_id"]: u for u in cliente.get("/api/infiltrometros").json["infiltrometros"]}
    assert lista["SOLO_7"]["ensaio_ativo"] and lista["INF-12"]["ensaio_ativo"]
    assert not lista["INF-01"]["ensaio_ativo"]
    assert cliente.get("/painel/infiltrometros/SOLO_7").status_code == 200
    assert cliente.get("/api/gateways/ESP-01").json["infiltrometros"] == ["INF-12", "SOLO_7"]


def test_simulacao_aceita_ids_informados_fora_da_lista(dados):
    cliente = montar(dados)
    resposta = cliente.post("/painel/simular", data={"quantidade": "5", "infiltrometros": "INF-07 INF-30"})
    assert resposta.status_code == 303
    for infiltrometro in ("INF-07", "INF-30"):
        (ensaio,) = dados.infiltrometro(infiltrometro)["lista_ensaios"]
        assert ensaio["quantidade"] == 5 and ensaio["encerrado"] and ensaio["origem"] == "simulado"
        assert {r["nivel_mm"] for r in dados.ler(ensaio["id"])} == {""}


@pytest.mark.parametrize("rota, campos", [
    ("/painel/ensaios", {"gateway": "ESP-01", "nome": "x", "infiltrometros": "../etc"}),
    ("/painel/ensaios", {"gateway": "ESP-01", "nome": "x", "infiltrometros": "INF-01;INF-02"}),
    ("/painel/simular", {"quantidade": "5", "infiltrometros": "a b c/d"}),
])
def test_ids_informados_invalidos_sao_recusados_sem_gravar(dados, rota, campos):
    resposta = montar(dados).post(rota, data=campos)
    assert resposta.status_code == 400 and "ID" in resposta.json["erro"]
    assert not any(dados.pasta.iterdir())


def test_equipamento_desconhecido_ou_invalido_da_404(dados):
    cliente = montar(dados)
    assert cliente.get("/painel/infiltrometros/INF-99").status_code == 404
    assert cliente.get("/api/infiltrometros/INF-99").status_code == 404
    assert cliente.get("/api/infiltrometros/x%20y").status_code == 404
    assert cliente.get("/api/infiltrometros/INF-01").status_code == 200  # conhecido, mesmo sem dados
    assert not any(dados.pasta.iterdir())
