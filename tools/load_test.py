"""B06: coleta prolongada contra um servidor real, com falhas de transporte provocadas.

Sobe o painel num processo próprio (pasta temporária), envia uma leitura por segundo de cada
instrumento com atraso, perda e reenvio, derruba o servidor no meio, mantém um Chrome aberto
(fechado e reaberto), baixa CSVs durante a gravação e, no fim, compara o emitido, o
confirmado, o gravado e o exportado. Uso: ``python tools/load_test.py --instruments 5
--seconds 3600 --out relatorio.json`` (requer ``requirements-dev.txt`` e Google Chrome).
"""

import argparse
import csv
import io
import json
import random
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SERVER = ("import sys; from werkzeug.serving import make_server; from armazenamento import EnsaiosCSV\n"
          "from infiltro.main import create_app; from infiltro.config import configure_logging\n"
          "from pathlib import Path\n"
          "configure_logging(30, Path(sys.argv[1]) / '_logs'); d = EnsaiosCSV(sys.argv[1])\n"
          "make_server('127.0.0.1', int(sys.argv[2]), create_app(lambda: d), threaded=True).serve_forever()")
FIELDS = ("tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")


class Server:
    def __init__(self, folder: str):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.folder, self.url, self.process = folder, f"http://127.0.0.1:{self.port}", None

    def start(self) -> None:
        self.process = subprocess.Popen([sys.executable, "-c", SERVER, self.folder, str(self.port)], cwd=ROOT,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                requests.get(self.url + "/api/campanhas", timeout=1)
                return
            except requests.ConnectionError:
                time.sleep(0.1)
        raise RuntimeError("o servidor não respondeu")

    def kill(self) -> None:
        self.process.send_signal(signal.SIGKILL)
        self.process.wait()

    def rss_kib(self) -> int | None:
        try:
            for line in Path(f"/proc/{self.process.pid}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    return int(line.split()[1])
        except OSError:
            return None
        return None


def rows(content: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


def summary(values: list[float]) -> dict:
    if not values:
        return {}
    ordered = sorted(values)
    return {"n": len(values), "mediana": round(statistics.median(ordered), 1),
            "p95": round(ordered[int(len(ordered) * 0.95) - 1], 1), "max": round(ordered[-1], 1)}


class Sender(threading.Thread):
    """Gateway: 1 Hz por instrumento, com atraso, transmissão perdida, confirmação perdida e lacunas."""

    def __init__(self, url: str, sessions: dict[str, str], seconds: int):
        super().__init__(daemon=True)
        self.url, self.sessions, self.seconds = url, sessions, seconds
        self.random = random.Random(1234)
        self.confirmed: dict[str, dict[int, tuple]] = {d: {} for d in sessions}
        self.gaps: dict[str, list[int]] = {d: [] for d in sessions}
        self.counts = dict.fromkeys(("tentativas", "gravada", "duplicada", "sem_conexao", "erro_http",
                                     "atrasadas", "transmissao_perdida", "confirmacao_perdida"), 0)
        self.latency: list[float] = []
        self.emitted = 0

    def run(self) -> None:
        http, pending, start = requests.Session(), [], time.monotonic()
        for second in range(1, self.seconds + 1):
            for device in self.sessions:
                self.emitted += 1
                reading = (device, second, (second * 1000, round(101.3 + self.random.random(), 6),
                                            round(1.0 + self.random.random(), 6)))
                draw = self.random.random()
                if second % 997 == 0:
                    self.gaps[device].append(second)  # lacuna provocada: nunca enviada
                elif draw < 0.02:
                    self.counts["atrasadas"] += 1
                    pending.append((second + self.random.randint(1, 5), reading))
                elif draw < 0.03:
                    self.counts["transmissao_perdida"] += 1
                    pending.append((second + 10, reading))
                else:
                    pending.append((second, reading))
            due = [p for p in pending if p[0] <= second]
            pending = [p for p in pending if p[0] > second]
            for _, reading in due:
                if not self.send(http, reading):
                    pending.append((second + 1, reading))  # sem conexão: reenvia depois
                elif self.random.random() < 0.02:
                    self.counts["confirmacao_perdida"] += 1
                    pending.append((second + 3, reading))  # o gateway não viu a resposta
            time.sleep(max(0.0, start + second - time.monotonic()))
        while pending:
            pending = [p for p in pending if not self.send(http, p[1])]
            time.sleep(0.2)

    def send(self, http: requests.Session, reading: tuple) -> bool:
        device, sequence, values = reading
        self.counts["tentativas"] += 1
        body = {"infiltrometro_id": device, "ensaio_id": self.sessions[device], "sequencia": sequence,
                "gateway_id": "ESP-01", **dict(zip(FIELDS, values, strict=True))}
        begin = time.perf_counter()
        try:
            response = http.post(self.url + "/api/medicoes", json=body, timeout=10)
        except requests.RequestException:
            self.counts["sem_conexao"] += 1
            return False
        self.latency.append((time.perf_counter() - begin) * 1000)
        if response.status_code not in (200, 201):
            self.counts["erro_http"] += 1
            return False
        self.counts[response.json()["resultado"]] += 1
        self.confirmed[device][sequence] = values
        return True


def check_download(url: str, campaign: str, sessions: dict[str, str], sizes: dict) -> list[str]:
    """Durante a gravação: sem duplicata e o individual (baixado depois) contém o geral."""
    problems = []
    general = requests.get(f"{url}/api/campanhas/{campaign}/csv", timeout=60)
    if general.status_code != 200:
        return [f"geral {general.status_code}"]
    sizes["csv_geral_kib"] = round(len(general.content) / 1024, 1)
    table = rows(general.content)
    for device, session in sessions.items():
        own = [tuple(r[f] for f in FIELDS) for r in table if r["infiltrometro_id"] == device]
        single = requests.get(f"{url}/api/ensaios/{session}/csv", timeout=60)
        later = [tuple(r[f] for f in FIELDS) for r in rows(single.content)]
        if len(own) != len(set(own)) or later[:len(own)] != own:
            problems.append(f"divergência em {device}")
    return problems


def run(instruments: int, seconds: int) -> dict:
    folder = tempfile.mkdtemp(prefix="carga_")
    server = Server(folder)
    server.start()
    devices = [f"INF-{i:02d}" for i in range(1, instruments + 1)]
    sessions, campaign = {}, None
    for device in devices:
        opened = requests.post(server.url + "/api/ensaios", timeout=10, json={
            "infiltrometro_id": device, "gateway_id": "ESP-01", "origem": "simulado"}).json()
        sessions[device], campaign = opened["ensaio_id"], opened["campanha_id"]
    sender = Sender(server.url, sessions, seconds)
    memory, sizes, poll_latency, download_problems, page_errors = [], {}, [], [], []
    events = {"queda": seconds * 0.5, "fechar": seconds * 0.3, "reabrir": seconds * 0.7}
    downloads, down_seconds = 0, 0.0

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")

        def open_page():
            page = browser.new_page()
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: "/medicoes?" in r.url and r.ok and sizes.setdefault(
                "respostas_incrementais_kib", []).append(len(r.body()) / 1024))
            page.goto(server.url + "/painel/simulado")
            return page

        page, start = open_page(), time.monotonic()
        sender.start()
        next_sample = next_download = 0.0
        while sender.is_alive():
            elapsed = time.monotonic() - start
            if elapsed >= events.get("queda", float("inf")):
                del events["queda"]
                before = time.monotonic()
                server.kill()
                time.sleep(min(10, seconds / 10))
                server.start()
                down_seconds = round(time.monotonic() - before, 1)
            if page and elapsed >= events.get("fechar", float("inf")):
                del events["fechar"]
                page.close()
                page = None
            if not page and elapsed >= events.get("reabrir", float("inf")):
                del events["reabrir"]
                page = open_page()
            if elapsed >= next_sample:
                next_sample = elapsed + max(5, seconds / 60)
                memory.append(server.rss_kib())
                begin = time.perf_counter()
                requests.get(f"{server.url}/api/campanhas/{campaign}/medicoes?limite=1000", timeout=30)
                poll_latency.append((time.perf_counter() - begin) * 1000)
            if elapsed >= next_download and elapsed > 5:
                next_download = elapsed + max(15, seconds / 12)
                downloads += 1
                download_problems += check_download(server.url, campaign, sessions, sizes)
            (page.wait_for_timeout if page else lambda ms: time.sleep(ms / 1000))(500)
        duration = round(time.monotonic() - start, 1)

        page = page or open_page()
        expected = {d: len(sender.confirmed[d]) for d in devices}
        page.wait_for_function(
            "total => [...document.querySelectorAll('#visao-corpo tr td:last-child')]"
            ".reduce((s, td) => s + Number(td.textContent), 0) === total", arg=sum(expected.values()),
            timeout=120_000)
        shown = [int(t) for t in page.locator("#visao-corpo tr td:last-child").all_inner_texts()]
        browser.close()

    general = rows(requests.get(f"{server.url}/api/campanhas/{campaign}/csv", timeout=120).content)
    checks = {"confirmado_igual_gravado": True, "sem_duplicatas": True, "geral_igual_individuais": True,
              "lacunas_iguais_as_provocadas": True, "tela_igual_ao_confirmado": shown == list(expected.values())}
    for device, session in sessions.items():
        stored = rows((Path(folder) / device / f"{session}.csv").read_bytes())
        single = rows(requests.get(f"{server.url}/api/ensaios/{session}/csv", timeout=120).content)
        by_sequence = {int(r["sequencia"]): tuple(float(r[f]) for f in FIELDS) for r in stored}
        confirmed = {s: tuple(map(float, v)) for s, v in sender.confirmed[device].items()}
        checks["confirmado_igual_gravado"] &= by_sequence == confirmed
        checks["sem_duplicatas"] &= len(stored) == len(by_sequence)
        checks["geral_igual_individuais"] &= (
            [{k: v for k, v in r.items() if k != "infiltrometro_id"} for r in general
             if r["infiltrometro_id"] == device] == single and len(single) == len(stored))
        missing = sorted(set(range(1, seconds + 1)) - set(by_sequence))
        checks["lacunas_iguais_as_provocadas"] &= missing == sender.gaps[device]
    server.kill()
    received = sizes.pop("respostas_incrementais_kib", [])
    return {
        "instrumentos": instruments, "segundos": seconds, "duracao_s": duration, "pasta_dados": folder,
        "emitidas": sender.emitted, "confirmadas": sum(len(v) for v in sender.confirmed.values()),
        "lacunas_provocadas": sum(len(v) for v in sender.gaps.values()), "envio": sender.counts,
        "servidor_fora_s": down_seconds, "latencia_post_ms": summary(sender.latency),
        "latencia_consulta_1000_ms": summary(poll_latency), "resposta_no_navegador_kib": summary(received),
        "memoria_servidor_kib": {"inicio": memory[0], "max": max(m for m in memory if m), "fim": memory[-1]},
        "downloads_durante_gravacao": downloads, "problemas_download": download_problems,
        "erros_pagina": page_errors, "tamanhos": sizes, "verificacoes": checks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--instruments", type=int, default=5)
    parser.add_argument("--seconds", type=int, default=3600)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.instruments, args.seconds)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = all(report["verificacoes"].values()) and not report["problemas_download"] and not report["erros_pagina"]
    sys.exit(0 if ok else 1)
