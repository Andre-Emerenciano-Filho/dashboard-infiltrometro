"""D08: matriz curta 1/5/10/20 instrumentos, com falhas, reinício, latência, taxa e memória.

Sobe o painel num processo próprio (pasta temporária), envia pelo mesmo caminho HTTP da ESP e
confere o registro independente do emissor com o disco e com os quatro downloads.
Uso: ``python tools/plano_d_matrix.py --out relatorio.json``. Não substitui o B06.
"""

import argparse
import json
import platform
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from infiltro.modules.gateway.esp_emulator import FAULTS, EspEmulator, FaultPlan, ledger_readings  # noqa: E402
from infiltro.modules.gateway.mock_gateway import MockGateway  # noqa: E402
from infiltro.modules.gateway.series import default_device_ids  # noqa: E402
from infiltro.modules.gateway.transport import GatewayTransportError, HttpTransport  # noqa: E402
from tools.load_test import FIELDS, Server, rows, summary  # noqa: E402

READINGS = 30


def peak_kib(server: Server) -> int | None:
    """``VmHWM``: pico de memória residente do processo do servidor."""
    try:
        for line in Path(f"/proc/{server.process.pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except OSError:
        return None
    return None


def download(url: str) -> list[dict[str, str]]:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    return rows(response.content)


def reconcile(server: Server, folder: Path, sessions: dict, campaign: str, ledgers: list) -> dict:
    """Compara o gerado com o disco e os quatro downloads."""
    expected = {(b["ensaio_id"], b["sequencia"]): tuple(float(b[f]) for f in FIELDS)
                for path in ledgers for b in ledger_readings(path)}

    def keyed(lines: list, session: str | None = None) -> dict:
        return {(line.get("ensaio_id", session), int(line["sequencia"])): tuple(float(line[f]) for f in FIELDS)
                for line in lines}

    disk_lines, raw_ok, simple_ok, disk = 0, True, True, {}
    general_raw = download(f"{server.url}/api/campanhas/{campaign}/csv?formato=bruto")
    general = download(f"{server.url}/api/campanhas/{campaign}/csv")
    for device, session in sessions.items():
        stored = rows((folder / device / f"{session}.csv").read_bytes())
        disk_lines += len(stored)
        disk.update(keyed(stored))
        raw = download(f"{server.url}/api/ensaios/{session}/csv?formato=bruto")
        simple = download(f"{server.url}/api/ensaios/{session}/csv")
        raw_ok &= raw == stored == [{k: r[k] for k in stored[0]} for r in general_raw if r["ensaio_id"] == session]
        projected = [{f: r[f] for f in FIELDS} for r in sorted(raw, key=lambda r: (int(r["tempo_ms"]),
                                                                                   int(r["sequencia"])))]
        simple_ok &= simple == projected == [{f: r[f] for f in FIELDS} for r in general
                                             if r["infiltrometro_id"] == device]
    return {"esperadas": len(expected), "linhas_disco": disk_lines,
            "linhas_bruto_geral": len(general_raw), "linhas_simplificado_geral": len(general),
            "faltando": len(expected.keys() - disk.keys()), "extras": len(disk.keys() - expected.keys()),
            "diferentes": sum(expected[k] != disk[k] for k in expected.keys() & disk.keys()),
            "brutos_conferem": raw_ok, "simplificados_conferem": simple_ok,
            "ok": bool(expected == disk and disk_lines == len(expected) == len(general_raw) == len(general)
                       and raw_ok and simple_ok)}


def scenario(name: str, instruments: int, *, faults=(), concurrent=False, restart=False,
             interval_s: float = 0.0) -> dict:
    folder = Path(tempfile.mkdtemp(prefix="plano-d-"))
    server = Server(str(folder))
    server.start()
    try:
        devices = default_device_ids(instruments)
        with HttpTransport(server.url) as transport:
            sessions = MockGateway("ESP-01", devices, transport).open_sessions()
            campaign = transport.get("/api/gateways/ESP-01")["campanha_ativa"]["campanha_id"]
        groups = [{d: s} for d, s in sessions.items()] if concurrent else [sessions]
        ledgers = [folder / f"_emissor-{i}.jsonl" for i in range(len(groups))]

        def send(index: int):
            with HttpTransport(server.url) as transport:
                return EspEmulator("ESP-01", groups[index], transport, seed=7,
                                   plan=FaultPlan(frozenset(faults), seed=7), interval_s=interval_s,
                                   max_attempts=40, retry_delay_s=0.05, max_delay_s=0.5,
                                   ledger=ledgers[index]).run(READINGS)

        def interrupt():
            time.sleep(interval_s * READINGS / 3)
            server.kill()
            time.sleep(1.5)
            server.start()

        killer = threading.Thread(target=interrupt) if restart else None
        begin = time.perf_counter()
        if killer:
            killer.start()
        with ThreadPoolExecutor(len(groups)) as pool:
            reports = list(pool.map(send, range(len(groups))))
        duration = time.perf_counter() - begin
        if killer:
            killer.join()
        total: dict = {}
        for report in reports:
            for key, value in report.summary().items():
                if key == "recusas":
                    codes = total.setdefault(key, {})
                    for code, count in value.items():
                        codes[code] = codes.get(code, 0) + count
                else:
                    total[key] = total.get(key, 0) + value
        check = reconcile(server, folder, sessions, campaign, ledgers)
        return {"cenario": name, "instrumentos": instruments, "leituras_por_instrumento": READINGS,
                "concorrencia": len(groups), "intervalo_s": interval_s, "falhas": list(faults),
                "reinicio": restart, "duracao_s": round(duration, 2),
                "gravacoes_por_s": round(total["gravadas"] / duration, 1),
                "latencia_confirmacao_ms": summary([ms for r in reports for ms in r.latencias_ms]),
                "pico_memoria_servidor_kib": None if restart else peak_kib(server), "emissor": total,
                "reconciliacao": check}
    finally:
        server.kill()


def change_of_campaign() -> dict:
    """Leituras de uma coleta encerrada não entram na seguinte."""
    folder = Path(tempfile.mkdtemp(prefix="plano-d-"))
    server = Server(str(folder))
    server.start()
    try:
        with HttpTransport(server.url) as transport:
            first = MockGateway("ESP-01", ["INF-01"], transport).open_sessions()
            transport.post(f"/api/ensaios/{first['INF-01']}/encerrar", {})
            second = MockGateway("ESP-01", ["INF-01"], transport).open_sessions()
            report = EspEmulator("ESP-01", first, transport, interval_s=0).run(5)
            stored = transport.get(f"/api/ensaios/{second['INF-01']}/medicoes")["medicoes"]
        return {"cenario": "troca de coleta", "emissor": report.summary(), "linhas_na_coleta_nova": len(stored),
                "ok": report.recusas == {409: 5} and not stored}
    finally:
        server.kill()


def _exercised(result: dict) -> bool:
    """Um cenário de falha só vale se a falha aconteceu."""
    sent = result["emissor"]
    if result["reinicio"] and not sent["sem_confirmacao"]:
        return False
    return not result["falhas"] or bool(sent["duplicadas"] and sent["invalidas_enviadas"] and sent["sem_confirmacao"])


def run() -> dict:
    results = [scenario(f"normal, {n} instrumento(s)", n) for n in (1, 5, 10, 20)]
    results.append(scenario("20 emissores concorrentes", 20, concurrent=True))
    results.append(scenario("todas as falhas, 5 instrumentos", 5, faults=FAULTS))
    results.append(scenario("reinício do servidor, 5 instrumentos", 5, restart=True, interval_s=0.2))
    switch = change_of_campaign()
    return {"data": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": platform.python_version(),
            "sistema": platform.platform(), "semente": 7, "cenarios": results, "troca_de_coleta": switch,
            "ok": switch["ok"] and all(r["reconciliacao"]["ok"] and not r["emissor"]["pendentes"]
                                       and _exercised(r) for r in results)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = run()
    except (GatewayTransportError, requests.RequestException) as error:
        sys.exit(f"Falha de comunicação: {error}")
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sys.exit(0 if report["ok"] else 1)
