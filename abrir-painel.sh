#!/usr/bin/env bash
# Abre o painel só neste computador (porta 5000). Argumentos extras são repassados,
# por exemplo: ./abrir-painel.sh --porta 5050
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
if [ ! -x .venv/bin/python ]; then
    echo "Rode ./preparar.sh nesta pasta antes de abrir o painel." >&2
    exit 1
fi
exec .venv/bin/python iniciar_painel.py "$@"
