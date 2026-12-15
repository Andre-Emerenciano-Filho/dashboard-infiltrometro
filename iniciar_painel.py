"""Inicia o servidor local antes de abrir o navegador padrão."""

import argparse
import socket
import webbrowser

import requests
from werkzeug.serving import make_server

from app import app
from infiltro.config import configure_logging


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


def main():
    parser = argparse.ArgumentParser(description="Abrir o painel de infiltrômetros.")
    parser.add_argument("--rede", action="store_true", help="Permitir acesso na rede local.")
    parser.add_argument("--porta", type=int, default=5000)
    args = parser.parse_args()
    configure_logging()
    if not 1 <= args.porta <= 65535:
        parser.error("Escolha uma porta entre 1 e 65535.")
    origem = f"http://127.0.0.1:{args.porta}"
    painel = origem + "/painel"
    try:
        status = requests.get(origem, timeout=1)
    except requests.ConnectionError:
        status = None
    if status is not None:
        if (status.ok and status.headers.get("Content-Type", "").startswith("application/json")
                and status.json().get("servico") == "Infiltrômetros"
                and requests.get(painel, timeout=2).ok):
            if args.rede and not status.json().get("rede"):
                raise SystemExit("Feche a janela do servidor local antes de iniciar no modo rede.")
            webbrowser.open(painel)
            return
        raise SystemExit(f"A porta {args.porta} está ocupada. Confira a janela do servidor anterior.")

    app.config["ENDERECOS_REDE"] = enderecos_rede(args.porta) if args.rede else []
    with make_server("0.0.0.0" if args.rede else "127.0.0.1", args.porta, app, threaded=True) as servidor:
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
