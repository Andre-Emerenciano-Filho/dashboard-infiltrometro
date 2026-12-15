"""Páginas do painel (HTML), formulários e download do CSV bruto. URLs inalteradas."""

from io import BytesIO
from threading import Thread

from flask import Blueprint, abort, current_app, redirect, render_template, request, send_file, url_for

from armazenamento import COLUNAS, Conflito
from infiltro.modules.dashboard.runtime import runtime
from infiltro.modules.dashboard.simulation import ClienteInterno, simular_em_segundo_plano
from selecao import SelecaoInvalida, intervalo_de_envio, selecionar_equipamentos, selecionar_gateway
from simulador import simular_gateway

bp = Blueprint("pages", __name__)


@bp.get("/")
def status():
    return {"servico": "Infiltrômetros", "status": "online", "rede": bool(current_app.config.get("ENDERECOS_REDE"))}


@bp.get("/painel")
@bp.get("/painel/<uuid:identificador>")
def painel(identificador=None):
    rt = runtime()
    dados, ajustes = rt.storage, rt.settings
    ensaio = dados.consultar(identificador) if identificador else None
    return render_template("painel.jinja", ensaio=ensaio, infiltrometros=list(ajustes.devices),
                           leituras_permitidas=ajustes.allowed_readings,
                           minimo_equipamentos=ajustes.minimum_devices,
                           gateways=list(ajustes.gateways),
                           historico=dados.historico() if ensaio is None else [],
                           unidades=dados.infiltrometros(list(ajustes.devices)) if ensaio is None else [],
                           resumo_gateways=dados.gateways(list(ajustes.gateways)) if ensaio is None else [])


def unidade_ou_404(infiltrometro):
    """Infiltrômetro conhecido do simulador ou com dados gravados; senão 404."""
    rt = runtime()
    try:
        unidade = rt.storage.infiltrometro(infiltrometro)
    except FileNotFoundError:
        abort(404)
    if not unidade["lista_ensaios"] and infiltrometro not in rt.settings.devices:
        abort(404)
    return unidade


@bp.get("/painel/infiltrometros/<infiltrometro>")
def painel_infiltrometro(infiltrometro):
    dados = runtime().storage
    unidade = unidade_ou_404(infiltrometro)
    escolhido = request.args.get("ensaio")
    lista = unidade["lista_ensaios"]
    if escolhido:
        if escolhido not in {e["id"] for e in lista}:
            abort(404)
    else:
        # Sem escolha: o ensaio ativo; se não houver, o gravado mais recentemente.
        escolhido = (unidade["ensaio_ativo"] or {}).get("id") or (lista[0]["id"] if lista else None)
    ensaio = dados.consultar(escolhido) if escolhido else None
    return render_template("infiltrometro.jinja", unidade=unidade, ensaio=ensaio,
                           unidades=dados.infiltrometros(list(runtime().settings.devices)))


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
        # Sem o campo (formulário antigo), vale um equipamento, como antes.
        equipamentos = selecionar_equipamentos(request.form.get("equipamentos", "1"), list(rt.settings.devices))
        intervalo = intervalo_de_envio(request.form.get("envio"))
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.settings.gateways))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    plural = "s" if len(equipamentos) > 1 else ""
    nome = f"Simulação de teste · {len(equipamentos)} equipamento{plural} via {gateway} · {quantidade} leituras"
    app = current_app._get_current_object()
    if intervalo:
        # Tempo real: as leituras continuam chegando com o navegador fechado.
        tarefa = Thread(target=simular_em_segundo_plano,
                        args=(app, quantidade, intervalo, equipamentos, gateway, nome),
                        daemon=True, name="simulacao-painel")
        tarefa.start()
        rt.simulations.append(tarefa)
        return redirect(url_for("pages.painel") + "#infiltrometros", code=303)
    ensaios = simular_gateway("", quantidade, 0, equipamentos, gateway, nome, ClienteInterno(app), passo_ms=1000)
    if len(equipamentos) == 1:
        return redirect(url_for("pages.painel", identificador=ensaios[equipamentos[0]]), code=303)
    return redirect(url_for("pages.painel") + "#infiltrometros", code=303)


@bp.post("/painel/ensaios")
def iniciar_com_equipamento():
    """Controle de ensaios: abre um ensaio por infiltrômetro, todos via o mesmo gateway.

    Cada infiltrômetro ganha o próprio ensaio e o próprio CSV. A ESP descobre o
    ``ensaio_id`` de cada um em GET /api/gateways/<gateway_id>.
    """
    rt = runtime()
    dados = rt.storage
    nome = (request.form.get("nome") or "").strip()
    if not 1 <= len(nome) <= 80 or not nome.isprintable():
        return {"erro": "Use um nome de 1 a 80 caracteres em uma linha."}, 400
    try:
        equipamentos = selecionar_equipamentos(request.form.get("equipamentos", "1"), list(rt.settings.devices))
        gateway = selecionar_gateway(request.form.get("gateway"), list(rt.settings.gateways))
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    ocupados = [u["infiltrometro_id"] for u in dados.infiltrometros(equipamentos)
                if u["infiltrometro_id"] in equipamentos and u["ensaio_ativo"]]
    if ocupados:
        # Dois ensaios ativos no mesmo infiltrômetro deixariam a ESP sem saber qual usar.
        raise Conflito("Encerre antes o ensaio ativo de " + ", ".join(ocupados) + ".")
    criados = {i: dados.criar(COLUNAS, nome, infiltrometro=i, origem="equipamento", gateway=gateway)
               for i in equipamentos}
    if len(criados) == 1:
        return redirect(url_for("pages.painel", identificador=criados[equipamentos[0]]), code=303)
    return redirect(url_for("pages.painel") + "#controle", code=303)


@bp.get("/painel/<uuid:identificador>/csv")
def baixar_csv(identificador):
    return send_file(BytesIO(runtime().storage.exportar(identificador)), mimetype="text/csv",
                     as_attachment=True, download_name=f"{identificador}.csv", max_age=0)
