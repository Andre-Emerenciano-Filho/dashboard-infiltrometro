"""O lançador não reabre em silêncio um servidor iniciado antes de uma atualização do código."""

import sys

import pytest

import iniciar_painel


class Resposta:
    ok = True
    headers = {"Content-Type": "application/json"}

    def __init__(self, corpo):
        self._corpo = corpo

    def json(self):
        return self._corpo


def abrir(monkeypatch, versao):
    status = {"servico": "Infiltrômetros", "status": "online", "rede": False, **versao}
    abertas = []
    monkeypatch.setattr(sys, "argv", ["iniciar_painel.py"])
    monkeypatch.setattr(iniciar_painel, "configure_logging", lambda **_: None)
    monkeypatch.setattr(iniciar_painel.requests, "get", lambda *_, **__: Resposta(status))
    monkeypatch.setattr(iniciar_painel.webbrowser, "open", abertas.append)
    iniciar_painel.main()
    return abertas


@pytest.mark.parametrize("versao", [{}, {"versao": "anterior"}])
def test_servidor_desatualizado_e_recusado_com_instrucao(monkeypatch, versao):
    with pytest.raises(SystemExit, match="versão anterior"):
        abrir(monkeypatch, versao)


def test_servidor_atual_e_reaproveitado(monkeypatch):
    atual = iniciar_painel.app.test_client().get("/").json["versao"]
    assert abrir(monkeypatch, {"versao": atual}) == ["http://127.0.0.1:5000/painel"]
