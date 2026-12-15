"""API JSON v0 (contrato preservado): ensaios, medições, infiltrômetros e gateways.

A validação estrutural dos payloads fica no ``GatewayReceiver`` (A04); as rotas só
traduzem HTTP. Contrato documentado em docs/data_contract.md.
"""

from flask import Blueprint, abort, request

from armazenamento import COLUNAS
from infiltro.modules.dashboard.pages import unidade_ou_404
from infiltro.modules.dashboard.runtime import runtime
from infiltro.modules.distribution.gateway_receiver import GatewayReceiver

bp = Blueprint("api", __name__, url_prefix="/api")
receiver = GatewayReceiver()


def medicao_json(linha):
    """Converte uma linha do CSV em JSON tipado (vazio vira ``None``)."""
    convertida = {}
    for campo, valor in linha.items():
        if campo in ("sequencia", "tempo_ms"):
            convertida[campo] = int(valor) if valor not in ("", None) else None
        elif campo in ("pressao_ar_kpa", "pressao_coluna_agua_kpa", "nivel_mm"):
            convertida[campo] = float(valor) if valor not in ("", None) else None
        else:
            convertida[campo] = valor
    return convertida


@bp.get("/infiltrometros")
def listar_infiltrometros():
    rt = runtime()
    return {"infiltrometros": rt.storage.infiltrometros(list(rt.settings.devices))}


@bp.get("/infiltrometros/<infiltrometro>")
def detalhar_infiltrometro(infiltrometro):
    unidade = unidade_ou_404(infiltrometro)
    ensaios = [{**e, "gravacao": e["gravacao"].isoformat()} for e in unidade.pop("lista_ensaios")]
    return {**unidade, "lista_ensaios": ensaios}


@bp.get("/gateways")
def listar_gateways():
    rt = runtime()
    return {"gateways": rt.storage.gateways(list(rt.settings.gateways))}


@bp.get("/gateways/<gateway>")
def detalhar_gateway(gateway):
    """Estado da ESP e o ensaio ativo de cada infiltrômetro que ela repassa.

    A ESP pode consultar esta rota para saber qual ``ensaio_id`` usar em cada
    leitura quando o ensaio foi iniciado pelo painel (contrato provisório).
    """
    rt = runtime()
    try:
        return rt.storage.gateway(gateway, list(rt.settings.gateways))
    except FileNotFoundError:
        abort(404)


@bp.post("/gateways/<gateway>/encerrar")
def encerrar_gateway(gateway):
    """Encerra de uma vez todos os ensaios ativos vinculados ao gateway."""
    rt = runtime()
    dados = rt.storage
    try:
        ativos = dados.gateway(gateway, list(rt.settings.gateways))["ensaios_ativos"]
    except FileNotFoundError:
        abort(404)
    for item in ativos:
        dados.encerrar(item["ensaio_id"])
    return {"gateway_id": gateway, "encerrados": [item["ensaio_id"] for item in ativos]}


@bp.get("/ensaios/<uuid:identificador>/medicoes")
def medicoes(identificador):
    ensaio = runtime().storage.consultar(identificador)
    return {**{k: v for k, v in ensaio.items() if k != "linhas"},
            "medicoes": [medicao_json(linha) for linha in ensaio["linhas"]]}


@bp.post("/ensaios")
def iniciar():
    pedido = receiver.parse_session_request(request.get_json(silent=True))
    identificador = runtime().storage.criar(COLUNAS, pedido.nome, infiltrometro=pedido.infiltrometro_id,
                                            origem=pedido.origem, gateway=pedido.gateway_id)
    return {"ensaio_id": str(identificador), "infiltrometro_id": pedido.infiltrometro_id,
            "gateway_id": pedido.gateway_id, "estado": "ativo"}, 201


@bp.post("/medicoes")
def medir():
    if not request.is_json:
        return {"erro": "Use Content-Type: application/json."}, 415
    medicao = receiver.receive(request.get_json(silent=True))
    resultado = runtime().storage.receber(medicao.ensaio_id, medicao.infiltrometro_id, medicao.to_reading(),
                                          medicao.gateway_id)
    corpo = {"infiltrometro_id": medicao.infiltrometro_id, "ensaio_id": str(medicao.ensaio_id),
             "sequencia": medicao.sequencia, **resultado}
    return corpo, 201 if resultado["resultado"] == "gravada" else 200


@bp.post("/ensaios/<uuid:identificador>/encerrar")
def encerrar(identificador):
    runtime().storage.encerrar(identificador)
    return {"ensaio_id": str(identificador), "estado": "encerrado"}
