#!/usr/bin/env bash
# Abre o painel acessível por outros computadores da mesma rede.
exec "$(dirname "$(readlink -f "$0")")/abrir-painel.sh" --rede "$@"
