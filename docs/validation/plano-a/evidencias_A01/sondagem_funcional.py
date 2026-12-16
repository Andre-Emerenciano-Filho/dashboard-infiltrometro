"""Sondagem funcional da A01 (somente leitura do código; dados em diretório temporário).

Executa cenários contra o app real, com EnsaiosCSV apontado para um diretório
temporário. Não altera o repositório. Imprime um resultado por cenário.
"""
import csv
import io
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread

RAIZ = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(RAIZ))

import app as modulo_app  # noqa: E402
from armazenamento import COLUNAS, COLUNAS_LEGADO, EnsaiosCSV  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

registros = io.StringIO()
logging.basicConfig(stream=registros, level=logging.DEBUG)
modulo_app.app.logger.handlers = []


def resultado(cid, descricao, valor):
    print(f"[{cid}] {descricao}: {valor}", flush=True)


def novo_armazenamento():
    pasta = Path(tempfile.mkdtemp(prefix="a01_", dir=os.environ.get("TMPDIR")))
    dados = EnsaiosCSV(pasta)
    modulo_app.dados = dados
    return dados, pasta


cli = modulo_app.app.test_client()


def leitura(inf, ens, seq, tempo=0, ar=101.3, agua=0.98, **extra):
    corpo = {"infiltrometro_id": inf, "ensaio_id": ens, "sequencia": seq, "tempo_ms": tempo,
             "pressao_ar_kpa": ar, "pressao_coluna_agua_kpa": agua}
    corpo.update(extra)
    return corpo


def iniciar(inf, **extra):
    r = cli.post("/api/ensaios", json={"infiltrometro_id": inf, **extra})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["ensaio_id"]


# P01: simulador de linha de comando, HTTP real, um gateway e 3 instrumentos intercalados
dados, pasta = novo_armazenamento()
srv = make_server("127.0.0.1", 0, modulo_app.app, threaded=True)
t = Thread(target=srv.serve_forever, daemon=True)
t.start()
url = f"http://127.0.0.1:{srv.server_port}"
saida = subprocess.run([str(RAIZ / ".venv/bin/python"), str(RAIZ / "simulador.py"), "--url", url,
                        "--quantidade", "6", "--intervalo", "0", "--equipamentos", "3"],
                       capture_output=True, text=True, cwd=RAIZ, timeout=60)
resultado("P01", "simulador CLI 3 instrumentos via ESP-01, código de saída", saida.returncode)
arquivos = sorted(p.relative_to(pasta).as_posix() for p in pasta.rglob("*") if p.is_file())
resultado("P01", "arquivos gravados", [a.split("/")[0] + "/" + a.rsplit(".", 1)[-1] for a in arquivos])
for inf_dir in sorted(p for p in pasta.iterdir() if p.is_dir()):
    for csvp in inf_dir.glob("*.csv"):
        linhas = list(csv.DictReader(csvp.open(encoding="utf-8-sig"), delimiter=";"))
        ids = {l["infiltrometro_id"] for l in linhas}
        resultado("P01", f"{inf_dir.name}: linhas / IDs no CSV", (len(linhas), sorted(ids)))

# P02: download individual (formato)
ens_p01 = {p.parent.name: p.stem for p in pasta.glob("*/*.csv")}
r = cli.get(f"/painel/{ens_p01['INF-01']}/csv")
bruto = r.data
resultado("P02", "status / mimetype / disposition", (r.status_code, r.mimetype, r.headers.get("Content-Disposition")))
resultado("P02", "BOM UTF-8 presente", bruto.startswith(b"\xef\xbb\xbf"))
resultado("P02", "cabeçalho", bruto.decode("utf-8-sig").splitlines()[0])
resultado("P02", "primeira linha de dados", bruto.decode("utf-8-sig").splitlines()[1])
resultado("P02", "terminador de linha", "CRLF" if b"\r\n" in bruto else "LF")

# P03: existe CSV geral?
rotas = [r.rule for r in modulo_app.app.url_map.iter_rules()]
resultado("P03", "rotas com 'csv'", [x for x in rotas if "csv" in x])
for tentativa in ("/painel/csv", "/api/csv", "/painel/geral/csv", "/api/campanhas"):
    resultado("P03", f"GET {tentativa}", cli.get(tentativa).status_code)

# P04: reenvio idêntico, conflito, reinício
dados, pasta = novo_armazenamento()
e = iniciar("INF-01", gateway_id="ESP-01")
r1 = cli.post("/api/medicoes", json=leitura("INF-01", e, 1, gateway_id="ESP-01"))
r2 = cli.post("/api/medicoes", json=leitura("INF-01", e, 1, gateway_id="ESP-01"))
r3 = cli.post("/api/medicoes", json=leitura("INF-01", e, 1, ar=99.0, gateway_id="ESP-01"))
resultado("P04", "1º envio / reenvio idêntico / mesma seq com outro valor",
          [(r1.status_code, r1.get_json()["resultado"]), (r2.status_code, r2.get_json()["resultado"]),
           (r3.status_code, r3.get_json())])
modulo_app.dados = EnsaiosCSV(pasta)  # reinício do servidor
r4 = cli.post("/api/medicoes", json=leitura("INF-01", e, 1, gateway_id="ESP-01"))
resultado("P04", "reenvio idêntico após reinício", (r4.status_code, r4.get_json()["resultado"]))
r5 = cli.post("/api/medicoes", json=leitura("INF-01", e, 3, gateway_id="ESP-01"))
resultado("P04", "lacuna informada após seq 3", r5.get_json().get("sequencias_ausentes"))
resultado("P04", "linhas no CSV", len(modulo_app.dados.ler(e)))

# P05: validação estrutural
casos = {
    "NaN literal": b'{"infiltrometro_id":"INF-01","ensaio_id":"%s","sequencia":9,"tempo_ms":0,"pressao_ar_kpa":NaN,"pressao_coluna_agua_kpa":1}' % e.encode(),
    "Infinity literal": b'{"infiltrometro_id":"INF-01","ensaio_id":"%s","sequencia":9,"tempo_ms":0,"pressao_ar_kpa":Infinity,"pressao_coluna_agua_kpa":1}' % e.encode(),
    "pressao como texto": json.dumps(leitura("INF-01", e, 9, ar="101.3")).encode(),
    "sequencia booleana": json.dumps(leitura("INF-01", e, True)).encode(),
    "sequencia 0": json.dumps(leitura("INF-01", e, 0)).encode(),
    "tempo negativo": json.dumps(leitura("INF-01", e, 9, tempo=-1)).encode(),
    "campo extra": json.dumps(leitura("INF-01", e, 9, extra=1)).encode(),
    "sem pressao_ar": json.dumps({k: v for k, v in leitura("INF-01", e, 9).items() if k != "pressao_ar_kpa"}).encode(),
    "ensaio_id inválido": json.dumps(leitura("INF-01", "abc", 9)).encode(),
    "infiltrometro_id ../x": json.dumps(leitura("../x", e, 9)).encode(),
    "ensaio de outro infiltrômetro": json.dumps(leitura("INF-02", e, 9)).encode(),
    "gateway diferente": json.dumps(leitura("INF-01", e, 9, gateway_id="ESP-99")).encode(),
    "JSON malformado": b'{"infiltrometro_id":',
}
for nome, corpo in casos.items():
    r = cli.post("/api/medicoes", data=corpo, content_type="application/json")
    resultado("P05", nome, (r.status_code, (r.get_json() or {}).get("erro")))
r = cli.post("/api/medicoes", data=b"x", content_type="text/plain")
resultado("P05", "Content-Type text/plain", r.status_code)
resultado("P05", "linhas no CSV após inválidos (esperado 2)", len(modulo_app.dados.ler(e)))

# P06: N > 4 e IDs fora da lista do simulador
ids = [f"INF-{n:02d}" for n in range(1, 8)]
ens = {i: iniciar(i, gateway_id="ESP-01") for i in ids}
for seq in (1, 2):
    for i in ids:
        cli.post("/api/medicoes", json=leitura(i, ens[i], seq, gateway_id="ESP-01"))
lista = cli.get("/api/infiltrometros").get_json()["infiltrometros"]
resultado("P06", "IDs listados em /api/infiltrometros", [u["infiltrometro_id"] for u in lista])
resultado("P06", "GET /painel/infiltrometros/INF-07", cli.get("/painel/infiltrometros/INF-07").status_code)
resultado("P06", "gateway repassa", cli.get("/api/gateways/ESP-01").get_json()["infiltrometros"])
form = cli.post("/painel/simular", data={"quantidade": "5", "equipamentos": "5"})
resultado("P06", "painel: simulação com 5 equipamentos", (form.status_code, form.get_json()))

# P07: segundo ensaio ativo no mesmo infiltrômetro
dados, pasta = novo_armazenamento()
a = iniciar("INF-01", gateway_id="ESP-01")
b = cli.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"})
resultado("P07", "API: 2º ensaio ativo no mesmo infiltrômetro", b.status_code)
c = cli.post("/painel/ensaios", data={"nome": "x", "equipamentos": "1", "gateway": "ESP-01"})
resultado("P07", "painel: 2º ensaio ativo no mesmo infiltrômetro", c.status_code)
gw = cli.get("/api/gateways/ESP-01").get_json()
resultado("P07", "ensaios_ativos informados ao gateway", [x["ensaio_id"][:8] for x in gw["ensaios_ativos"]])
resultado("P07", "ensaios ativos de fato", sorted(x[:8] for x in (a, b.get_json()["ensaio_id"])))

# P08: encerrado, download vazio, rotas inexistentes
r = cli.post(f"/api/ensaios/{a}/encerrar")
r2 = cli.post("/api/medicoes", json=leitura("INF-01", a, 1, gateway_id="ESP-01"))
resultado("P08", "medição em ensaio encerrado", (r2.status_code, r2.get_json()))
r3 = cli.get(f"/painel/{a}/csv")
resultado("P08", "download de ensaio sem medições", (r3.status_code, r3.get_json()))
resultado("P08", "encerrar ensaio inexistente", cli.post("/api/ensaios/00000000-0000-4000-8000-000000000000/encerrar").status_code)

# P09: precisão numérica
dados, pasta = novo_armazenamento()
e = iniciar("INF-01")
valores = [(1, 101.30000000000001, 1e-07), (2, 101, 0), (3, -0.0, 123456789.123456789), (4, 5e-324, 1.7976931348623157e308)]
for seq, ar, agua in valores:
    r = cli.post("/api/medicoes", json=leitura("INF-01", e, seq, tempo=2**53 + seq, ar=ar, agua=agua))
    if r.status_code >= 300:
        resultado("P09", f"seq {seq} recusada", (r.status_code, r.get_json()))
for linha in modulo_app.dados.ler(e):
    resultado("P09", f"seq {linha['sequencia']} gravado", (linha["tempo_ms"], linha["pressao_ar_kpa"], linha["pressao_coluna_agua_kpa"], repr(linha["nivel_mm"])))
api = cli.get(f"/api/ensaios/{e}/medicoes").get_json()["medicoes"]
resultado("P09", "API devolve seq 1", (api[0]["pressao_ar_kpa"], api[0]["pressao_coluna_agua_kpa"]))
# reenvio idêntico do valor int 101 (gravado como 101.0)
r = cli.post("/api/medicoes", json=leitura("INF-01", e, 2, tempo=2**53 + 2, ar=101, agua=0))
resultado("P09", "reenvio de 101 (int) após gravado 101.0", (r.status_code, r.get_json()["resultado"]))

# P10: download durante coleta concorrente
dados, pasta = novo_armazenamento()
e = iniciar("INF-01")
parar = False
erros = []


def escrever():
    seq = 1
    while not parar:
        cli_w = modulo_app.app.test_client()
        cli_w.post("/api/medicoes", json=leitura("INF-01", e, seq, tempo=seq))
        seq += 1


def baixar(_):
    cli_d = modulo_app.app.test_client()
    r = cli_d.get(f"/painel/{e}/csv")
    if r.status_code == 409:
        return 0
    texto = r.data.decode("utf-8-sig")
    linhas = list(csv.reader(io.StringIO(texto), delimiter=";"))
    if any(len(l) != len(COLUNAS) for l in linhas):
        erros.append("linha com número de colunas diferente")
    if not texto.endswith("\n"):
        erros.append("arquivo termina sem quebra de linha (linha parcial)")
    return len(linhas) - 1


tw = Thread(target=escrever)
tw.start()
with ThreadPoolExecutor(4) as pool:
    contagens = list(pool.map(baixar, range(200)))
parar = True
tw.join()
resultado("P10", "200 downloads concorrentes: erros de formato", erros[:3] or "nenhum")
resultado("P10", "linhas vistas (min, max)", (min(contagens), max(contagens)))

# P11: falha de I/O (diretório do infiltrômetro sem permissão de escrita)
dados, pasta = novo_armazenamento()
e = iniciar("INF-01")
cli.post("/api/medicoes", json=leitura("INF-01", e, 1))
csvp = next(pasta.glob("INF-01/*.csv"))
os.chmod(csvp, 0o444)
modulo_app.app.config["PROPAGATE_EXCEPTIONS"] = False
r = cli.post("/api/medicoes", json=leitura("INF-01", e, 2))
resultado("P11", "medição com CSV somente leitura", (r.status_code, r.mimetype, (r.data[:60])))
resultado("P11", "linhas após falha (esperado 1)", len(modulo_app.dados.ler(e)))
r = cli.post("/api/medicoes", json=leitura("INF-01", e, 2))
resultado("P11", "reenvio da mesma seq após falha", r.status_code)
os.chmod(csvp, 0o644)
r = cli.post("/api/medicoes", json=leitura("INF-01", e, 2))
resultado("P11", "reenvio após recuperar permissão", (r.status_code, r.get_json()["resultado"]))

# P12: linha parcial no fim do CSV (queda de energia simulada)
dados, pasta = novo_armazenamento()
e = iniciar("INF-01")
cli.post("/api/medicoes", json=leitura("INF-01", e, 1))
csvp = next(pasta.glob("INF-01/*.csv"))
with csvp.open("a", encoding="utf-8") as f:
    f.write("2026-12-15T10:00:00.000-03:00;INF-01;" + e + ";2;10")  # sem quebra de linha
modulo_app.dados = EnsaiosCSV(pasta)
r = cli.post("/api/medicoes", json=leitura("INF-01", e, 3))
resultado("P12", "medição após linha parcial (reinício)", (r.status_code, r.mimetype))
r = cli.get("/api/infiltrometros")
resultado("P12", "GET /api/infiltrometros com linha parcial", r.status_code)
r = cli.get("/painel")
resultado("P12", "GET /painel com linha parcial", r.status_code)

# P13: ensaio legado (formato anterior) continua legível e recusa novas medições
dados, pasta = novo_armazenamento()
antigo = dados.criar(COLUNAS_LEGADO, "Antigo", [{"sequencia": "1", "tempo_ms": "0", "nivel_mm": "10"}])
resultado("P13", "painel do ensaio legado", cli.get(f"/painel/{antigo}").status_code)
resultado("P13", "CSV legado", cli.get(f"/painel/{antigo}/csv").data.decode("utf-8-sig").splitlines()[0])

# P14: ordem das linhas = chegada
dados, pasta = novo_armazenamento()
e = iniciar("INF-01")
for seq in (3, 1, 2):
    cli.post("/api/medicoes", json=leitura("INF-01", e, seq, tempo=seq))
resultado("P14", "ordem gravada para chegada 3,1,2", [l["sequencia"] for l in modulo_app.dados.ler(e)])

# P15: offline (assets locais)
for caminho in ("/static/painel.css", "/static/painel.js", "/static/infiltrometro.js", "/static/tema.js"):
    resultado("P15", caminho, cli.get(caminho).status_code)
html = cli.get("/painel").data.decode()
resultado("P15", "URLs externas no HTML do painel", [p for p in ("http://", "https://") if p in html.replace("http://www.w3.org", "")])

# P16: custo de leitura com histórico grande
dados, pasta = novo_armazenamento()
for n in range(20):
    inf = f"INF-{n % 4 + 1:02d}"
    ident = dados.criar(COLUNAS, f"E{n}", infiltrometro=inf, origem="simulado", gateway="ESP-01")
    caminho = next(pasta.glob(f"{inf}/{ident}.csv"))
    with caminho.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        for s in range(1, 5001):
            w.writerow(["2026-12-15T10:00:00.000-03:00", inf, ident, s, s * 1000, 101.3, 0.98, ""])
    if n < 16:
        (caminho.with_suffix(".encerrado")).touch()
for rota in ("/api/infiltrometros", "/api/gateways", "/painel"):
    t0 = time.perf_counter()
    for _ in range(3):
        cli.get(rota)
    resultado("P16", f"{rota} com 20 ensaios × 5000 linhas (média de 3, s)", round((time.perf_counter() - t0) / 3, 3))

# P17: logs emitidos para rejeições e conflitos
resultado("P17", "linhas de log WARNING/ERROR capturadas", [l for l in registros.getvalue().splitlines() if l.startswith(("WARNING", "ERROR"))][:5])

srv.shutdown()
