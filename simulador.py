"""Linha de comando e fachada legada do gateway simulado (A05, ADR-0002).

O padrão é uma única ESP simulada (``MockGateway``) repassando as leituras de N
infiltrômetros pela mesma API prevista para o hardware, só com as três grandezas
do contrato. As séries são hipóteses de teste, sem significado físico.

As funções ``leitura_simulada``, ``nivel_simulado``, ``simular``, ``simular_varios``
e ``simular_gateway`` são mantidas como legado: ainda geram ``nivel_mm`` porque
testes e o painel atual (gráfico de nível, até a A12/A13) dependem delas.
"""

import argparse
import math
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

import requests

from infiltro.config import configure_logging
from infiltro.core.exceptions import InfiltroError
from infiltro.core.identifiers import is_valid_device_id
from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.series import DEFAULT_GATEWAY_IDS, SyntheticSeries, default_device_ids
from infiltro.modules.gateway.transport import HttpTransport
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
GATEWAYS = DEFAULT_GATEWAY_IDS  # uma única ESP (hipótese reversível, ADR-0002)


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


def simular(url, quantidade, intervalo, infiltrometro="INF-01", nome=None, cliente=None, passo_ms=None,
            leitor=leitura_simulada):
    """Abre um ensaio, envia as leituras e encerra, sempre pela API.

    ``cliente`` permite trocar o HTTP real por outro com a mesma interface
    (``post`` que devolve ``raise_for_status()`` e ``json()``), como o painel faz.
    ``passo_ms``, se dado, fixa o tempo decorrido em (sequência − 1) × passo_ms em
    vez de medir o relógio: útil para gerar um ensaio inteiro de uma vez.
    ``leitor`` monta o corpo de cada medição; o padrão é o legado, com ``nivel_mm``.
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
            leitura = leitor(infiltrometro, ensaio_id, seq, tempo_ms, None)
            resposta = _enviar(cliente, base + "/medicoes", leitura)
            print(f"[{infiltrometro}] sequência {seq}: {resposta['resultado']}", flush=True)
            if seq < quantidade:
                time.sleep(intervalo)
        cliente.post(f"{base}/ensaios/{ensaio_id}/encerrar", timeout=5).raise_for_status()
        print(f"[{infiltrometro}] ensaio encerrado: {url.rstrip('/')}/painel/{ensaio_id}", flush=True)
        return ensaio_id


def simular_varios(url, quantidade, intervalo, infiltrometros=INFILTROMETROS, nome=None, novo_cliente=None,
                   passo_ms=None, leitor=leitura_simulada):
    """Roda um simulador por infiltrômetro ao mesmo tempo. Devolve {id: ensaio_id}.

    ``novo_cliente``, se dado, cria um cliente por infiltrômetro (um por thread).
    """
    with ThreadPoolExecutor(max_workers=len(infiltrometros)) as pool:
        futuros = {i: pool.submit(simular, url, quantidade, intervalo, i, nome,
                                  novo_cliente() if novo_cliente else None, passo_ms,
                                  leitor) for i in infiltrometros}
        return {i: f.result() for i, f in futuros.items()}


def simular_gateway(url, quantidade, intervalo, infiltrometros=INFILTROMETROS, gateway=GATEWAYS[0], nome=None,
                    cliente=None, passo_ms=None):
    """Legado: uma ESP simulada com as séries antigas (inclui ``nivel_mm``).

    Delega ao ``MockGateway``. ``cliente``, se dado, substitui a sessão HTTP
    (objeto com ``post(url, json=, timeout=)``). Devolve {infiltrometro_id: ensaio_id}.
    """
    for infiltrometro in infiltrometros:
        if infiltrometro not in SERIES:
            raise ValueError(f"Infiltrômetro sem série simulada: {infiltrometro}")
    with HttpTransport(url, session=cliente) as transporte:
        gateway_simulado = MockGateway(gateway, infiltrometros, transporte, reading_factory=leitura_simulada,
                                       interval_s=intervalo, step_ms=passo_ms)
        return gateway_simulado.run(quantidade, nome).sessions


def _ids_da_linha_de_comando(parser, args):
    if args.total is not None:
        try:
            return default_device_ids(args.total)
        except ValueError as erro:
            parser.error(str(erro))
    if args.infiltrometros:
        invalidos = [i for i in args.infiltrometros if not is_valid_device_id(i)]
        if invalidos:
            parser.error("IDs inválidos: " + ", ".join(invalidos))
        return tuple(dict.fromkeys(args.infiltrometros))
    try:
        return selecionar_equipamentos(args.equipamentos, INFILTROMETROS)
    except SelecaoInvalida as erro:
        parser.error(str(erro))


def main():
    parser = argparse.ArgumentParser(
        description="Simular uma ESP (gateway) enviando leituras sintéticas de infiltrômetros à API local. "
                    "Os dados são simulados e os ensaios ficam marcados com origem 'simulado'.")
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--quantidade", type=int, default=5, help="Leituras por infiltrômetro.")
    parser.add_argument("--intervalo", type=float, default=1, help="Pausa entre rodadas em segundos.")
    parser.add_argument("--passo-ms", type=int, default=None,
                        help="Fixa tempo_ms em (sequência - 1) x passo, em vez de medir o relógio.")
    parser.add_argument("--seed", type=int, default=0, help="Semente das séries dos IDs além de INF-01..INF-04.")
    escolha = parser.add_mutually_exclusive_group()
    escolha.add_argument("--equipamentos", default="todos",
                         help=f"Quantos dos IDs conhecidos participam: 1 a {len(INFILTROMETROS)} "
                              f"ou 'todos' (padrão). Usa os primeiros IDs: {', '.join(INFILTROMETROS)}.")
    escolha.add_argument("--total", type=int, default=None,
                         help="Gera N infiltrômetros INF-01, INF-02, ... (sem limite fixo).")
    escolha.add_argument("--infiltrometros", nargs="+", help="IDs escolhidos um a um.")
    envio = parser.add_mutually_exclusive_group()
    envio.add_argument("--gateway", default=GATEWAYS[0],
                       help=f"ID da ESP que repassa as leituras de todos os infiltrômetros (padrão: {GATEWAYS[0]}).")
    envio.add_argument("--sem-gateway", action="store_true",
                       help="OBSOLETO: cada infiltrômetro envia por conta própria (modo antigo).")
    args = parser.parse_args()
    if args.quantidade < 1 or not math.isfinite(args.intervalo) or args.intervalo < 0:
        parser.error("Use quantidade positiva e intervalo finito não negativo.")
    if args.passo_ms is not None and args.passo_ms < 0:
        parser.error("Use passo-ms não negativo.")
    selecionados = _ids_da_linha_de_comando(parser, args)
    configure_logging()
    try:
        if args.sem_gateway:
            if not set(selecionados) <= set(SERIES):
                parser.error("O modo --sem-gateway só aceita " + ", ".join(INFILTROMETROS) + ".")
            leitor = SyntheticSeries(args.seed).reading
            simular_varios(args.url, args.quantidade, args.intervalo, selecionados, passo_ms=args.passo_ms,
                           leitor=leitor)
            return
        try:
            gateway_simulado = None
            with HttpTransport(args.url) as transporte:
                gateway_simulado = MockGateway(args.gateway, selecionados, transporte,
                                               reading_factory=SyntheticSeries(args.seed).reading,
                                               interval_s=args.intervalo, step_ms=args.passo_ms)
                resultado = gateway_simulado.run(args.quantidade)
        except ValueError as erro:
            if gateway_simulado is None:
                parser.error(str(erro))
            raise
        for infiltrometro, contagem in resultado.results.items():
            print(f"{infiltrometro}: ensaio {resultado.sessions[infiltrometro]} {dict(contagem)}", flush=True)
        print(f"Painel: {args.url.rstrip('/')}/painel#infiltrometros", flush=True)
    except (InfiltroError, requests.RequestException) as erro:
        parser.exit(1, f"Falha na comunicação com {args.url}: {erro}\n")


if __name__ == "__main__":
    main()
