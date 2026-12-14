#!/usr/bin/env bash
# Cria o ambiente Python (.venv) e instala as dependências. Rode uma vez.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

PY=""
for candidato in python3.12 python3; do
    if command -v "$candidato" >/dev/null 2>&1; then PY="$candidato"; break; fi
done
if [ -z "$PY" ]; then
    echo "Python 3 não encontrado. No Ubuntu/Debian: sudo apt install python3 python3-venv" >&2
    exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    echo "É preciso Python 3.10 ou mais novo (encontrado: $("$PY" --version))." >&2
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    if ! "$PY" -m venv .venv; then
        echo "Falha ao criar o ambiente. No Ubuntu/Debian: sudo apt install python3-venv" >&2
        rm -rf .venv
        exit 1
    fi
fi
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt
echo "Pronto. Rode ./abrir-painel-rede.sh ou ./abrir-painel.sh"
