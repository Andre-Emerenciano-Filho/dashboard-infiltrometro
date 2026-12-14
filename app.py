import logging
import math
from io import BytesIO
from threading import Thread
from uuid import UUID

import requests
from flask import Flask, abort, redirect, render_template, request, send_file, url_for

from armazenamento import CAMPOS_LEITURA, COLUNAS, ID_GATEWAY, ID_INFILTROMETRO, ORIGENS, Conflito, EnsaiosCSV
from selecao import (MINIMO_EQUIPAMENTOS, SelecaoInvalida, intervalo_de_envio, selecionar_equipamentos,
                     selecionar_gateway)
from simulador import GATEWAYS, INFILTROMETROS, simular_gateway

app = Flask(__name__, template_folder="web/templates", static_folder="web/assets",
            static_url_path="/static")
app.jinja_env.autoescape = True
dados = EnsaiosCSV()
LEITURAS_PERMITIDAS = (5, 10, 20)
simulacoes = []  # threads das simulações em tempo real (consultadas pelos testes)


@app.get("/")
def status():
    return {"servico": "Infiltrômetros", "status": "online", "rede": bool(app.config.get("ENDERECOS_REDE"))}


@app.get("/painel")
@app.get("/painel/<uuid:identificador>")
def painel(identificador=None):
    ensaio = dados.consultar(identificador) if identificador else None
    return render_template("painel.jinja", ensaio=ensaio, infiltrometros=INFILTROMETROS,
                           leituras_permitidas=LEITURAS_PERMITIDAS, minimo_equipamentos=MINIMO_EQUIPAMENTOS,
                           gateways=GATEWAYS,
                           historico=dados.historico() if ensaio is None else [],
                           unidades=dados.infiltrometros(INFILTROMETROS) if ensaio is None else [],
                           resumo_gateways=dados.gateways(GATEWAYS) if ensaio is None else [])


def _unidade(infiltrometro):
    """Infiltrômetro conhecido do simulador ou com dados gravados; senão 404."""
    try:
        unidade = dados.infiltrometro(infiltrometro)
    except FileNotFoundError:
        abort(404)
    if not unidade["lista_ensaios"] and infiltrometro not in INFILTROMETROS:
        abort(404)
    return unidade


@app.get("/painel/infiltrometros/<infiltrometro>")
def painel_infiltrometro(infiltrometro):
    unidade = _unidade(infiltrometro)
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
                           unidades=dados.infiltrometros(INFILTROMETROS))


def _medicao_json(linha):
    convertida = {}
    for campo, valor in linha.items():
        if campo in ("sequencia", "tempo_ms"):
            convertida[campo] = int(valor) if valor not in ("", None) else None
        elif campo in ("pressao_ar_kpa", "pressao_coluna_agua_kpa", "nivel_mm"):
            convertida[campo] = float(valor) if valor not in ("", None) else None
        else:
            convertida[campo] = valor
    return convertida


@app.get("/api/infiltrometros")
def listar_infiltrometros():
    return {"infiltrometros": dados.infiltrometros(INFILTROMETROS)}


@app.get("/api/infiltrometros/<infiltrometro>")
def detalhar_infiltrometro(infiltrometro):
    unidade = _unidade(infiltrometro)
    ensaios = [{**e, "gravacao": e["gravacao"].isoformat()} for e in unidade.pop("lista_ensaios")]
    return {**unidade, "lista_ensaios": ensaios}


@app.get("/api/gateways")
def listar_gateways():
    return {"gateways": dados.gateways(GATEWAYS)}


@app.get("/api/gateways/<gateway>")
def detalhar_gateway(gateway):
    """Estado da ESP e o ensaio ativo de cada infiltrômetro que ela repassa.

    A ESP pode consultar esta rota para saber qual ``ensaio_id`` usar em cada
    leitura quando o ensaio foi iniciado pelo painel (contrato provisório).
    """
    try:
        return dados.gateway(gateway, GATEWAYS)
    except FileNotFoundError:
        abort(404)


@app.post("/api/gateways/<gateway>/encerrar")
def encerrar_gateway(gateway):
    """Encerra de uma vez todos os ensaios ativos vinculados ao gateway."""
    try:
        ativos = dados.gateway(gateway, GATEWAYS)["ensaios_ativos"]
    except FileNotFoundError:
        abort(404)
    for item in ativos:
        dados.encerrar(item["ensaio_id"])
    return {"gateway_id": gateway, "encerrados": [item["ensaio_id"] for item in ativos]}


@app.get("/api/ensaios/<uuid:identificador>/medicoes")
def medicoes(identificador):
    ensaio = dados.consultar(identificador)
    return {**{k: v for k, v in ensaio.items() if k != "linhas"},
            "medicoes": [_medicao_json(linha) for linha in ensaio["linhas"]]}


class _RespostaInterna:
    """Resposta do cliente de teste do Flask com a interface usada pelo simulador."""

    def __init__(self, resposta):
        self._resposta = resposta
        self.status_code = resposta.status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}: {self._resposta.get_json()}")

    def json(self):
        return self._resposta.get_json()


class ClienteInterno:
    """Envia as leituras do simulador pelas rotas /api deste mesmo servidor.

    Passa pela mesma validação e gravação das leituras do hardware, sem depender
    de rede nem de saber em que porta o painel está.
    """

    def __init__(self):
        self._cliente = app.test_client()

    def post(self, rota, json=None, timeout=None):
        return _RespostaInterna(self._cliente.post(rota, json=json))

    def __enter__(self):
        return self

    def __exit__(self, *erro):
        return False


def _simular_em_segundo_plano(quantidade, intervalo, equipamentos, gateway, nome):
    try:
        simular_gateway("", quantidade, intervalo, equipamentos, gateway, nome, ClienteInterno())
    except Exception:  # noqa: BLE001 - a thread não tem a quem devolver o erro
        logging.exception("Simulação em segundo plano interrompida")


@app.post("/painel/simular")
def gerar_simulacao():
    """Gera um ensaio simulado com a quantidade de equipamentos escolhida no formulário.

    Uma única ESP simulada (o gateway) repassa as leituras de todos os
    equipamentos escolhidos, como no cenário de campo previsto.
    """
    quantidade = request.form.get("quantidade", type=int)
    if quantidade not in LEITURAS_PERMITIDAS:
        return {"erro": "Escolha 5, 10 ou 20 leituras."}, 400
    try:
        # Sem o campo (formulário antigo), vale um equipamento, como antes.
        equipamentos = selecionar_equipamentos(request.form.get("equipamentos", "1"), INFILTROMETROS)
        intervalo = intervalo_de_envio(request.form.get("envio"))
        gateway = selecionar_gateway(request.form.get("gateway"), GATEWAYS)
    except SelecaoInvalida as erro:
        return {"erro": str(erro)}, 400
    plural = "s" if len(equipamentos) > 1 else ""
    nome = f"Simulação de teste · {len(equipamentos)} equipamento{plural} via {gateway} · {quantidade} leituras"
    if intervalo:
        # Tempo real: as leituras continuam chegando com o navegador fechado.
        tarefa = Thread(target=_simular_em_segundo_plano, args=(quantidade, intervalo, equipamentos, gateway, nome),
                        daemon=True, name="simulacao-painel")
        tarefa.start()
        simulacoes.append(tarefa)
        return redirect(url_for("painel") + "#infiltrometros", code=303)
    ensaios = simular_gateway("", quantidade, 0, equipamentos, gateway, nome, ClienteInterno(), passo_ms=1000)
    if len(equipamentos) == 1:
        return redirect(url_for("painel", identificador=ensaios[equipamentos[0]]), code=303)
    return redirect(url_for("painel") + "#infiltrometros", code=303)


@app.post("/painel/ensaios")
def iniciar_com_equipamento():
    """Controle de ensaios: abre um ensaio por infiltrômetro, todos via o mesmo gateway.

    Cada infiltrômetro ganha o próprio ensaio e o próprio CSV. A ESP descobre o
    ``ensaio_id`` de cada um em GET /api/gateways/<gateway_id>.
    """
    nome = (request.form.get("nome") or "").strip()
    if not 1 <= len(nome) <= 80 or not nome.isprintable():
        return {"erro": "Use um nome de 1 a 80 caracteres em uma linha."}, 400
    try:
        equipamentos = selecionar_equipamentos(request.form.get("equipamentos", "1"), INFILTROMETROS)
        gateway = selecionar_gateway(request.form.get("gateway"), GATEWAYS)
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
        return redirect(url_for("painel", identificador=criados[equipamentos[0]]), code=303)
    return redirect(url_for("painel") + "#controle", code=303)


@app.get("/painel/<uuid:identificador>/csv")
def baixar_csv(identificador):
    return send_file(BytesIO(dados.exportar(identificador)), mimetype="text/csv",
                     as_attachment=True, download_name=f"{identificador}.csv", max_age=0)


@app.errorhandler(404)
@app.errorhandler(FileNotFoundError)
def inexistente(erro):
    return {"erro": "Ensaio ou rota inexistente."}, 404


@app.errorhandler(Conflito)
def conflito(erro):
    return {"erro": str(erro)}, 409


def _numero(valor):
    if type(valor) not in (int, float):
        return False
    try:
        return math.isfinite(float(valor))
    except OverflowError:
        return False


@app.post("/api/ensaios")
def iniciar():
    config = request.get_json(silent=True)
    if not isinstance(config, dict) or not {"infiltrometro_id"} <= set(config) <= {
            "infiltrometro_id", "nome", "origem", "gateway_id"}:
        return {"erro": "Envie um objeto JSON com infiltrometro_id e, se quiser, nome, origem e gateway_id."}, 400
    infiltrometro = config["infiltrometro_id"]
    if not isinstance(infiltrometro, str) or not ID_INFILTROMETRO.fullmatch(infiltrometro):
        return {"erro": "infiltrometro_id deve ter de 1 a 32 letras, números, - ou _."}, 400
    nome = config.get("nome")
    if nome is not None:
        if not isinstance(nome, str) or not 1 <= len(nome.strip()) <= 80 or not nome.strip().isprintable():
            return {"erro": "Use um nome de 1 a 80 caracteres em uma linha."}, 400
        nome = nome.strip()
    origem = config.get("origem", "equipamento")
    if origem not in ORIGENS:
        return {"erro": "origem deve ser simulado ou equipamento."}, 400
    gateway = config.get("gateway_id")
    if gateway is not None and not (isinstance(gateway, str) and ID_GATEWAY.fullmatch(gateway)):
        return {"erro": "gateway_id deve ter de 1 a 32 letras, números, - ou _."}, 400
    identificador = dados.criar(COLUNAS, nome, infiltrometro=infiltrometro, origem=origem, gateway=gateway)
    return {"ensaio_id": str(identificador), "infiltrometro_id": infiltrometro, "gateway_id": gateway,
            "estado": "ativo"}, 201


@app.post("/api/medicoes")
def medir():
    if not request.is_json:
        return {"erro": "Use Content-Type: application/json."}, 415
    m = request.get_json(silent=True)
    obrigatorios = {"infiltrometro_id", "ensaio_id", *CAMPOS_LEITURA} - {"nivel_mm"}
    opcionais = {"nivel_mm", "gateway_id"}
    if not isinstance(m, dict) or not obrigatorios <= set(m) <= obrigatorios | opcionais:
        return {"erro": "Campos esperados: " + ", ".join(("infiltrometro_id", "ensaio_id", *CAMPOS_LEITURA))
                + " (nivel_mm e gateway_id são opcionais)."}, 400
    if not isinstance(m["infiltrometro_id"], str) or not ID_INFILTROMETRO.fullmatch(m["infiltrometro_id"]):
        return {"erro": "infiltrometro_id inválido."}, 400
    try:
        ensaio = UUID(m["ensaio_id"]) if isinstance(m["ensaio_id"], str) else None
    except ValueError:
        ensaio = None
    if ensaio is None:
        return {"erro": "ensaio_id deve ser o identificador devolvido ao iniciar o ensaio."}, 400
    gateway = m.get("gateway_id")
    if gateway is not None and not (isinstance(gateway, str) and ID_GATEWAY.fullmatch(gateway)):
        return {"erro": "gateway_id inválido."}, 400
    if type(m["sequencia"]) is not int or m["sequencia"] < 1:
        return {"erro": "sequencia deve ser um inteiro positivo."}, 400
    if type(m["tempo_ms"]) is not int or m["tempo_ms"] < 0:
        return {"erro": "tempo_ms deve ser um inteiro não negativo."}, 400
    for campo in ("pressao_ar_kpa", "pressao_coluna_agua_kpa"):
        if not _numero(m[campo]):
            return {"erro": f"{campo} deve ser um número finito."}, 400
    nivel = m.get("nivel_mm")
    if nivel is not None and not (_numero(nivel) and nivel >= 0):
        return {"erro": "nivel_mm deve ser um número finito não negativo ou null."}, 400
    leitura = {
        "sequencia": m["sequencia"], "tempo_ms": m["tempo_ms"],
        "pressao_ar_kpa": float(m["pressao_ar_kpa"]),
        "pressao_coluna_agua_kpa": float(m["pressao_coluna_agua_kpa"]),
        "nivel_mm": float(nivel) if nivel is not None else None,
    }
    resultado = dados.receber(ensaio, m["infiltrometro_id"], leitura, gateway)
    corpo = {"infiltrometro_id": m["infiltrometro_id"], "ensaio_id": str(ensaio),
             "sequencia": m["sequencia"], **resultado}
    return corpo, 201 if resultado["resultado"] == "gravada" else 200


@app.post("/api/ensaios/<uuid:identificador>/encerrar")
def encerrar(identificador):
    dados.encerrar(identificador)
    return {"ensaio_id": str(identificador), "estado": "encerrado"}
