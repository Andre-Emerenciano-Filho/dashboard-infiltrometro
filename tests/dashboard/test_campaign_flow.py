"""Início pelos cartões, tela da coleta e encerramento preso à campanha (C03–C06), pelo cliente Flask."""

import threading
import time

import pytest

from armazenamento import EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from infiltro.modules.dashboard.campaign_view import participant_state
from infiltro.modules.dashboard.runtime import runtime
from infiltro.modules.gateway.mock_inventory import parse_layout


def montar(tmp_path, layout="ESP-01:5:1"):
    dados = EnsaiosCSV(tmp_path)
    app = create_app(lambda: dados, Settings(simulated_inventory=parse_layout(layout)))
    return app, app.test_client(), dados


@pytest.fixture
def ambiente(tmp_path):
    return montar(tmp_path)


def iniciar(cliente, ids, gateway="ESP-01", **extra):
    campos = {"selecao": "cartoes", "gateway": gateway, "infiltrometro": list(ids), "quantidade": "5",
              "envio": "agora", "nome": "Demonstração", **extra}
    return cliente.post("/painel/simular", data=campos)


def participantes(cliente, local):
    return [p["infiltrometro_id"] for p in cliente.get("/api/campanhas/" + local.rsplit("/", 1)[1]).json[
        "participantes"]]


def test_so_os_marcados_participam(ambiente):
    _app, cliente, _dados = ambiente
    resposta = iniciar(cliente, ["INF-02", "INF-05"])
    assert resposta.status_code == 303 and "/painel/campanhas/" in resposta.location
    assert participantes(cliente, resposta.location) == ["INF-02", "INF-05"]
    resumo = cliente.get("/api/campanhas/" + resposta.location.rsplit("/", 1)[1]).json
    assert resumo["nome"] == "Demonstração" and resumo["totais"]["medicoes"] == 10 and not resumo["ativa"]
    assert {p["estado"] for p in resumo["participantes"]} == {"Encerrado"}


@pytest.mark.parametrize(("layout", "esperado"), [
    ("ESP-01:1:0", ["INF-01"]),
    ("ESP-01:5:1", [f"INF-0{i}" for i in range(1, 6)]),
    ("ESP-01:8:0", [f"INF-0{i}" for i in range(1, 9)]),
])
def test_um_cinco_e_mais_de_cinco_sem_quantidade_fixa(tmp_path, layout, esperado):
    _app, cliente, _dados = montar(tmp_path, layout)
    pagina = cliente.get("/painel/simulado").text
    assert pagina.count('name="infiltrometro"') == len(esperado) + layout.endswith(":1")
    assert f"<strong>{len(esperado)}</strong> selecionado" in pagina
    resposta = iniciar(cliente, esperado)
    assert participantes(cliente, resposta.location) == esperado


def test_zero_disponiveis_bloqueia_o_inicio(tmp_path):
    _app, cliente, dados = montar(tmp_path, "ESP-01:0:2")
    pagina = cliente.get("/painel/simulado").text
    assert 'id="sem-disponiveis" class="falha">' in pagina and 'class="iniciar" disabled' in pagina
    resposta = iniciar(cliente, ["INF-01"])
    assert resposta.status_code == 409 and "INF-01: sem comunicação" in resposta.json["erro"]
    assert not list(dados.pasta.glob("INF-*/*.csv"))


def test_varias_esps_pedem_escolha_e_cada_uma_tem_os_seus(tmp_path):
    _app, cliente, _dados = montar(tmp_path, "ESP-01:5:1,ESP-02:3:0")
    pagina = cliente.get("/painel/simulado").text
    assert "Escolha a ESP que vai repassar as leituras." in pagina and 'name="infiltrometro"' not in pagina
    escolhida = cliente.get("/painel/simulado?esp=ESP-02").text
    assert 'value="INF-07"' in escolhida and 'value="INF-01"' not in escolhida
    assert iniciar(cliente, ["INF-01"], gateway="ESP-02").status_code == 409  # não é da ESP-02
    assert participantes(cliente, iniciar(cliente, ["INF-08"], gateway="ESP-02").location) == ["INF-08"]


def test_ocupado_bloqueado_conflito_e_nada_parcial(ambiente):
    _app, cliente, dados = ambiente
    cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-03", "gateway_id": "ESP-02"})
    pagina = cliente.get("/painel/simulado").text
    assert 'value="INF-03" disabled>' in pagina and "Em outro ensaio ativo" in pagina
    resposta = iniciar(cliente, ["INF-02", "INF-03"])
    assert resposta.status_code == 409 and "INF-03: em outro ensaio ativo" in resposta.json["erro"]
    assert not (dados.pasta / "INF-02").exists()


def test_cartoes_vazios_e_nome_invalido_sao_recusados(ambiente):
    _app, cliente, dados = ambiente
    vazio = cliente.post("/painel/simular", data={"selecao": "cartoes", "quantidade": "5", "nome": "x"})
    assert vazio.status_code == 400 and vazio.json["erro"] == "Selecione ao menos um infiltrômetro."
    for nome in ("x" * 81, "a\nb"):
        assert iniciar(cliente, ["INF-01"], nome=nome).status_code == 400
    assert not list(dados.pasta.glob("INF-*/*.csv"))
    assert 'value="Simulação ' in cliente.get("/painel/simulado").text  # nome sugerido, editável


def test_duas_abas_ao_mesmo_tempo_nao_duplicam(ambiente):
    _app, cliente, dados = ambiente
    respostas, largada = [], threading.Barrier(2)

    def pedir():
        largada.wait()
        respostas.append(iniciar(cliente, ["INF-01", "INF-02"]).status_code)

    tarefas = [threading.Thread(target=pedir) for _ in range(2)]
    for t in tarefas:
        t.start()
    for t in tarefas:
        t.join()
    assert sorted(respostas) == [303, 409]
    assert len(list(dados.pasta.glob("INF-*/*.csv"))) == 2


def test_novo_inicio_nao_entra_na_coleta_ativa_da_mesma_esp(ambiente):
    _app, cliente, dados = ambiente
    primeira = iniciar(cliente, ["INF-01", "INF-02"], quantidade="20", envio="tempo-real")
    segunda = iniciar(cliente, ["INF-03"], nome="Teste B")
    assert segunda.status_code == 409 and "já tem a coleta “Demonstração” em andamento" in segunda.json["erro"]
    assert not (dados.pasta / "INF-03").exists()
    cliente.post(f"/api/campanhas/{primeira.location.rsplit('/', 1)[1]}/encerrar")


def test_falha_no_envio_da_simulacao_encerra_os_ensaios(ambiente, monkeypatch):
    _app, cliente, _dados = ambiente

    def quebra(*_args, **_kwargs):
        raise RuntimeError("falha simulada no envio")

    monkeypatch.setattr("infiltro.modules.gateway.mock_gateway.MockGateway.run", quebra)
    resposta = iniciar(cliente, ["INF-01", "INF-02"], envio="tempo-real")
    campanha = resposta.location.rsplit("/", 1)[1]
    for _ in range(50):
        if not cliente.get(f"/api/campanhas/{campanha}").json["ativa"]:
            break
        time.sleep(0.05)
    resumo = cliente.get(f"/api/campanhas/{campanha}").json
    assert not resumo["ativa"] and all(p["encerrado"] for p in resumo["participantes"])
    assert 'value="INF-01" checked' in cliente.get("/painel/simulado").text.replace("\n", "")


def test_pagina_antiga_nao_encerra_a_coleta_seguinte(ambiente):
    _app, cliente, _dados = ambiente
    primeira = cliente.post("/painel/ensaios", data={"gateway": "ESP-01", "equipamentos": "2", "nome": "A"})
    a = primeira.location.rsplit("/", 1)[1]
    assert cliente.post(f"/api/campanhas/{a}/encerrar").json["encerrados"]
    segunda = cliente.post("/painel/ensaios", data={"gateway": "ESP-01", "equipamentos": "2", "nome": "B"})
    b = segunda.location.rsplit("/", 1)[1]
    repetido = cliente.post(f"/api/campanhas/{a}/encerrar").json  # botão da página antiga
    assert repetido == {"campanha_id": a, "encerrados": [], "ja_encerrada": True, "estado": "encerrada"}
    assert cliente.get(f"/api/campanhas/{b}").json["ativa"]
    pagina = cliente.get("/painel").text
    assert f'data-campanha="{b}"' in pagina and "encerrar-antigos" not in pagina


def test_encerrar_interrompe_a_simulacao_em_tempo_real_e_outra_termina(tmp_path):
    app, cliente, dados = montar(tmp_path, "ESP-01:5:1,ESP-02:3:0")
    longa = iniciar(cliente, ["INF-01", "INF-02"], quantidade="20", envio="tempo-real")
    curta = iniciar(cliente, ["INF-07"], gateway="ESP-02", quantidade="5", envio="tempo-real")
    a, b = (r.location.rsplit("/", 1)[1] for r in (longa, curta))
    with app.app_context():
        assert runtime().simulation_runner.is_running(a)
        assert 'data-simulacao="sim"' in cliente.get(f"/painel/campanhas/{a}").text
        time.sleep(1.5)
        encerrado = cliente.post(f"/api/campanhas/{a}/encerrar").json
        assert sorted(encerrado["encerrados"]) and not runtime().simulation_runner.is_running(a)
    resumo = cliente.get(f"/api/campanhas/{a}").json
    assert not resumo["ativa"] and 0 < resumo["totais"]["medicoes"] < 40
    medicoes = resumo["totais"]["medicoes"]
    time.sleep(1.2)
    assert cliente.get(f"/api/campanhas/{a}").json["totais"]["medicoes"] == medicoes  # nada chega depois
    for _ in range(80):  # a outra segue até o fim natural
        if not cliente.get(f"/api/campanhas/{b}").json["ativa"]:
            break
        time.sleep(0.1)
    final = cliente.get(f"/api/campanhas/{b}").json
    assert not final["ativa"] and final["totais"]["medicoes"] == 5
    pagina = cliente.get(f"/painel/campanhas/{b}").text
    assert 'id="baixar-bruto-geral"' in pagina and "Coleta encerrada" in pagina


def test_tela_da_coleta_ativa_e_sem_leituras(ambiente):
    _app, cliente, _dados = ambiente
    resposta = cliente.post("/painel/ensaios", data={"gateway": "ESP-01", "equipamentos": "2", "nome": "Campo"})
    pagina = cliente.get(resposta.location).text
    assert "Encerrar coleta" in pagina and "Baixar CSV bruto geral (parcial)" in pagina
    assert pagina.count(">Aguardando primeira leitura<") == 2
    campanha = resposta.location.rsplit("/", 1)[1]
    cliente.post(f"/api/campanhas/{campanha}/encerrar")
    assert "Nenhuma leitura foi registrada nesta coleta" in cliente.get(resposta.location).text
    assert cliente.get("/painel/campanhas/00000000-0000-0000-0000-000000000000").status_code == 404


@pytest.mark.parametrize(("sessao", "status", "estado"), [
    ({"encerrado": False, "quantidade": 0}, {}, "Aguardando primeira leitura"),
    ({"encerrado": False, "quantidade": 3}, {"online": True}, "Recebendo"),
    ({"encerrado": False, "quantidade": 3}, {"online": False}, "Sem comunicação"),
    ({"encerrado": False, "quantidade": 3, "defeito": "x"}, {"online": True}, "Falha de leitura"),
    ({"encerrado": False, "quantidade": 3}, {"diagnostico": "falha"}, "Falha de leitura"),
    ({"encerrado": True, "quantidade": 3}, {"online": True}, "Encerrado"),
])
def test_estados_dos_participantes(sessao, status, estado):
    assert participant_state(sessao, status) == estado


def test_dois_inicios_simultaneos_na_mesma_esp_nao_se_fundem(ambiente):
    app, _cliente, dados = ambiente
    for _ in range(3):
        respostas, largada = [], threading.Barrier(2)

        def pedir(ids, respostas=respostas, largada=largada):
            cliente = app.test_client()
            largada.wait()
            respostas.append(iniciar(cliente, ids))

        tarefas = [threading.Thread(target=pedir, args=(ids,))
                   for ids in (["INF-01", "INF-02"], ["INF-03", "INF-04"])]
        for t in tarefas:
            t.start()
        for t in tarefas:
            t.join()
        assert sorted(r.status_code for r in respostas) == [303, 409], "duas abas caíram na mesma coleta"
        campanha = next(r.location for r in respostas if r.status_code == 303).rsplit("/", 1)[1]
        app.test_client().post(f"/api/campanhas/{campanha}/encerrar")


def test_ultima_leitura_de_uma_coleta_nao_vem_de_outra(ambiente):
    _app, cliente, _dados = ambiente
    a = iniciar(cliente, ["INF-01"]).location.rsplit("/", 1)[1]
    antes = cliente.get(f"/api/campanhas/{a}").json["totais"]["ultima_leitura"]
    time.sleep(0.01)
    iniciar(cliente, ["INF-01"])
    assert cliente.get(f"/api/campanhas/{a}").json["totais"]["ultima_leitura"] == antes


@pytest.mark.parametrize("linha", [b"2026-12-16T00:00:00-03:00;INF-01;x;9;abc;1;1;\r\n", b"linha;curta\r\n",
                                   b"\xff\xfe;x\r\n"])
def test_linha_sem_tempo_legivel_nao_derruba_a_visao_da_coleta(ambiente, linha):
    _app, cliente, dados = ambiente
    campanha = iniciar(cliente, ["INF-01", "INF-02"]).location.rsplit("/", 1)[1]
    ensaio = cliente.get(f"/api/campanhas/{campanha}").json["participantes"][0]["ensaio_id"]
    caminho = dados.pasta / "INF-01" / f"{ensaio}.csv"
    caminho.write_bytes(caminho.read_bytes() + linha)
    novo = create_app(lambda: EnsaiosCSV(dados.pasta), Settings()).test_client()
    resposta = novo.get(f"/api/campanhas/{campanha}/medicoes")
    assert resposta.status_code == 200
    um, dois = resposta.json["ensaios"]
    assert len(um["medicoes"]) == 6 and "defeito" in um and len(dois["medicoes"]) == 5


def test_arquivo_alterado_depois_de_verificado_recusa_o_simplificado_com_409(ambiente):
    _app, cliente, dados = ambiente
    campanha = iniciar(cliente, ["INF-01"]).location.rsplit("/", 1)[1]
    ensaio = cliente.get(f"/api/campanhas/{campanha}").json["participantes"][0]["ensaio_id"]
    caminho = dados.pasta / "INF-01" / f"{ensaio}.csv"
    caminho.write_bytes(caminho.read_bytes() + b"linha;curta\r\n")
    for rota in (f"/api/ensaios/{ensaio}/csv", f"/api/campanhas/{campanha}/csv"):
        resposta = cliente.get(rota)
        assert resposta.status_code == 409 and "requer intervenção" in resposta.json["erro"]
