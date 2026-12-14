#!/usr/bin/env bash
# Executa a suíte de testes automatizados.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
exec .venv/bin/python -m pytest -q "$@"
