"""Fluxos no navegador (B02, B05): Chrome instalado, servidor local e nenhum acesso externo.

Sem Playwright (``requirements-dev.txt``) ou sem Google Chrome, os testes são pulados.
"""

import csv
import io
from threading import Thread

import pytest
from werkzeug.serving import make_server

from armazenamento import EnsaiosCSV
from infiltro.main import create_app

playwright = pytest.importorskip("playwright.sync_api")

CINCO = "INF-01, INF-02, INF-03, INF-04, INF-05"


@pytest.fixture(scope="module")
def navegador():
    with playwright.sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except playwright.Error as erro:
            pytest.skip(f"Google Chrome indisponível: {str(erro).splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture
def servidor(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    srv = make_server("127.0.0.1", 0, create_app(storage_provider=lambda: dados), threaded=True)
    thread = Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    srv.url = f"http://127.0.0.1:{srv.server_port}"
    srv.dados = dados
    yield srv
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def pagina(navegador, servidor):
    contexto = navegador.new_context(base_url=servidor.url, viewport={"width": 1280, "height": 800},
                                     accept_downloads=True)
    # Só o servidor local: qualquer pedido externo falha e é registrado.
    externos = []
    contexto.route("**/*", lambda rota: rota.continue_() if rota.request.url.startswith(servidor.url)
                   else (externos.append(rota.request.url), rota.abort()))
    page = contexto.new_page()
    erros = []
    page.on("pageerror", lambda erro: erros.append(str(erro)))
    yield page
    contexto.close()
    assert not externos and not erros, (externos, erros)


def simular(page, ids=CINCO, envio="agora", leituras="5"):
    page.goto("/painel/simulado")
    page.fill("#ids-infiltrometros", ids)
    page.select_option("#quantidade", leituras)
    page.select_option("#envio", envio)
    with page.expect_navigation():
        page.get_by_role("button", name="Iniciar simulação").click()


def baixar(page, seletor):
    with page.expect_download() as espera:
        page.locator(seletor).first.click()
    download = espera.value
    texto = open(download.path(), encoding="utf-8-sig", newline="").read()
    return download.suggested_filename, list(csv.DictReader(io.StringIO(texto), delimiter=";"))


def ambiente(page):
    return page.locator("html").get_attribute("data-ambiente")


def linhas_da_visao(page):
    page.wait_for_selector("#visao-corpo tr")
    return page.locator("#visao-corpo tr").count()


def test_roteiro_de_apresentacao(pagina):
    pagina.goto("/painel")
    assert ambiente(pagina) == "real"
    assert pagina.locator(".ambiente-atual").inner_text().strip() == "REAL"
    playwright.expect(pagina.locator("#estado-coleta")).to_have_text("Aguardando equipamento")
    assert pagina.locator("#visao-corpo tr").count() == 0 and pagina.locator("#form-simulacao").count() == 0

    simular(pagina)
    assert ambiente(pagina) == "simulado" and linhas_da_visao(pagina) == 5
    nome_geral, geral = baixar(pagina, "#visao-baixar")
    pagina.goto("/painel/infiltrometros/INF-02")
    assert ambiente(pagina) == "simulado"
    assert pagina.locator(".ambiente-atual").inner_text().strip() == "SIMULADO"
    nome_individual, individual = baixar(pagina, "#ensaios a:text-is('Baixar CSV')")
    assert nome_geral.startswith("campanha_") and nome_individual.startswith("INF-02_")
    assert individual == [{k: v for k, v in r.items() if k != "infiltrometro_id"}
                          for r in geral if r["infiltrometro_id"] == "INF-02"]


def test_tela_real_fica_limpa_durante_simulacao_em_tempo_real(pagina, servidor):
    simular(pagina, "INF-01", envio="tempo-real")
    pagina.goto("/painel")
    playwright.expect(pagina.locator("#estado-coleta")).to_have_text("Aguardando equipamento")
    assert pagina.locator("#visao-corpo tr").count() == 0
    playwright.expect(pagina.get_by_role("button", name="Iniciar coleta")).to_be_disabled()
    pagina.go_back()
    assert ambiente(pagina) == "simulado"
    medicoes = pagina.locator("#visao-corpo tr td:last-child")
    playwright.expect(medicoes).to_have_text("5", timeout=20_000)  # continuou com a outra tela aberta


def test_formularios_do_proprio_painel_sao_aceitos(pagina):
    """Regressão da F5: POST de formulário do próprio painel não pode receber 403."""
    pagina.goto("/painel")
    pagina.fill("#nome", "Parcela A")
    with pagina.expect_response(lambda r: r.request.method == "POST") as resposta:
        pagina.get_by_role("button", name="Iniciar coleta").click()
    assert resposta.value.status == 303
    pagina.wait_for_load_state()
    assert ambiente(pagina) == "real"
    pagina.get_by_role("button", name="Encerrar ensaio").click()
    playwright.expect(pagina.locator(".hero .estado")).to_have_text("Ensaio encerrado")


def test_campanha_vazia_troca_rapida_e_voltar(pagina):
    simular(pagina, "INF-01")
    pagina.goto("/painel")
    playwright.expect(pagina.locator("#visao-aviso")).to_contain_text("Aguardando equipamento")
    for _ in range(3):
        pagina.locator(".ambientes a", has_text="Simulação de ensaio").click()
        pagina.locator(".ambientes a", has_text="Coleta em campo").click()
    pagina.wait_for_timeout(500)
    assert ambiente(pagina) == "real" and pagina.locator("#visao-corpo tr").count() == 0
    pagina.go_back()
    assert ambiente(pagina) == "simulado" and linhas_da_visao(pagina) == 1
    pagina.reload()
    assert ambiente(pagina) == "simulado"


def test_tema_independe_do_ambiente_e_foco_e_visivel(pagina):
    pagina.goto("/painel")
    cores = {}
    for tema in ("claro", "escuro"):
        for rota in ("/painel", "/painel/simulado"):
            pagina.goto(rota)
            if pagina.locator("html").get_attribute("data-tema") != tema:
                pagina.locator(".tema").click()
            cores[rota, tema] = pagina.evaluate(
                "getComputedStyle(document.documentElement).getPropertyValue('--acao').trim()")
    assert len(set(cores.values())) == 4
    pagina.set_viewport_size({"width": 390, "height": 844})
    assert not pagina.evaluate("document.documentElement.scrollWidth > window.innerWidth")
    pagina.goto("/painel")
    for _ in range(3):
        pagina.keyboard.press("Tab")
    assert pagina.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "solid"


def test_servidor_indisponivel_mantem_ultimo_estado_e_avisa(pagina, servidor):
    simular(pagina, "INF-01")
    pagina.goto("/painel/simulado")  # com um só equipamento, o formulário abre o ensaio
    assert linhas_da_visao(pagina) == 1
    pagina.route("**/api/**", lambda rota: rota.abort())
    playwright.expect(pagina.locator("#visao-aviso")).to_contain_text("Sem atualização", timeout=10_000)
    assert pagina.locator("#visao-corpo tr").count() == 1


def test_serie_incremental_igual_a_persistida(pagina, servidor):
    """B03: só o que é novo é pedido, e a tela termina igual ao CSV, inclusive com chegada 3, 1, 2."""
    api = pagina.request
    aberto = api.post("/api/ensaios", data={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01",
                                            "origem": "simulado"}).json()

    def enviar(sequencia):
        api.post("/api/medicoes", data={
            "infiltrometro_id": "INF-01", "ensaio_id": aberto["ensaio_id"], "sequencia": sequencia,
            "tempo_ms": sequencia, "pressao_ar_kpa": 1.0, "pressao_coluna_agua_kpa": 2.0})

    pedidos = []
    pagina.on("request", lambda r: "/medicoes?" in r.url and pedidos.append(r.url))
    enviar(3)
    pagina.goto(f"/painel/infiltrometros/INF-01?ensaio={aberto['ensaio_id']}")
    linhas = pagina.locator("#corpo-medicoes tr td:first-child")
    playwright.expect(linhas).to_have_text(["3"])
    for s in (1, 2, 1, *range(4, 1205)):
        enviar(s)
    playwright.expect(linhas).to_have_count(1204, timeout=20_000)
    mostradas = [int(t) for t in linhas.all_inner_texts()]
    assert mostradas == [int(r["sequencia"]) for r in servidor.dados.consultar(aberto["ensaio_id"])["linhas"]]
    assert any("desde=1-3" in url for url in pedidos)
    pagina.goto("/painel")
    pagina.go_back()
    playwright.expect(linhas).to_have_count(1204, timeout=20_000)


def test_campanha_sem_leituras_tem_nome_de_arquivo_e_so_cabecalho(pagina):
    aberto = pagina.request.post("/api/ensaios", data={
        "infiltrometro_id": "INF-03", "gateway_id": "ESP-01", "origem": "simulado"}).json()
    pagina.goto("/painel/simulado")
    playwright.expect(pagina.locator("#visao-id")).to_have_text(aberto["campanha_id"][:8])
    playwright.expect(pagina.locator("#visao-corpo tr td:last-child")).to_have_text("0")
    nome, linhas = baixar(pagina, "#visao-baixar")
    assert nome == f"campanha_{aberto['campanha_id']}_geral.csv" and linhas == []


def test_leitura_ilegivel_aparece_marcada_nas_duas_visoes(pagina, servidor):
    simular(pagina, "INF-01")
    (ensaio,) = [e for e in servidor.dados.historico()]
    caminho = servidor.dados.pasta / "INF-01" / f"{ensaio['id']}.csv"
    linhas = caminho.read_bytes().split(b"\r\n")
    campos = linhas[-2].split(b";")
    campos[linhas[0].decode("utf-8-sig").split(";").index("pressao_ar_kpa")] = b"abc"  # última leitura
    linhas[-2] = b";".join(campos)
    caminho.write_bytes(b"\r\n".join(linhas))
    for rota in ("/painel/simulado", f"/painel/infiltrometros/INF-01?ensaio={ensaio['id']}"):
        pagina.goto(rota)
        playwright.expect(pagina.get_by_text("⚠ ilegível: abc").first).to_be_visible()
    playwright.expect(pagina.locator("#ind-ar")).to_have_text("⚠ ilegível: abc")
    assert "NaN" not in (pagina.locator("#grafico-ar path").get_attribute("d") or "")
