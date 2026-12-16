"""B02: ambientes real (azul) e simulado (verde) sem mistura de dados."""

import re

import pytest

from armazenamento import EnsaiosCSV
from infiltro.main import create_app


@pytest.fixture
def cliente(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    return create_app(storage_provider=lambda: dados).test_client()


def simular(cliente, ids="INF-01, INF-02, INF-03, INF-04, INF-05"):
    assert cliente.post("/painel/simular", data={"infiltrometros": ids, "quantidade": "5"}).status_code == 303


def ambiente(pagina):
    return re.search(r'<html lang="pt-BR" data-ambiente="(\w+)"', pagina)[1]


def test_real_sem_equipamento_nao_mostra_dado_nem_controle_de_simulacao(cliente):
    simular(cliente)
    for rota in ("/painel", "/painel/real"):
        pagina = cliente.get(rota).text
        assert ambiente(pagina) == "real" and "Coleta em campo" in pagina and "Aguardando equipamento" in pagina
        assert "form-simulacao" not in pagina and "Iniciar simulação" not in pagina
        assert "/painel/infiltrometros/INF-05" not in pagina and "Nenhuma coleta real salva" in pagina
        assert ">Online<" not in pagina


def test_simulado_tem_rotulo_titulo_e_dados_proprios(cliente):
    vazio = cliente.get("/painel/simulado").text
    assert ambiente(vazio) == "simulado" and "Simulação parada" in vazio and 'id="config"' not in vazio
    simular(cliente)
    pagina = cliente.get("/painel/simulado").text
    assert "<strong>SIMULADO</strong>" in pagina and "Iniciar simulação" in pagina and "INF-05" in pagina
    assert "icone-ambiente" in pagina


def test_link_direto_segue_a_origem_do_ensaio(cliente):
    simular(cliente, "INF-02")
    (campanha,) = cliente.get("/api/campanhas").json["campanhas"]
    ensaio = cliente.get(f"/api/campanhas/{campanha['campanha_id']}/medicoes").json["ensaios"][0]["ensaio_id"]
    for rota in (f"/painel/{ensaio}", f"/painel/infiltrometros/INF-02?ensaio={ensaio}",
                 f"/painel/infiltrometros/INF-02?ensaio={ensaio}&ambiente=real"):
        pagina = cliente.get(rota).text
        assert ambiente(pagina) == "simulado" and campanha["campanha_id"][:8] in pagina, rota
    real = cliente.get("/painel/infiltrometros/INF-02?ambiente=real").text
    assert ambiente(real) == "real" and ensaio not in real and "Aguardando equipamento" in real


def test_coleta_real_offline_continua_no_ambiente_real(cliente):
    aberto = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"}).json
    pagina = cliente.get("/painel").text
    assert "Coleta aberta, aguardando equipamento" in pagina and aberto["campanha_id"][:8] in pagina
    assert aberto["ensaio_id"] not in cliente.get("/painel/simulado").text


def test_filtro_de_origem_da_api_e_aditivo(cliente):
    simular(cliente, "INF-01")
    assert cliente.get("/api/campanhas?origem=equipamento").json["campanhas"] == []
    assert len(cliente.get("/api/campanhas?origem=simulado").json["campanhas"]) == 1
    real = cliente.get("/api/gateways?origem=equipamento").json
    assert real["estado_coleta"] == "Aguardando equipamento" and not real["gateways"][0]["online"]
    assert "estado_coleta" not in cliente.get("/api/gateways").json
    assert cliente.get("/api/campanhas?origem=outra").status_code == 400


def test_coleta_real_bloqueada_enquanto_a_simulacao_ocupa_a_esp(cliente):
    cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01",
                                       "origem": "simulado"})
    pagina = cliente.get("/painel").text
    assert "ocupada por uma simulação" in pagina and '<button type="submit" disabled>Iniciar coleta' in pagina
