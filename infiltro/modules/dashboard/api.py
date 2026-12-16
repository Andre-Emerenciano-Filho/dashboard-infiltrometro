"""API JSON v0 (contrato preservado): ensaios, medições, infiltrômetros e gateways.

A validação estrutural dos payloads fica no ``GatewayReceiver`` (A04); as rotas só
traduzem HTTP. Contrato documentado em docs/data_contract.md.
"""

import logging

import math
from io import BytesIO

from flask import Blueprint, abort, request, send_file

from infiltro.modules.dashboard.pages import unidade_ou_404
from infiltro.modules.dashboard import environments, incremental
from infiltro.modules.dashboard.campaign_view import campaign_summary
from infiltro.modules.dashboard.runtime import runtime
from infiltro.core.exceptions import ValidationError
from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import UnknownGatewayError
from infiltro.modules.distribution.data_router import DataRouter
from infiltro.modules.distribution.gateway_receiver import GatewayReceiver
from infiltro.modules.export.csv_exporter import ExportFile

logger = logging.getLogger(__name__)

bp = Blueprint("api", __name__, url_prefix="/api")
receiver = GatewayReceiver()
# RFC 9745: instante (16/12/2026) desde o qual a rota antiga de encerramento está descontinuada.
DEPRECATED_SINCE = "@1797379200"


def medicao_json(linha):
    """Converte uma linha do CSV em JSON tipado (vazio vira ``None``).

    Num arquivo defeituoso (ADR-0008), o valor ilegível sai como o texto gravado,
    para diagnóstico, em vez de derrubar a consulta.
    """
    convertida = {}
    for campo, valor in linha.items():
        if campo is None:  # colunas a mais numa linha defeituosa: ficam só no arquivo
            continue
        if campo in ("sequencia", "tempo_ms"):
            tipo = int
        elif campo in ("pressao_ar_kpa", "pressao_coluna_agua_kpa", "nivel_mm"):
            tipo = float
        else:
            convertida[campo] = valor
            continue
        try:
            convertida[campo] = tipo(valor) if valor not in ("", None) else None
            if convertida[campo] is not None and not math.isfinite(convertida[campo]):
                convertida[campo] = valor  # "nan" e "inf" não são medições nem JSON válido
        except (ValueError, OverflowError):
            convertida[campo] = valor
    return convertida


def _origem_pedida() -> str | None:
    """Filtro opcional ``?origem=`` (aditivo, B02); sem ele a resposta é a do contrato v0."""
    origem = request.args.get("origem")
    if origem is not None and environments.by_origin(origem) is environments.UNKNOWN:
        raise ValidationError("origem deve ser simulado ou equipamento.")
    return origem


@bp.get("/infiltrometros")
def listar_infiltrometros():
    return {"infiltrometros": [d.to_summary() for d in runtime().devices_of(_origem_pedida()).list_devices()]}


@bp.get("/infiltrometros/<infiltrometro>")
def detalhar_infiltrometro(infiltrometro):
    unidade = unidade_ou_404(infiltrometro)
    ensaios = [{**e, "gravacao": e["gravacao"].isoformat()} for e in unidade.pop("lista_ensaios")]
    return {**unidade, "lista_ensaios": ensaios}


@bp.get("/gateways")
def listar_gateways():
    origem = _origem_pedida()
    gateways = runtime().devices_of(origem).list_gateways()
    if origem is None:
        return {"gateways": gateways}
    estado = environments.collection_state(environments.by_origin(origem), gateways)
    return {"gateways": gateways, "estado_coleta": estado}


@bp.get("/gateways/<gateway>")
def detalhar_gateway(gateway):
    """Estado da ESP e o ensaio ativo de cada infiltrômetro que ela repassa.

    A ESP pode consultar esta rota para saber qual ``ensaio_id`` usar em cada
    leitura quando o ensaio foi iniciado pelo painel (contrato provisório).
    """
    rt = runtime()
    try:
        resumo = rt.devices.gateway(gateway)
    except UnknownGatewayError:
        abort(404)
    campanha = rt.experiments.active_campaign(gateway)
    return {**resumo, "campanha_ativa": campanha.to_json() if campanha else None}


@bp.get("/gateways/<gateway>/disponibilidade")
def disponibilidade(gateway):
    """Infiltrômetros que a ESP informa, com presença, ocupação e última confirmação (C03, aditiva).

    ``origem=simulado`` consulta o inventário simulado; sem ela (ou ``equipamento``), o real,
    que ainda não tem descoberta: ``descoberta`` vem ``false`` e a lista, vazia.
    """
    origem = _origem_pedida() or "equipamento"
    try:
        itens = runtime().availability(origem).of(gateway)
    except UnknownGatewayError:
        abort(404)
    lista = [a.to_json() for a in itens or ()]
    return {"gateway_id": gateway, "origem": origem, "descoberta": itens is not None, "infiltrometros": lista,
            "disponiveis": sum(a["selecionavel"] for a in lista), "total": len(lista)}


@bp.post("/gateways/<gateway>/encerrar")
def encerrar_gateway(gateway):
    """**Descontinuada** (ADR-0016): encerra tudo o que estiver ativo no gateway.

    Mantida com o mesmo corpo por compatibilidade. Como não diz qual coleta, um pedido
    atrasado alcança a coleta seguinte; use ``POST /api/campanhas/<id>/encerrar``. A resposta
    leva os cabeçalhos ``Deprecation`` e, havendo coleta ativa, ``Link`` para a substituta.
    """
    rt = runtime()
    try:
        rt.devices.gateway(gateway)
    except UnknownGatewayError:
        abort(404)
    with rt.experiments.lifecycle():
        ativa = rt.experiments.active_campaign(gateway)
        encerrados = rt.experiments.close_gateway(gateway)
    logger.warning("Rota descontinuada /api/gateways/%s/encerrar usada; prefira /api/campanhas/<id>/encerrar", gateway)
    cabecalhos = {"Deprecation": DEPRECATED_SINCE}
    if ativa is not None:
        cabecalhos["Link"] = f'</api/campanhas/{ativa.campaign_id}/encerrar>; rel="successor-version"'
    return {"gateway_id": gateway, "encerrados": encerrados}, cabecalhos


@bp.get("/ensaios/<uuid:identificador>/medicoes")
def medicoes(identificador):
    ensaio = runtime().storage.consultar(identificador)
    return {**{k: v for k, v in ensaio.items() if k != "linhas"},
            **_serie(ensaio["linhas"], _pedido_incremental())}


def _pedido_incremental() -> tuple[int, dict[str, str]] | None:
    """``limite`` e ``desde`` (B03); sem eles a resposta é a série completa do contrato v0."""
    limite = incremental.parse_limit(request.args.get("limite"))
    desde = request.args.getlist("desde")
    if limite is None and not desde:
        return None
    # ``desde=<cursor>`` num ensaio; ``desde=<ensaio_id>:<cursor>`` repetido numa campanha.
    cursores = dict(d.split(":", 1) if ":" in d else ("", d) for d in desde)
    return limite or incremental.MAX_LIMIT, cursores


def _serie(linhas, pedido, chave="", campos=None) -> dict:
    """Medições em JSON, inteiras ou a partir do cursor de ``chave``."""
    extras = {}
    if pedido:
        limite, cursores = pedido
        linhas, extras = incremental.slice_rows(linhas, cursores.get(chave), limite)
    if campos:
        linhas = [{c: linha[c] for c in campos} for linha in linhas]
    return {"medicoes": [medicao_json(linha) for linha in linhas], **extras}


def _download(arquivo):
    return send_file(BytesIO(arquivo.content), mimetype="text/csv", as_attachment=True,
                     download_name=arquivo.filename, max_age=0)


@bp.get("/ensaios/<uuid:identificador>/csv")
def exportar_ensaio(identificador):
    """``formato=simplificado`` (padrão: três grandezas) ou ``bruto`` (arquivo interno)."""
    formato = request.args.get("formato", "simplificado")
    if formato == "bruto":
        return _download(ExportFile(f"{identificador}.csv", runtime().storage.exportar(identificador)))
    if formato != "simplificado":
        raise ValidationError("formato deve ser simplificado ou bruto.")
    return _download(runtime().exporter.individual(identificador))


def _campanha_ou_404(identificador):
    campanha = runtime().experiments.campaign(str(identificador))
    if campanha is None:
        abort(404)
    return campanha


@bp.get("/campanhas")
def listar_campanhas():
    rt = runtime()
    origem = _origem_pedida()
    ensaios = rt.storage.historico()
    itens = []
    for campanha in (c for c in rt.experiments.campaigns() if origem in (None, c.origin)):
        proprios = [e for e in ensaios if e["campanha_id"] == campanha.campaign_id]
        itens.append({**campanha.to_json(),
                      "infiltrometros": sorted({e["infiltrometro_id"] for e in proprios}, key=natural_key),
                      "ensaios": len(proprios), "medicoes": sum(e["quantidade"] for e in proprios)})
    return {"campanhas": itens}


@bp.get("/campanhas/<uuid:identificador>/csv")
def exportar_campanha(identificador):
    """``formato=simplificado`` (padrão: ID e três grandezas) ou ``bruto`` (consolidado dos brutos, C06)."""
    campanha = _campanha_ou_404(identificador)
    formato = request.args.get("formato", "simplificado")
    if formato == "bruto":
        return _download(runtime().exporter.general_raw(campanha))
    if formato != "simplificado":
        raise ValidationError("formato deve ser simplificado ou bruto.")
    return _download(runtime().exporter.general(campanha))


@bp.get("/campanhas/<uuid:identificador>")
def resumo_campanha(identificador):
    """Estado da coleta para a tela de acompanhamento: participantes, totais e horário do servidor."""
    rt = runtime()
    campanha = _campanha_ou_404(identificador)
    return campaign_summary(campanha, rt.storage.historico(), rt.devices_of(campanha.origin))


@bp.post("/campanhas/<uuid:identificador>/encerrar")
def encerrar_campanha(identificador):
    """Encerra só esta campanha: uma página antiga não alcança a coleta seguinte da mesma ESP (C05).

    Interrompe antes a simulação em tempo real dela. Repetir o pedido não muda nada.
    """
    rt = runtime()
    campanha = _campanha_ou_404(identificador)
    with rt.experiments.lifecycle():  # espera um início em andamento registrar a simulação
        ativos = [s.session_id for s in rt.experiments.campaign_sessions(campanha.campaign_id) if not s.closed]
    if not rt.simulation_runner.cancel(campanha.campaign_id):
        logger.warning("Simulação da campanha %s não parou no prazo; encerrando os ensaios mesmo assim",
                       campanha.campaign_id)
    rt.experiments.close_campaign(campanha.campaign_id)
    logger.info("Campanha %s encerrada pelo painel (%d ensaio(s) ativos)", campanha.campaign_id, len(ativos))
    return {"campanha_id": campanha.campaign_id, "encerrados": ativos, "ja_encerrada": not campanha.active,
            "estado": "encerrada"}


@bp.get("/campanhas/<uuid:identificador>/medicoes")
def medicoes_campanha(identificador):
    """Séries de cada ensaio da campanha, sem agregação nem transformação (dashboard geral)."""
    campanha = _campanha_ou_404(identificador)
    campos = ("sequencia", "tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa", "recebido_em")
    pedido = _pedido_incremental()
    ensaios = [{"ensaio_id": ensaio["id"], "infiltrometro_id": ensaio["infiltrometro_id"],
                "nome": ensaio["nome"], "encerrado": ensaio["encerrado"],
                **({"defeito": ensaio["defeito"]} if "defeito" in ensaio else {}),
                **_serie(linhas, pedido, ensaio["id"], campos)}
               for ensaio, linhas in runtime().exporter.sessions_with_rows(campanha, strict=False)]
    return {**campanha.to_json(), "ensaios": ensaios}


def _corpo_json():
    """JSON do pedido; texto que não se deixa ler vira ``400`` (nunca ``500``)."""
    try:
        corpo = request.get_json(silent=True)
    except RecursionError:
        corpo = None
    if corpo is None:
        raise ValidationError("O corpo não é um JSON válido; envie um objeto.")
    return corpo


@bp.post("/ensaios")
def iniciar():
    pedido = receiver.parse_session_request(_corpo_json())
    campanha, criados = runtime().experiments.start_sessions(
        [pedido.infiltrometro_id], name=pedido.nome, origin=pedido.origem, gateway_id=pedido.gateway_id,
        created_by="api_v0")
    return {"ensaio_id": criados[pedido.infiltrometro_id], "infiltrometro_id": pedido.infiltrometro_id,
            "gateway_id": pedido.gateway_id, "estado": "ativo", "campanha_id": campanha.campaign_id}, 201


@bp.post("/medicoes")
def medir():
    if not request.is_json:
        logger.warning("Recusado (415) em POST /api/medicoes: Content-Type %r", request.content_type)
        return {"erro": "Use Content-Type: application/json.", "codigo": "tipo_de_conteudo"}, 415
    medicao = receiver.receive(_corpo_json())
    resultado = DataRouter(runtime().storage).route(medicao)
    corpo = {"infiltrometro_id": medicao.infiltrometro_id, "ensaio_id": str(medicao.ensaio_id),
             "sequencia": medicao.sequencia, "resultado": resultado.status, "recebido_em": resultado.received_at,
             "sequencias_ausentes": resultado.missing_sequences}
    return corpo, 201 if resultado.status == "gravada" else 200


@bp.post("/ensaios/<uuid:identificador>/encerrar")
def encerrar(identificador):
    runtime().experiments.close_session(str(identificador))
    return {"ensaio_id": str(identificador), "estado": "encerrado"}
