"""Pacote da aplicação de infiltrômetros (arquitetura modular, ADR-0001 e ADR-0012).

A montagem da aplicação Flask fica em :func:`infiltro.main.create_app`. Os módulos
da raiz (``app.py``, ``armazenamento.py``, ``simulador.py``, ``selecao.py``) seguem
como fachadas compatíveis durante a migração incremental.
"""
