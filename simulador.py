"""Simula infiltrômetros enviando leituras pela mesma API prevista para o hardware.

Cada infiltrômetro tem um ID fixo e uma série sintética própria. As séries são
hipóteses do simulador, sem relação física confirmada entre pressão e nível.
"""

import argparse
import math
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

import requests

from selecao import SelecaoInvalida, selecionar_equipamentos


# Séries sintéticas por infiltrômetro: valor inicial e variação por leitura.
SERIES = {
    "INF-01": {"nivel": (100.0, -0.5), "pressao_ar": (101.30, -0.02), "pressao_agua": (0.980, -0.005)},
    "INF-02": {"nivel": (150.0, -1.2), "pressao_ar": (100.80, -0.05), "pressao_agua": (1.470, -0.012)},
    # Hipótese reversível: mais duas unidades para testar ensaios com 3 ou 4 equipamentos.
    "INF-03": {"nivel": (120.0, -0.8), "pressao_ar": (101.10, -0.03), "pressao_agua": (1.180, -0.008)},
    "INF-04": {"nivel": (180.0, -1.5), "pressao_ar": (100.50, -0.04), "pressao_agua": (1.760, -0.015)},
}
INFILTROMETROS = tuple(SERIES)
# Hipótese reversível: uma única ESP32 (gateway) recebe as leituras de todos os
# infiltrômetros e as repassa ao servidor. O ID definitivo vem do firmware.
GATEWAYS = ("ESP-01",)


def _valor(inicio, passo, sequencia, minimo=None):
    valor = round(inicio + passo * (sequencia - 1), 4)
    return max(minimo, valor) if minimo is not None else valor


def nivel_simulado(sequencia, infiltrometro="INF-01"):
    return _valor(*SERIES[infiltrometro]["nivel"], sequencia, minimo=0.0)


def leitura_simulada(infiltrometro, ensaio_id, sequencia, tempo_ms, gateway=None):
    serie = SERIES[infiltrometro]
    leitura = {
        "infiltrometro_id": infiltrometro,
        "ensaio_id": ensaio_id,
        "sequencia": sequencia,
        "tempo_ms": tempo_ms,
        "pressao_ar_kpa": _valor(*serie["pressao_ar"], sequencia),
        "pressao_coluna_agua_kpa": _valor(*serie["pressao_agua"], sequencia),
        "nivel_mm": nivel_simulado(sequencia, infiltrometro),
    }
    if gateway is not None:
        leitura["gateway_id"] = gateway  # opcional no contrato: só quando há gateway
    return leitura


def _enviar(cliente, rota, corpo):
    """Envia a mesma leitura até três vezes se faltar a confirmação."""
    for tentativa in range(3):
        try:
            resposta = cliente.post(rota, json=corpo, timeout=5)
            resposta.raise_for_status()
            return resposta.json()
        except (requests.Timeout, requests.ConnectionError):
            if tentativa == 2:
                raise
            time.sleep(0.5)


def simular(url, quantidade, intervalo, infiltrometro="INF-01", nome=None, cliente=None, passo_ms=None):
    """Abre um ensaio, envia as leituras e encerra, sempre pela API.

    ``cliente`` permite trocar o HTTP real por outro com a mesma interface
    (``post`` que devolve ``raise_for_status()`` e ``json()``), como o painel faz.
    ``passo_ms``, se dado, fixa o tempo decorrido em (sequência − 1) × passo_ms em
    vez de medir o relógio: útil para gerar um ensaio inteiro de uma vez.
    """
    if infiltrometro not in SERIES:
        raise ValueError(f"Infiltrômetro sem série simulada: {infiltrometro}")
    base = url.rstrip("/") + "/api"
    with (requests.Session() if cliente is None else nullcontext(cliente)) as cliente:
        inicio = cliente.post(base + "/ensaios", json={
            "infiltrometro_id": infiltrometro, "origem": "simulado",
            "nome": nome or f"Simulação {infiltrometro}",
        }, timeout=5)
        inicio.raise_for_status()
        ensaio_id = inicio.json()["ensaio_id"]
        print(f"[{infiltrometro}] ensaio {ensaio_id}", flush=True)
        origem = time.monotonic()
        for seq in range(1, quantidade + 1):
            tempo_ms = (seq - 1) * passo_ms if passo_ms is not None else int((time.monotonic() - origem) * 1000)
            leitura = leitura_simulada(infiltrometro, ensaio_id, seq, tempo_ms)
            resposta = _enviar(cliente, base + "/medicoes", leitura)
            print(f"[{infiltrometro}] sequência {seq}: {resposta['resultado']}", flush=True)
            if seq < quantidade:
                time.sleep(intervalo)
        cliente.post(f"{base}/ensaios/{ensaio_id}/encerrar", timeout=5).raise_for_status()
        print(f"[{infiltrometro}] ensaio encerrado: {url.rstrip('/')}/painel/{ensaio_id}", flush=True)
        return ensaio_id


def simular_varios(url, quantidade, intervalo, infiltrometros=INFILTROMETROS, nome=None, novo_cliente=None,
                   passo_ms=None):
    """Roda um simulador por infiltrômetro ao mesmo tempo. Devolve {id: ensaio_id}.

    ``novo_cliente``, se dado, cria um cliente por infiltrômetro (um por thread).
    """
    with ThreadPoolExecutor(max_workers=len(infiltrometros)) as pool:
        futuros = {i: pool.submit(simular, url, quantidade, intervalo, i, nome,
                                  novo_cliente() if novo_cliente else None, passo_ms) for i in infiltrometros}
        return {i: f.result() for i, f in futuros.items()}


def simular_gateway(url, quantidade, intervalo, infiltrometros=INFILTROMETROS, gateway=GATEWAYS[0], nome=None,
                    cliente=None, passo_ms=None):
    """Simula uma única ESP (gateway) repassando as leituras de vários infiltrômetros.

    Abre um ensaio por infiltrômetro, todos vinculados ao gateway, e envia as
    leituras intercaladas por um só cliente, como a ESP fará: a cada rodada,
    uma leitura de cada infiltrômetro. Cada leitura leva o próprio
    ``infiltrometro_id``, então os dados continuam separados por unidade.
    Devolve {infiltrometro_id: ensaio_id}.
    """
    for infiltrometro in infiltrometros:
        if infiltrometro not in SERIES:
            raise ValueError(f"Infiltrômetro sem série simulada: {infiltrometro}")
    base = url.rstrip("/") + "/api"
    with (requests.Session() if cliente is None else nullcontext(cliente)) as cliente:
        ensaios = {}
        for infiltrometro in infiltrometros:
            inicio = cliente.post(base + "/ensaios", json={
                "infiltrometro_id": infiltrometro, "gateway_id": gateway, "origem": "simulado",
                "nome": nome or f"Simulação {infiltrometro} via {gateway}",
            }, timeout=5)
            inicio.raise_for_status()
            ensaios[infiltrometro] = inicio.json()["ensaio_id"]
            print(f"[{gateway}] {infiltrometro}: ensaio {ensaios[infiltrometro]}", flush=True)
        origem = time.monotonic()
        for seq in range(1, quantidade + 1):
            for infiltrometro, ensaio_id in ensaios.items():
                tempo_ms = ((seq - 1) * passo_ms if passo_ms is not None
                            else int((time.monotonic() - origem) * 1000))
                leitura = leitura_simulada(infiltrometro, ensaio_id, seq, tempo_ms, gateway)
                resposta = _enviar(cliente, base + "/medicoes", leitura)
                print(f"[{gateway}] {infiltrometro} sequência {seq}: {resposta['resultado']}", flush=True)
            if seq < quantidade:
                time.sleep(intervalo)
        for ensaio_id in ensaios.values():
            cliente.post(f"{base}/ensaios/{ensaio_id}/encerrar", timeout=5).raise_for_status()
        print(f"[{gateway}] ensaios encerrados: {url.rstrip('/')}/painel#infiltrometros", flush=True)
        return ensaios


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enviar leituras sintéticas de infiltrômetros à API local.")
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--quantidade", type=int, default=5)
    parser.add_argument("--intervalo", type=float, default=1, help="Pausa entre envios em segundos.")
    escolha = parser.add_mutually_exclusive_group()
    escolha.add_argument("--equipamentos", default="todos",
                         help=f"Quantos equipamentos participam do ensaio: 1 a {len(INFILTROMETROS)} "
                              f"ou 'todos' (padrão). Usa os primeiros IDs: {', '.join(INFILTROMETROS)}.")
    escolha.add_argument("--infiltrometros", nargs="+", choices=INFILTROMETROS,
                         help="IDs simulados escolhidos um a um, no lugar de --equipamentos.")
    envio = parser.add_mutually_exclusive_group()
    envio.add_argument("--gateway", default=GATEWAYS[0],
                       help=f"ID da ESP que repassa as leituras de todos os infiltrômetros (padrão: {GATEWAYS[0]}).")
    envio.add_argument("--sem-gateway", action="store_true",
                       help="Cada infiltrômetro envia por conta própria, ao mesmo tempo (modo antigo).")
    args = parser.parse_args()
    if args.quantidade < 1 or not math.isfinite(args.intervalo) or args.intervalo < 0:
        parser.error("Use quantidade positiva e intervalo finito não negativo.")
    if args.infiltrometros:
        selecionados = tuple(dict.fromkeys(args.infiltrometros))
    else:
        try:
            selecionados = selecionar_equipamentos(args.equipamentos, INFILTROMETROS)
        except SelecaoInvalida as erro:
            parser.error(str(erro))
    try:
        if args.sem_gateway:
            simular_varios(args.url, args.quantidade, args.intervalo, selecionados)
        else:
            simular_gateway(args.url, args.quantidade, args.intervalo, selecionados, args.gateway)
    except requests.RequestException as erro:
        parser.exit(1, f"Falha na comunicação com {args.url}: {erro}\n")
