import sys
from io import BytesIO

from flask import Flask, redirect, render_template, request, send_file, url_for

from armazenamento import COLUNAS, Conflito, EnsaiosCSV
from simulador import nivel_simulado

app = Flask(__name__, template_folder="web/templates", static_folder="web/assets",
            static_url_path="/static")
app.jinja_env.autoescape = True
dados = EnsaiosCSV()


@app.get("/")
def status():
    return {"servico": "Infiltrômetros", "status": "online", "rede": bool(app.config.get("ENDERECOS_REDE"))}


@app.get("/painel")
@app.get("/painel/<uuid:identificador>")
def painel(identificador=None):
    ensaio = dados.consultar(identificador) if identificador else None
    return render_template("painel.jinja", ensaio=ensaio,
                           historico=dados.historico() if ensaio is None else [])


@app.post("/painel/simular")
def gerar_simulacao():
    quantidade = request.form.get("quantidade", type=int)
    if quantidade not in (5, 10, 20):
        return {"erro": "Escolha 5, 10 ou 20 leituras."}, 400
    linhas = (
        {"sequencia": seq, "tempo_ms": (seq - 1) * 1000, "nivel_mm": nivel_simulado(seq)}
        for seq in range(1, quantidade + 1)
    )
    identificador = dados.criar(COLUNAS, f"Simulação de teste · {quantidade} leituras", linhas)
    return redirect(url_for("painel", identificador=identificador), code=303)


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


@app.post("/api/ensaios")
def iniciar():
    nome = None
    if request.get_data():
        config = request.get_json(silent=True)
        if not isinstance(config, dict) or set(config) != {"nome"}:
            return {"erro": "Envie um objeto JSON com o campo nome."}, 400
        nome = config["nome"]
        if not isinstance(nome, str) or not 1 <= len(nome.strip()) <= 80 or not nome.strip().isprintable():
            return {"erro": "Use um nome de 1 a 80 caracteres em uma linha."}, 400
        nome = nome.strip()
    return {"ensaio_id": str(dados.criar(COLUNAS, nome)), "estado": "ativo"}, 201


@app.post("/api/ensaios/<uuid:identificador>/medicoes")
def medir(identificador):
    if not request.is_json:
        return {"erro": "Use Content-Type: application/json."}, 415
    m = request.get_json(silent=True)
    if not isinstance(m, dict) or set(m) != set(COLUNAS):
        return {"erro": "Envie sequencia, tempo_ms e nivel_mm."}, 400
    if type(m["sequencia"]) is not int or m["sequencia"] < 1:
        return {"erro": "sequencia deve ser um inteiro positivo."}, 400
    if type(m["tempo_ms"]) is not int or m["tempo_ms"] < 0:
        return {"erro": "tempo_ms deve ser um inteiro não negativo."}, 400
    nivel = m["nivel_mm"]
    if type(nivel) not in (int, float) or not 0 <= nivel <= sys.float_info.max:
        return {"erro": "nivel_mm deve ser um número finito não negativo."}, 400
    m["nivel_mm"] = float(nivel)
    nova = dados.receber(identificador, m)
    return {"sequencia": m["sequencia"], "resultado": "gravada" if nova else "duplicada"}, 201 if nova else 200


@app.post("/api/ensaios/<uuid:identificador>/encerrar")
def encerrar(identificador):
    dados.encerrar(identificador)
    return {"ensaio_id": str(identificador), "estado": "encerrado"}
