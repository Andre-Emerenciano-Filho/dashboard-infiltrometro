"""Inicia o servidor local antes de abrir o navegador padrão."""

import argparse
import ipaddress
import socket
import webbrowser

import requests
from werkzeug.serving import make_server

from app import app, dados
from infiltro.config import code_version, configure_logging


def enderecos_rede(porta):
    nome = socket.gethostname()
    try:
        ips = socket.gethostbyname_ex(nome)[2]
    except OSError:
        ips = []
    # No Linux o nome da máquina costuma apontar só para 127.0.1.1. Uma conexão
    # UDP (que não envia pacotes) revela o IP da interface usada para a rede.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
            sonda.connect(("10.255.255.255", 1))
            ips.append(sonda.getsockname()[0])
    except OSError:
        pass
    hosts = sorted({ip for ip in ips if not ip.startswith("127.")}) or [nome]
    return [f"http://{host}:{porta}/painel" for host in hosts]


def validar_host(texto):
    """IP de uma interface desta máquina (``--host``); ``ValueError`` explica a recusa."""
    ip = ipaddress.ip_address(texto)
    if ip.is_unspecified:
        raise ValueError("Use --rede para escutar em todas as interfaces.")
    familia = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
    with socket.socket(familia, socket.SOCK_STREAM) as sonda:
        try:
            sonda.bind((str(ip), 0))
        except OSError as erro:
            raise ValueError(f"{ip} não é um endereço desta máquina.") from erro
    return str(ip)


def main():
    parser = argparse.ArgumentParser(description="Abrir o painel de infiltrômetros.")
    alcance = parser.add_mutually_exclusive_group()
    alcance.add_argument("--rede", action="store_true", help="Permitir acesso por todas as interfaces de rede.")
    alcance.add_argument("--host", help="Escutar só neste IP (recomendado em campo: o da rede da ESP).")
    parser.add_argument("--porta", type=int, default=5000)
    args = parser.parse_args()
    configure_logging(folder=dados.pasta / "_logs")
    if not 1 <= args.porta <= 65535:
        parser.error("Escolha uma porta entre 1 e 65535.")
    host = "0.0.0.0" if args.rede else "127.0.0.1"
    if args.host:
        try:
            host = validar_host(args.host)
        except ValueError as erro:
            candidatos = ", ".join(u.split("//")[1].rsplit(":", 1)[0] for u in enderecos_rede(args.porta))
            parser.error(f"--host inválido: {erro} IPs encontrados: {candidatos}.")
    local = "127.0.0.1" if host == "0.0.0.0" else (f"[{host}]" if ":" in host else host)
    exposto = args.rede or not ipaddress.ip_address(host).is_loopback
    if exposto and app.debug:
        raise SystemExit("O modo de depuração não é permitido com o painel exposto na rede.")
    origem = f"http://{local}:{args.porta}"
    painel = origem + "/painel"
    try:
        status = requests.get(origem, timeout=1)
    except requests.ConnectionError:
        status = None
    if status is not None:
        if (status.ok and status.headers.get("Content-Type", "").startswith("application/json")
                and status.json().get("servico") == "Infiltrômetros"
                and requests.get(painel, timeout=2).ok):
            if status.json().get("versao") != code_version():
                raise SystemExit(f"Há um servidor de uma versão anterior aberto na porta {args.porta}; as telas "
                                 "não vão mostrar as mudanças. Encerre-o (Ctrl+C na janela dele, ou "
                                 f"'fuser -k {args.porta}/tcp') e abra o painel de novo.")
            if exposto and not status.json().get("rede"):
                raise SystemExit("Feche a janela do servidor local antes de iniciar no modo rede.")
            webbrowser.open(painel)
            return
        raise SystemExit(f"A porta {args.porta} está ocupada. Confira a janela do servidor anterior.")

    app.config["ENDERECOS_REDE"] = enderecos_rede(args.porta) if args.rede else ([painel] if exposto else [])
    if args.rede:
        print("Aviso: o painel fica acessível por todas as interfaces e não tem login. "
              "Em campo, prefira --host <IP da rede da ESP>.", flush=True)
    with make_server(host, args.porta, app, threaded=True) as servidor:
        print(f"Painel: {painel}\nDeixe esta janela aberta. Para sair, pressione Ctrl+C.", flush=True)
        webbrowser.open(painel)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            # Encerra os ensaios das simulações em tempo real ainda em andamento.
            app.extensions["infiltro"].simulation_runner.cancel_all()


if __name__ == "__main__":
    main()
