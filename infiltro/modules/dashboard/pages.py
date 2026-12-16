"""Páginas do painel (HTML), formulários e download do CSV bruto. URLs inalteradas."""

import math
from collections import Counter
from datetime import datetime
from io import BytesIO

from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file, url_for

from infiltro.core.exceptions import ValidationError
from infiltro.modules.dashboard import environments
from infiltro.modules.dashboard.campaign_view import campaign_summary
from infiltro.modules.dashboard.runtime import runtime
from infiltro.modules.dashboard.simulation import panel_gateway
from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import UnknownDeviceError, parse_device_ids
from infiltro.modules.gateway.simulation_runner import SimulationLimitError
from selecao import SelecaoInvalida, intervalo_de_envio, selecionar_equipamentos, selecionar_gateway

bp = Blueprint("pages", __name__)

# Linhas da tabela no HTML inicial (C08); as anteriores vêm sob demanda, e o CSV tem a série inteira.
LINHAS_INICIAIS = 50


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
    ocupadas = [g for g in ajustes.gateways  # ESPs que uma simulação está usando
                if (c := rt.experiments.active_campaign(g)) is not None and c.origin == "simulado"
                ] if painel_geral else []
    extras = {"novo": novo_ensaio(atual), "ativas": [c for c in campanhas if c.active]} if painel_geral else {}
    return render_template(
        "painel.jinja", **extras, ensaio=ensaio, ambiente=atual, ambientes=environments.SELECTABLE,
        infiltrometros=list(ajustes.devices), leituras_permitidas=ajustes.allowed_readings,
        minimo_equipamentos=ajustes.minimum_devices, gateways=list(ajustes.gateways),
        historico=historico, sem_origem=sem_origem, campanhas=campanhas, legado=tem_nivel(ensaio),
        nomes_campanhas={c.campaign_id: c.name for c in todas_campanhas},
        duplicados=sorted((i for i, n in ativos.items() if n > 1), key=natural_key),
        defeituosos=[e for e in todos if e.get("defeito") and e["origem"] in (atual.origin, None)],
        unidades=[d.to_summary() for d in registro.list_devices()] if painel_geral else [],
        resumo_gateways=gateways, estado_coleta=environments.collection_state(atual, gateways),
        esps_ocupadas=ocupadas)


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


def nome_sugerido(ambiente) -> str:
    """Nome editável com data e hora locais do servidor (os IDs internos não dependem dele)."""
    rotulo = "Simulação" if ambiente.key == "simulado" else "Coleta"
    return f"{rotulo} {datetime.now().astimezone():%d/%m/%Y %H:%M}"


def nome_do_formulario(padrao: str | None = None) -> str:
    """Nome de 1 a 80 caracteres, numa linha; sem ``padrao``, é obrigatório."""
    nome = (request.form.get("nome") or "").strip() or padrao or ""
    if not 1 <= len(nome) <= 80 or not nome.isprintable():
        raise ValidationError("Use um nome de 1 a 80 caracteres em uma linha.")
    return nome


def novo_ensaio(ambiente) -> dict:
    """ESP escolhida e situação dos infiltrômetros dela para o cartão “Novo ensaio” (C03, C04)."""
    disponibilidade = runtime().availability(ambiente.origin)
    gateways = disponibilidade.gateways()
    elegiveis = disponibilidade.eligible_gateways()
    pedida = request.args.get("esp")
    esp = pedida if pedida in gateways else (elegiveis[0] if len(elegiveis) == 1 else
                                             (gateways[0] if len(gateways) == 1 else None))
    itens = disponibilidade.of(esp) if esp else None
    ocupada = runtime().experiments.active_campaign(esp) if esp else None
    return {"gateways": gateways, "elegiveis": elegiveis, "esp": esp, "coleta": ocupada,
            "nome": nome_sugerido(ambiente),
            "descoberta": itens is not None, "itens": [a.to_json() for a in itens or ()]}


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
    """IDs marcados nos cartões (``infiltrometro``, repetido); compatível com os campos anteriores.

    Sem cartões, valem os IDs digitados em ``infiltrometros`` e, sem eles, a quantidade
    escolhida da lista configurada. Um formulário de cartões (``selecao=cartoes``) sem
    nenhum marcado é recusado, em vez de cair na quantidade padrão.
    """
    if request.form.get("selecao") == "cartoes":
        marcados = parse_device_ids(" ".join(request.form.getlist("infiltrometro")))
        if not marcados:
            raise SelecaoInvalida("Selecione ao menos um infiltrômetro.")
        return marcados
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
    # Os outros infiltrômetros da mesma coleta, cada um com o ensaio dela (C07).
    colegas = sorted((e for e in rt.storage.historico() if ensaio and ensaio["campanha_id"]
                      and e["campanha_id"] == ensaio["campanha_id"] and e["infiltrometro_id"]),
                     key=lambda e: natural_key(e["infiltrometro_id"]))
    return render_template("infiltrometro.jinja", unidade=unidade, ensaio=ensaio, legado=tem_nivel(ensaio),
                           colegas=colegas, linhas_iniciais=LINHAS_INICIAIS,
                           ambiente=atual, ambientes=environments.SELECTABLE,
                           nomes_campanhas={c.campaign_id: c.name for c in rt.experiments.campaigns()},
                           unidades=[d.to_summary() for d in registro.list_devices()])


@bp.post("/painel/simular")
def gerar_simulacao():
    """Abre a campanha simulada com os infiltrômetros escolhidos e põe a ESP simulada para enviar.

    Como no campo, o painel abre os ensaios (sob o lock do ``ExperimentManager``) e a ESP só
    envia as leituras pela API de ingestão. Cartões são conferidos no inventário da ESP; os
    campos anteriores (quantidade ou IDs digitados) continuam aceitos, sem essa conferência.
    """
    rt = runtime()
    quantidade = request.form.get("quantidade", type=int)
    if quantidade not in rt.settings.allowed_readings:
        return {"erro": "Escolha 5, 10 ou 20 leituras."}, 400
    try:
        equipamentos = equipamentos_do_formulario(rt.settings.devices)
        intervalo = intervalo_de_envio(request.form.get("envio"))
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.inventory.gateways()))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    plural = "s" if len(equipamentos) > 1 else ""
    nome = nome_do_formulario(
        f"Simulação de teste · {len(equipamentos)} equipamento{plural} via {gateway} · {quantidade} leituras")
    rt.experiments.ensure_gateway_free(gateway)  # nenhum formulário entra numa coleta em andamento
    if request.form.get("selecao") == "cartoes":
        rt.availability("simulado").ensure_selectable(gateway, equipamentos)
    if intervalo and rt.simulation_runner.active() >= rt.settings.max_simulations:
        return {"erro": f"Já há {rt.settings.max_simulations} simulações em andamento. Aguarde uma terminar."}, 409
    ensaios = {}
    try:
        # Abrir e registrar a thread são um passo só: um encerramento não passa no meio.
        with rt.experiments.lifecycle():
            campanha, ensaios = rt.experiments.start_sessions(equipamentos, name=nome, origin="simulado",
                                                              gateway_id=gateway, created_by="painel",
                                                              exclusive=True)
            if intervalo:
                _simular_em_tempo_real(rt, campanha, ensaios, equipamentos, gateway, quantidade, intervalo)
        if not intervalo:
            app = current_app._get_current_object()
            panel_gateway(app, equipamentos, gateway, 0, step_ms=1000).run(quantidade, sessions=ensaios)
    except SimulationLimitError as erro:
        _encerrar(rt, ensaios)
        return {"erro": str(erro)}, 409
    except Exception:
        _encerrar(rt, ensaios)  # sem abertura parcial silenciosa; o erro segue para o log e a resposta
        raise
    return redirect(url_for("pages.painel_campanha", identificador=campanha.campaign_id), code=303)


def _simular_em_tempo_real(rt, campanha, ensaios, equipamentos, gateway, quantidade, intervalo):
    """Tempo real: as leituras continuam chegando com o navegador fechado."""
    app = current_app._get_current_object()

    def trabalho(parar):
        gateway_simulado = panel_gateway(app, equipamentos, gateway, intervalo, sleep=parar.wait)
        try:
            gateway_simulado.run(quantidade, stop=parar, sessions=ensaios)
        finally:  # o painel abriu os ensaios: uma falha no envio não os deixa abertos
            _encerrar(rt, ensaios)

    rt.simulation_runner.start(campanha.campaign_id, trabalho)


def _encerrar(rt, ensaios):
    for ensaio in ensaios.values():
        rt.experiments.close_session(ensaio)


@bp.post("/painel/ensaios")
def iniciar_com_equipamento():
    """Controle de ensaios: abre um ensaio por infiltrômetro, todos via o mesmo gateway.

    Cada infiltrômetro ganha o próprio ensaio e o próprio CSV. A ESP descobre o
    ``ensaio_id`` de cada um em GET /api/gateways/<gateway_id>. Sem descoberta da ESP,
    esta é a configuração manual: a presença dos infiltrômetros não é conferida.
    """
    rt = runtime()
    nome = nome_do_formulario()
    try:
        equipamentos = equipamentos_do_formulario(rt.settings.devices)
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.settings.gateways))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    # Um ensaio ativo por infiltrômetro e uma campanha ativa por gateway (ExperimentManager).
    campanha, _criados = rt.experiments.start_sessions(equipamentos, name=nome, origin="equipamento",
                                                       gateway_id=gateway, created_by="painel")
    return redirect(url_for("pages.painel_campanha", identificador=campanha.campaign_id), code=303)


@bp.get("/painel/campanhas/<uuid:identificador>")
def painel_campanha(identificador):
    """Acompanhamento e encerramento de uma coleta (campanha) e os downloads dela (C05, C06)."""
    rt = runtime()
    campanha = rt.experiments.campaign(str(identificador))
    if campanha is None:
        abort(404)
    atual = environments.by_origin(campanha.origin)
    resumo = campaign_summary(campanha, rt.storage.historico(), rt.devices_of(atual.origin))
    return render_template("campanha.jinja", campanha=campanha, resumo=resumo, ambiente=atual,
                           ambientes=environments.SELECTABLE,
                           simulacao_rodando=rt.simulation_runner.is_running(campanha.campaign_id))


@bp.get("/painel/<uuid:identificador>/csv")
def baixar_csv(identificador):
    return send_file(BytesIO(runtime().storage.exportar(identificador)), mimetype="text/csv",
                     as_attachment=True, download_name=f"{identificador}.csv", max_age=0)
