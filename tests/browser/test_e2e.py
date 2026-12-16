"""Fluxos no navegador (B02, B05): Chrome instalado, servidor local e nenhum acesso externo.

Sem Playwright (``requirements-dev.txt``) ou sem Google Chrome, os testes são pulados.
"""

import csv
import io
from threading import Thread

import pytest
from werkzeug.serving import make_server

from armazenamento import EnsaiosCSV
from infiltro.config import Settings
from infiltro.main import create_app
from infiltro.modules.gateway.mock_inventory import parse_layout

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
def servidor(tmp_path, request):
    """``indirect`` com o inventário simulado das ESPs (``"ESP-01:5:1,ESP-02:3:0"``)."""
    dados = EnsaiosCSV(tmp_path)
    ajustes = Settings(simulated_inventory=parse_layout(request.param)) if hasattr(request, "param") else None
    srv = make_server("127.0.0.1", 0, create_app(storage_provider=lambda: dados, settings=ajustes), threaded=True)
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
    """Marca só ``ids`` nos cartões da ESP-01 e inicia; termina na tela da coleta (C03, C04)."""
    page.goto("/painel/simulado")
    page.click("#sel-limpar")
    for i in (i.strip() for i in ids.split(",")):
        page.check(f".escolha[data-id='{i}'] input")
    page.click("#avancado summary")
    page.select_option("#quantidade", leituras)
    page.select_option("#envio", envio)
    with page.expect_navigation(url="**/painel/campanhas/**"):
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
    nome_bruto, bruto = baixar(pagina, "#baixar-bruto-geral")  # término automático: só baixar
    pagina.locator(".participante[data-id='INF-02']").click()
    assert ambiente(pagina) == "simulado"
    assert pagina.locator(".ambiente-atual").inner_text().strip() == "SIMULADO"
    nome_individual_bruto, individual_bruto = baixar(pagina, "#baixar-bruto")  # dois toques
    assert nome_bruto.startswith("simulado_campanha_") and nome_bruto.endswith("_geral_bruto.csv")
    colunas = list(individual_bruto[0])
    assert individual_bruto == [{c: r[c] for c in colunas} for r in bruto if r["infiltrometro_id"] == "INF-02"]
    pagina.goto("/painel/simulado")
    nome_geral, geral = baixar(pagina, "#visao-baixar")
    pagina.goto("/painel/infiltrometros/INF-02")
    nome_individual, individual = baixar(pagina, "#ensaios a:text-is('Baixar CSV')")
    assert nome_geral.startswith("campanha_") and nome_individual.startswith("INF-02_")
    assert individual == [{k: v for k, v in r.items() if k != "infiltrometro_id"}
                          for r in geral if r["infiltrometro_id"] == "INF-02"]


def test_tela_real_fica_limpa_durante_simulacao_em_tempo_real(pagina, servidor):
    simular(pagina, "INF-01", envio="tempo-real")
    pagina.goto("/painel")
    playwright.expect(pagina.locator("#estado-coleta")).to_have_text("Aguardando equipamento")
    assert pagina.locator("#visao-corpo tr").count() == 0
    pagina.click("#manual summary")  # configuração manual, recolhida (C03)
    playwright.expect(pagina.get_by_role("button", name="Iniciar coleta")).to_be_disabled()
    pagina.go_back()
    assert ambiente(pagina) == "simulado"
    medicoes = pagina.locator("#visao-corpo tr td:last-child")
    playwright.expect(medicoes).to_have_text("5", timeout=20_000)  # continuou com a outra tela aberta


def test_formularios_do_proprio_painel_sao_aceitos(pagina):
    """Regressão da F5: POST de formulário do próprio painel não pode receber 403."""
    pagina.goto("/painel")
    pagina.click("#manual summary")
    pagina.fill("#nome", "Parcela A")
    with pagina.expect_response(lambda r: r.request.method == "POST") as resposta:
        with pagina.expect_navigation(url="**/painel/campanhas/**"):
            pagina.get_by_role("button", name="Iniciar coleta").click()
    assert resposta.value.status == 303
    assert ambiente(pagina) == "real"
    pagina.get_by_role("button", name="Encerrar coleta").click()
    pagina.click("#confirmar-sim")
    playwright.expect(pagina.locator(".hero .estado")).to_have_text("Coleta encerrada")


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
    pagina.goto("/painel/simulado")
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
    playwright.expect(linhas).to_have_count(1204, timeout=20_000)  # as novas entram no topo
    mostradas = [int(t) for t in linhas.all_inner_texts()]
    persistidas = [int(r["sequencia"]) for r in servidor.dados.consultar(aberto["ensaio_id"])["linhas"]]
    assert mostradas == persistidas[::-1]  # mais recentes primeiro, sem duplicar o reenvio
    assert any("desde=1-3" in url for url in pedidos)
    pagina.goto("/painel")
    pagina.go_back()
    playwright.expect(linhas).to_have_count(50, timeout=20_000)  # C08: abertura limitada
    assert [int(t) for t in linhas.all_inner_texts()] == persistidas[::-1][:50]
    pagina.click("#mais-medicoes")
    playwright.expect(linhas).to_have_count(100)
    assert [int(t) for t in linhas.all_inner_texts()] == persistidas[::-1][:100]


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


# ---------------------------------------------------------------- C02: interface compartilhada
CONTRASTE = """() => {
  const rgb = (c) => c.match(/[\\d.]+/g).map(Number);
  const luz = ([r, g, b]) => [r, g, b].map((v) => v / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const razao = (a, b) => { const [x, y] = [luz(a), luz(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
  const fundos = (el) => {
    for (let n = el; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      const degrade = s.backgroundImage.startsWith("linear-gradient") && s.backgroundImage.match(/rgb\\([^)]*\\)/g);
      if (degrade) return degrade.map(rgb);
      const cor = rgb(s.backgroundColor);
      if (cor.length === 3 || cor[3] > 0) return [cor];
    }
    return [[255, 255, 255]];
  };
  const falhas = [];
  for (const el of document.querySelectorAll("body *:not(svg *):not(script)")) {
    const texto = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    const s = getComputedStyle(el);
    if (!texto || !el.checkVisibility() || el.closest(".skip, option, select:disabled, button:disabled")) continue;
    const grande = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && Number(s.fontWeight) >= 700);
    const pior = Math.min(...fundos(el).map((f) => razao(rgb(s.color), f)));
    if (pior < (grande ? 3 : 4.5) || parseFloat(s.fontSize) < 16) {
      falhas.push(`${el.tagName}.${el.className} "${el.textContent.trim().slice(0, 30)}" `
        + `${pior.toFixed(2)} ${s.fontSize}`);
    }
  }
  return falhas;
}"""

PEQUENOS = """() => [...document.querySelectorAll(
    "button, input:not([type=hidden]):not([type=checkbox]), select, summary, header a, .botao, .secundario,"
    + " td a, .escolha, .esps a, .colegas a, .participante")]
  .filter((el) => el.checkVisibility() && !el.matches(".skip") && el.getBoundingClientRect().height < 47.5)
  .map((el) => `${el.tagName}.${el.className} "${el.textContent.trim().slice(0, 30)}" `
    + Math.round(el.getBoundingClientRect().height))"""


def usar_tema(page, tema):
    if page.locator("html").get_attribute("data-tema") != tema:
        page.locator(".tema").click()


@pytest.mark.parametrize("tema", ["claro", "escuro"])
@pytest.mark.parametrize("ambiente_", ["real", "simulado"])
def test_c02_contraste_texto_e_alvos_nos_quatro_pares(pagina, servidor, ambiente_, tema):
    simular(pagina, "INF-01, INF-02")
    pagina.request.post("/api/ensaios", data={"infiltrometro_id": "INF-03", "gateway_id": "ESP-01"})
    origem = "simulado" if ambiente_ == "simulado" else "equipamento"
    ensaio = next(e for e in servidor.dados.historico() if e["origem"] == origem)
    rotas = [f"/painel/{ambiente_}", f"/painel/{ensaio['id']}", f"/painel/campanhas/{ensaio['campanha_id']}",
             f"/painel/infiltrometros/{ensaio['infiltrometro_id']}?ensaio={ensaio['id']}"]
    for largura in (1280, 390):
        pagina.set_viewport_size({"width": largura, "height": 800})
        for rota in rotas:
            pagina.goto(rota)
            usar_tema(pagina, tema)
            pagina.wait_for_timeout(400)  # transição de cor dos botões
            assert pagina.evaluate(CONTRASTE) == [], (rota, largura)
            assert pagina.evaluate(PEQUENOS) == [], (rota, largura)
            assert not pagina.evaluate("document.documentElement.scrollWidth > window.innerWidth"), rota


def test_c02_ambiente_visivel_acao_unica_e_foco(pagina):
    rotulos = {"/painel": ("REAL", "Novo ensaio"), "/painel/simulado": ("SIMULADO", "Novo ensaio")}
    for rota, (rotulo, acao) in rotulos.items():
        pagina.goto(rota)
        assert pagina.locator("header .marca").inner_text().split() == ["≋", "proj_infiltro"]
        assert pagina.locator("header .ambiente-atual .icone-ambiente").count() == 1
        principal = pagina.locator(".hero a.principal")
        playwright.expect(principal).to_have_text(acao)
        assert principal.bounding_box()["y"] + principal.bounding_box()["height"] < 800
        pagina.mouse.wheel(0, 2000)
        playwright.expect(pagina.locator("header .ambiente-atual")).to_be_in_viewport()
        assert pagina.locator("header .ambiente-atual").inner_text().strip() == rotulo
    pagina.goto("/painel")
    alcancados = []
    for _ in range(9):
        pagina.keyboard.press("Tab")
        assert pagina.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "solid"
        alcancados.append(pagina.evaluate("document.activeElement.textContent.trim().replace(/\\s+/g, ' ')"))
    assert {"Coleta em campo", "Simulação de ensaio", "Novo ensaio"} <= set(alcancados), alcancados


def test_c02_tema_vale_ao_voltar_e_trocar_de_ambiente_nao_altera_a_coleta(pagina, servidor):
    aberto = pagina.request.post("/api/ensaios", data={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"}).json()
    pagina.goto("/painel")
    usar_tema(pagina, "claro")
    pagina.locator(".ambientes a", has_text="Simulação de ensaio").click()
    usar_tema(pagina, "escuro")
    pagina.go_back()
    playwright.expect(pagina.locator("html")).to_have_attribute("data-tema", "escuro")
    assert not servidor.dados.consultar(aberto["ensaio_id"])["encerrado"]
    pagina.goto("/painel/simulado")
    assert aberto["ensaio_id"][:8] not in pagina.content()


# ---------------------------------------------------------------- C03–C09: fluxo de campo
DUAS_ESPS = "ESP-01:5:1,ESP-02:3:0"


def marcados(page):
    return page.locator(".escolha input:checked").evaluate_all("cs => cs.map(c => c.value)")


def participantes(page):
    return page.locator(".participante").evaluate_all("as => as.map(a => a.dataset.id)")


def test_c03_seleciona_dois_atualiza_e_inicia_exatamente_esses(pagina, servidor):
    pagina.goto("/painel/simulado")
    playwright.expect(pagina.locator("#contagem")).to_have_text("5 selecionados de 6")
    assert pagina.locator(".escolha[data-id='INF-06'] input").is_disabled()
    pagina.click("#sel-limpar")
    pagina.check(".escolha[data-id='INF-02'] input")
    pagina.check(".escolha[data-id='INF-05'] input")
    playwright.expect(pagina.locator("#contagem")).to_have_text("2 selecionados de 6")
    pagina.click("#sel-atualizar")
    pagina.wait_for_timeout(400)
    assert marcados(pagina) == ["INF-02", "INF-05"]  # a edição manual é preservada
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").click()
    assert participantes(pagina) == ["INF-02", "INF-05"]


def test_c03_queda_e_novidade_avisam_sem_marcar_sozinho(pagina, servidor):
    pagina.goto("/painel/simulado")
    pagina.uncheck(".escolha[data-id='INF-04'] input")  # edição manual
    ocupado = pagina.request.post("/api/ensaios",
                                  data={"infiltrometro_id": "INF-03", "gateway_id": "ESP-02"}).json()
    pagina.click("#sel-atualizar")
    aviso = pagina.locator("#selecao-aviso")
    playwright.expect(aviso).to_contain_text("INF-03 (em outro ensaio ativo) saiu da seleção")
    assert marcados(pagina) == ["INF-01", "INF-02", "INF-05"]
    pagina.request.post(f"/api/ensaios/{ocupado['ensaio_id']}/encerrar")
    pagina.click("#sel-atualizar")
    playwright.expect(aviso).to_contain_text("INF-03 ficou disponível")
    assert marcados(pagina) == ["INF-01", "INF-02", "INF-05"]
    pagina.click("#sel-disponiveis")
    assert marcados(pagina) == ["INF-01", "INF-02", "INF-03", "INF-04", "INF-05"]


@pytest.mark.parametrize("servidor", [DUAS_ESPS], indirect=True)
def test_c03_troca_de_esp_descarta_selecao_e_ignora_resposta_atrasada(pagina, servidor):
    pagina.goto("/painel/simulado")
    playwright.expect(pagina.locator("#contagem")).to_have_text("Escolha a ESP que vai repassar as leituras.")
    assert pagina.get_by_role("button", name="Iniciar simulação").is_disabled()
    retidas = []
    pagina.route("**/ESP-01/disponibilidade*", lambda rota: retidas.append(rota))
    pagina.click(".esps a[data-esp='ESP-01']")
    pagina.click(".esps a[data-esp='ESP-02']")
    playwright.expect(pagina.locator("#contagem")).to_have_text("3 selecionados de 3")
    for rota in retidas:  # a resposta da ESP-01 chega depois e é ignorada
        rota.continue_()
    pagina.unroute("**/ESP-01/disponibilidade*")
    pagina.wait_for_timeout(500)
    assert marcados(pagina) == ["INF-07", "INF-08", "INF-09"]
    assert pagina.locator("#gateway").input_value() == "ESP-02" and "esp=ESP-02" in pagina.url
    pagina.click(".esps a[data-esp='ESP-01']")
    playwright.expect(pagina.locator("#contagem")).to_have_text("5 selecionados de 6")
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").click()
    assert "via ESP-01" in pagina.locator(".hero .sub").first.inner_text()


def test_c04_um_toque_sem_digitar_e_duplo_clique(pagina, servidor):
    pagina.goto("/painel/simulado")
    caixa = pagina.get_by_role("button", name="Iniciar simulação").bounding_box()
    assert caixa["y"] + caixa["height"] <= 800  # sem rolagem em 1280 × 800
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").dblclick()
    assert participantes(pagina) == ["INF-01", "INF-02", "INF-03", "INF-04", "INF-05"]
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Simulação em andamento")
    assert len(servidor.dados.historico()) == 5  # um só envio
    pagina.click(".encerrar-campanha")
    pagina.click("#confirmar-sim")
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Coleta encerrada")


def test_c04_conflito_e_nome_invalido_aparecem_junto_ao_botao(pagina, servidor):
    pagina.goto("/painel/simulado")
    outra = pagina.context.new_page()
    outra.goto("/painel/simulado")
    with outra.expect_navigation(url="**/painel/campanhas/**"):
        outra.get_by_role("button", name="Iniciar simulação").click()
    pagina.get_by_role("button", name="Iniciar simulação").click()  # aba antiga, mesma seleção
    aviso = pagina.locator("#novo-aviso")
    playwright.expect(aviso).to_contain_text("Não iniciado. A ESP-01 já tem a coleta")
    assert "{" not in aviso.inner_text() and len(marcados(pagina)) == 5
    playwright.expect(pagina.get_by_role("button", name="Iniciar simulação")).to_be_enabled()
    pagina.evaluate("document.querySelector('#nome-simulacao').value = 'x'.repeat(81)")
    pagina.get_by_role("button", name="Iniciar simulação").click()
    playwright.expect(aviso).to_contain_text("Use um nome de 1 a 80 caracteres")
    assert len(servidor.dados.historico()) == 5
    outra.close()


@pytest.mark.parametrize("servidor", [DUAS_ESPS], indirect=True)
def test_c05_recarregar_interromper_uma_e_deixar_outra_terminar(pagina, servidor):
    pagina.goto("/painel/simulado?esp=ESP-01")
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").click()  # 20 leituras, tempo real
    longa = pagina.url
    outra = pagina.context.new_page()
    outra.goto("/painel/simulado?esp=ESP-02")
    outra.click("#titulo-novo")  # com uma coleta ativa, o novo ensaio fica recolhido
    outra.click("#avancado summary")
    outra.select_option("#quantidade", "5")
    with outra.expect_navigation(url="**/painel/campanhas/**"):
        outra.get_by_role("button", name="Iniciar simulação").click()
    pagina.wait_for_timeout(2200)
    antes = pagina.locator("#cronometro").inner_text()
    pagina.reload()
    depois = pagina.locator("#cronometro").inner_text()
    assert depois >= antes and depois != "00:00:00"  # recarregar não reinicia a coleta
    pagina.get_by_role("button", name="Encerrar coleta").click()
    playwright.expect(pagina.locator("#confirmar-texto")).to_contain_text("5 ensaios ativos da ESP-01")
    playwright.expect(pagina.locator("#confirmar-texto")).to_contain_text("simulação em andamento será interrompida")
    pagina.click("#confirmar-sim")
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Coleta encerrada")
    assert pagina.url == longa
    registros = int(pagina.locator("#tot-medicoes").inner_text())
    assert 0 < registros < 100
    playwright.expect(outra.locator("#estado-campanha")).to_have_text("Coleta encerrada", timeout=15_000)
    playwright.expect(outra.locator("#tot-medicoes")).to_have_text("15")  # 3 × 5, término natural
    playwright.expect(outra.locator("#baixar-bruto-geral")).to_be_visible()
    outra.close()


def test_c05_cancelar_devolve_o_foco_e_pagina_antiga_nao_alcanca_a_nova(pagina, servidor):
    pagina.goto("/painel/simulado")
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").click()
    antiga = pagina.context.new_page()
    antiga.goto("/painel/simulado")  # lista a coleta A com o botão de encerrar
    botao = pagina.get_by_role("button", name="Encerrar coleta")
    botao.click()
    playwright.expect(pagina.locator("#confirmar-encerramento")).to_be_visible()
    pagina.keyboard.press("Escape")
    assert pagina.evaluate("document.activeElement.classList.contains('encerrar-campanha')")
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Simulação em andamento")
    botao.click()
    pagina.click("#confirmar-sim")
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Coleta encerrada")
    pagina.goto("/painel/simulado")
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.get_by_role("button", name="Iniciar simulação").click()
    nova = pagina.url.rsplit("/", 1)[1]
    antiga.locator(".encerrar-campanha").click()
    antiga.click("#confirmar-sim")
    antiga.wait_for_url("**/painel/campanhas/**")
    assert pagina.request.get(f"/api/campanhas/{nova}").json()["ativa"]
    antiga.close()


def test_c06_tres_toques_ate_o_bruto_geral_igual_aos_individuais(pagina, servidor):
    simular(pagina, "INF-01, INF-03", envio="tempo-real", leituras="20")
    pagina.wait_for_timeout(1500)
    pagina.get_by_role("button", name="Encerrar coleta").click()  # 1
    with pagina.expect_navigation():
        pagina.click("#confirmar-sim")  # 2
    nome, geral = baixar(pagina, "#baixar-bruto-geral")  # 3
    campanha = pagina.url.rsplit("/", 1)[1]
    assert nome == f"simulado_campanha_{campanha}_geral_bruto.csv"
    for ensaio in {r["ensaio_id"] for r in geral}:
        individual = pagina.request.get(f"/api/ensaios/{ensaio}/csv?formato=bruto").text().lstrip("\ufeff")
        linhas = list(csv.DictReader(io.StringIO(individual), delimiter=";"))
        projetadas = [{c: r[c] for c in linhas[0]} for r in geral if r["ensaio_id"] == ensaio]
        assert sorted(map(lambda r: tuple(r.values()), projetadas)) == sorted(map(lambda r: tuple(r.values()), linhas))


def test_c07_mesmo_id_em_duas_coletas_e_voltar_mantem_contexto(pagina, servidor):
    simular(pagina, "INF-02", leituras="5")
    primeira = pagina.url
    simular(pagina, "INF-02, INF-04", leituras="10")
    pagina.locator(".participante[data-id='INF-02']").click()
    _, segunda = baixar(pagina, "#baixar-bruto")
    playwright.expect(pagina.locator(".colegas a[aria-current='page']")).to_have_text("INF-02")
    pagina.locator(".colegas a", has_text="INF-04").click()
    assert "INF-04" in pagina.url
    pagina.get_by_role("link", name="← Voltar à coleta").click()
    assert participantes(pagina) == ["INF-02", "INF-04"]
    pagina.goto(primeira)
    pagina.locator(".participante[data-id='INF-02']").click()
    _, anterior = baixar(pagina, "#baixar-bruto")
    assert len(anterior) == 5 and len(segunda) == 10
    assert {r["ensaio_id"] for r in anterior}.isdisjoint({r["ensaio_id"] for r in segunda})


def test_c08_abertura_limitada_com_1204_linhas(pagina, servidor):
    api = pagina.request
    aberto = api.post("/api/ensaios", data={"infiltrometro_id": "INF-06", "gateway_id": "ESP-02",
                                            "origem": "simulado"}).json()
    for s in range(1, 1205):
        api.post("/api/medicoes", data={"infiltrometro_id": "INF-06", "ensaio_id": aberto["ensaio_id"],
                                        "sequencia": s, "tempo_ms": s * 1000, "pressao_ar_kpa": 100 + s / 1000,
                                        "pressao_coluna_agua_kpa": 1.0})
    rota = f"/painel/infiltrometros/INF-06?ensaio={aberto['ensaio_id']}"
    html = api.get(rota).body()
    assert len(html) < 40_000 and html.count(b"<tr><td>") == 50  # C01: 128,1 KiB com as 1.204
    assert len(api.get(f"/painel/{aberto['ensaio_id']}").body()) < 40_000
    pagina.goto(rota)
    linhas = pagina.locator("#corpo-medicoes tr td:first-child")
    playwright.expect(pagina.locator("#contagem-medicoes")).to_have_text("Mais recentes primeiro: 50 de 1204 medições.")
    assert linhas.first.inner_text() == "1204"
    # A carga inicial chega em duas fatias (1000 + 204); conta-se só depois da primeira consulta sem novidade.
    with pagina.expect_request(lambda r: "desde=1204-1204" in r.url, timeout=10_000):
        pass
    pedidos = []
    pagina.on("request", lambda r: "/medicoes" in r.url and pedidos.append(r.url))
    pagina.wait_for_timeout(3500)
    assert pedidos and all("desde=1204-1204" in u for u in pedidos)  # sem novidades: só o cursor
    assert linhas.count() == 50
    _, completo = baixar(pagina, "#baixar-bruto")
    assert len(completo) == 1204


def test_c09_celular_teclado_e_servidor_indisponivel(pagina, servidor):
    pagina.set_viewport_size({"width": 390, "height": 844})
    pagina.goto("/painel/simulado")
    for _ in range(40):  # só teclado até o botão de iniciar
        pagina.keyboard.press("Tab")
        if pagina.evaluate("document.activeElement.id") == "iniciar":
            break
    assert pagina.evaluate("document.activeElement.id") == "iniciar"
    assert pagina.locator("#contagem").is_visible()
    with pagina.expect_navigation(url="**/painel/campanhas/**"):
        pagina.keyboard.press("Enter")
    for rota in (pagina.url, "/painel/simulado", "/painel/infiltrometros/INF-01"):
        pagina.goto(rota)
        assert not pagina.evaluate("document.documentElement.scrollWidth > window.innerWidth"), rota
    pagina.go_back()
    pagina.go_back()
    playwright.expect(pagina.locator(".participante")).to_have_count(5)
    pagina.route("**/api/**", lambda rota: rota.abort())
    aviso = pagina.locator("#aviso-servidor")
    playwright.expect(aviso).to_contain_text("Sem conexão com o servidor", timeout=10_000)
    assert pagina.locator(".participante").count() == 5  # últimos estados continuam, marcados como antigos
    playwright.expect(pagina.locator("#estado-campanha")).to_have_text("Simulação em andamento")
    pagina.unroute("**/api/**")
    playwright.expect(aviso).to_be_hidden(timeout=10_000)
