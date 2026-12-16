"""Páginas do painel (HTML), formulários e download do CSV bruto. URLs inalteradas."""

import math
from collections import Counter
from io import BytesIO

from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file, url_for

from infiltro.modules.dashboard import environments
from infiltro.modules.dashboard.runtime import runtime
from infiltro.modules.dashboard.simulation import panel_gateway
from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import UnknownDeviceError, parse_device_ids
from infiltro.modules.gateway.simulation_runner import SimulationLimitError
from selecao import SelecaoInvalida, intervalo_de_envio, selecionar_equipamentos, selecionar_gateway

bp = Blueprint("pages", __name__)


@bp.get("/")
def status():
    return {"servico": "Infiltrômetros", "status": "online", "rede": bool(current_app.config.get("ENDERECOS_REDE")),
            "versao": current_app.config["VERSAO_CODIGO"]}


@bp.get("/painel")
@bp.get("/painel/<any(real, simulado):ambiente>")
@bp.get("/painel/<uuid:identificador>")
def painel(identificador=None, ambiente=None):
    """Um ambiente (``/painel`` é o real) ou o controle de um ensaio, no ambiente da origem dele."""
    rt = runtime()
    dados, ajustes = rt.storage, rt.settings
    ensaio = dados.consultar(identificador) if identificador else None
    painel_geral = ensaio is None
    atual = (environments.by_key(ambiente) or environments.REAL) if painel_geral else environments.by_origin(
        ensaio["origem"])
    todos = dados.historico() if painel_geral else []
    historico = [e for e in todos if e["origem"] == atual.origin]
    sem_origem = [e for e in todos if environments.by_origin(e["origem"]) is environments.UNKNOWN]
    todas_campanhas = rt.experiments.campaigns() if painel_geral else []
    campanhas = [c for c in todas_campanhas if c.origin == atual.origin]
    ativos = Counter(e["infiltrometro_id"] for e in historico if e["infiltrometro_id"] and not e["encerrado"])
    registro = rt.devices_of(atual.origin)
    gateways = registro.list_gateways() if painel_geral else []
    ocupada = rt.experiments.active_campaign(ajustes.gateways[0]) if painel_geral else None
    return render_template(
        "painel.jinja", ensaio=ensaio, ambiente=atual, ambientes=environments.SELECTABLE,
        infiltrometros=list(ajustes.devices), leituras_permitidas=ajustes.allowed_readings,
        minimo_equipamentos=ajustes.minimum_devices, gateways=list(ajustes.gateways),
        historico=historico, sem_origem=sem_origem, campanhas=campanhas, legado=tem_nivel(ensaio),
        nomes_campanhas={c.campaign_id: c.name for c in todas_campanhas},
        duplicados=sorted((i for i, n in ativos.items() if n > 1), key=natural_key),
        defeituosos=[e for e in todos if e.get("defeito") and e["origem"] in (atual.origin, None)],
        unidades=[d.to_summary() for d in registro.list_devices()] if painel_geral else [],
        resumo_gateways=gateways, estado_coleta=environments.collection_state(atual, gateways),
        simulacao_ocupa=ocupada is not None and ocupada.origin == "simulado")


@bp.app_template_filter("medida")
def medida(valor):
    """Valor numérico como gravado; o ilegível é marcado, sem virar zero nem ser apagado."""
    if not isinstance(valor, str) or not valor:  # coluna ausente em ensaio antigo
        return "—"
    try:
        if math.isfinite(float(valor)):
            return valor
    except ValueError:
        pass
    return f"⚠ ilegível: {valor}"


def tem_nivel(ensaio):
    """Só ensaios com ``nivel_mm`` gravado mostram a coluna legada (ADR-0009)."""
    return bool(ensaio) and any(linha.get("nivel_mm") for linha in ensaio["linhas"])


def unidade_ou_404(infiltrometro):
    """Infiltrômetro configurado ou com ensaios gravados (registro automático); senão 404."""
    devices = runtime().devices
    try:
        device = devices.device(infiltrometro)
    except UnknownDeviceError:
        abort(404)
    if not devices.is_registered(device):
        abort(404)
    return {**device.to_summary(), "lista_ensaios": list(device.sessions)}


def equipamentos_do_formulario(disponiveis):
    """IDs informados no campo ``infiltrometros``; sem eles, a quantidade escolhida da lista configurada."""
    informados = parse_device_ids(request.form.get("infiltrometros"))
    if informados:
        return informados
    # Sem o campo (formulário antigo), vale um equipamento, como antes.
    return selecionar_equipamentos(request.form.get("equipamentos", "1"), list(disponiveis))


@bp.get("/painel/infiltrometros/<infiltrometro>")
def painel_infiltrometro(infiltrometro):
    rt = runtime()
    unidade = unidade_ou_404(infiltrometro)
    escolhido = request.args.get("ensaio")
    lista = unidade["lista_ensaios"]
    # O ensaio pedido decide o ambiente; sem ele, vale o ambiente escolhido e, sem escolha, o do ensaio ativo.
    atual = environments.by_key(request.args.get("ambiente"))
    padrao = (unidade["ensaio_ativo"] or {}).get("id") or (lista[0]["id"] if lista else None)
    referencia = next((e for e in lista if e["id"] == (escolhido or (None if atual else padrao))), None)
    if referencia:
        atual = environments.by_origin(referencia["origem"])
    atual = atual or environments.REAL
    registro = rt.devices_of(atual.origin)
    if atual.origin:
        unidade = {**registro.device(infiltrometro).to_summary(),
                   "lista_ensaios": list(registro.device(infiltrometro).sessions)}
        lista = unidade["lista_ensaios"]
    else:
        lista = unidade["lista_ensaios"] = [e for e in lista if environments.by_origin(e["origem"]) is atual]
    if escolhido:
        if escolhido not in {e["id"] for e in lista}:
            abort(404)
    else:
        # Sem escolha: o ensaio ativo; se não houver, o gravado mais recentemente.
        escolhido = (unidade["ensaio_ativo"] or {}).get("id") or (lista[0]["id"] if lista else None)
    ensaio = rt.storage.consultar(escolhido) if escolhido else None
    return render_template("infiltrometro.jinja", unidade=unidade, ensaio=ensaio, legado=tem_nivel(ensaio),
                           ambiente=atual, ambientes=environments.SELECTABLE,
                           nomes_campanhas={c.campaign_id: c.name for c in rt.experiments.campaigns()},
                           unidades=[d.to_summary() for d in registro.list_devices()])


@bp.post("/painel/simular")
def gerar_simulacao():
    """Gera um ensaio simulado com a quantidade de equipamentos escolhida no formulário.

    Uma única ESP simulada (o gateway) repassa as leituras de todos os
    equipamentos escolhidos, como no cenário de campo previsto.
    """
    rt = runtime()
    quantidade = request.form.get("quantidade", type=int)
    if quantidade not in rt.settings.allowed_readings:
        return {"erro": "Escolha 5, 10 ou 20 leituras."}, 400
    try:
        equipamentos = equipamentos_do_formulario(rt.settings.devices)
        intervalo = intervalo_de_envio(request.form.get("envio"))
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.settings.gateways))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    plural = "s" if len(equipamentos) > 1 else ""
    nome = f"Simulação de teste · {len(equipamentos)} equipamento{plural} via {gateway} · {quantidade} leituras"
    app = current_app._get_current_object()
    # Recusa (409) antes de enviar: ensaio ativo ou campanha de equipamento no mesmo gateway.
    rt.experiments.ensure_can_start(equipamentos, "simulado", gateway)
    if intervalo:
        # Tempo real: as leituras continuam chegando com o navegador fechado.
        def trabalho(parar):
            gateway_simulado = panel_gateway(app, equipamentos, gateway, intervalo, sleep=parar.wait)
            gateway_simulado.run(quantidade, nome, stop=parar)

        try:
            rt.simulation_runner.start(gateway, trabalho)
        except SimulationLimitError as erro:
            return {"erro": str(erro)}, 409
        return redirect(url_for("pages.painel", ambiente="simulado") + "#infiltrometros", code=303)
    ensaios = panel_gateway(app, equipamentos, gateway, 0, step_ms=1000).run(quantidade, nome).sessions
    if len(equipamentos) == 1:
        return redirect(url_for("pages.painel", identificador=ensaios[equipamentos[0]]), code=303)
    return redirect(url_for("pages.painel", ambiente="simulado") + "#infiltrometros", code=303)


@bp.post("/painel/ensaios")
def iniciar_com_equipamento():
    """Controle de ensaios: abre um ensaio por infiltrômetro, todos via o mesmo gateway.

    Cada infiltrômetro ganha o próprio ensaio e o próprio CSV. A ESP descobre o
    ``ensaio_id`` de cada um em GET /api/gateways/<gateway_id>.
    """
    rt = runtime()
    nome = (request.form.get("nome") or "").strip()
    if not 1 <= len(nome) <= 80 or not nome.isprintable():
        return {"erro": "Use um nome de 1 a 80 caracteres em uma linha."}, 400
    try:
        equipamentos = equipamentos_do_formulario(rt.settings.devices)
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.settings.gateways))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    # Um ensaio ativo por infiltrômetro e uma campanha ativa por gateway (ExperimentManager).
    _campanha, criados = rt.experiments.start_sessions(equipamentos, name=nome, origin="equipamento",
                                                       gateway_id=gateway, created_by="painel")
    if len(criados) == 1:
        return redirect(url_for("pages.painel", identificador=criados[equipamentos[0]]), code=303)
    return redirect(url_for("pages.painel") + "#controle", code=303)


@bp.get("/painel/<uuid:identificador>/csv")
def baixar_csv(identificador):
    return send_file(BytesIO(runtime().storage.exportar(identificador)), mimetype="text/csv",
                     as_attachment=True, download_name=f"{identificador}.csv", max_age=0)
