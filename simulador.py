import argparse
import math
import time

import requests


def nivel_simulado(sequencia):
    return max(0, 100 - 0.5 * (sequencia - 1))


def simular(url, quantidade, intervalo):
    with requests.Session() as cliente:
        base = url.rstrip("/") + "/api/ensaios"
        inicio = cliente.post(base, timeout=5)
        inicio.raise_for_status()
        identificador = inicio.json()["ensaio_id"]
        ensaio = f"{base}/{identificador}"
        print(f"Ensaio {identificador}", flush=True)
        origem = time.monotonic()
        for seq in range(1, quantidade + 1):
            medicao = {
                "sequencia": seq,
                "tempo_ms": int((time.monotonic() - origem) * 1000),
                "nivel_mm": nivel_simulado(seq),
            }
            for tentativa in range(3):
                try:
                    resposta = cliente.post(ensaio + "/medicoes", json=medicao, timeout=5)
                    resposta.raise_for_status()
                    break
                except (requests.Timeout, requests.ConnectionError):
                    if tentativa == 2:
                        raise
                    time.sleep(0.5)
            print(f"Sequência {seq}: {resposta.json()['resultado']}", flush=True)
            if seq < quantidade:
                time.sleep(intervalo)
        fim = cliente.post(ensaio + "/encerrar", timeout=5)
        fim.raise_for_status()
        print("Ensaio encerrado.")
        print(f"Abra o resultado no navegador: {url.rstrip('/')}/painel/{identificador}")
        return identificador


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enviar níveis de água sintéticos à API local.")
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--quantidade", type=int, default=5)
    parser.add_argument("--intervalo", type=float, default=1, help="Pausa entre envios em segundos.")
    args = parser.parse_args()
    if args.quantidade < 1 or not math.isfinite(args.intervalo) or args.intervalo < 0:
        parser.error("Use quantidade positiva e intervalo finito não negativo.")
    try:
        simular(args.url, args.quantidade, args.intervalo)
    except requests.RequestException as erro:
        parser.exit(1, f"Falha na comunicação com {args.url}: {erro}\n")
