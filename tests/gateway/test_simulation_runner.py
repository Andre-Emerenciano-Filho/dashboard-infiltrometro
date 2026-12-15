"""SimulationRunner: simulações em segundo plano com limite e cancelamento (ADR-0002)."""

import logging
import threading

import pytest

from infiltro.modules.gateway.simulation_runner import SimulationLimitError, SimulationRunner


def esperar_cancelamento(iniciou):
    def trabalho(parar):
        iniciou.set()
        parar.wait(10)
    return trabalho


def test_limite_de_simulacoes_simultaneas_e_cancelamento():
    threads = []
    runner = SimulationRunner(threads, max_active=2)
    sinais = [threading.Event(), threading.Event()]
    for sinal in sinais:
        runner.start("teste", esperar_cancelamento(sinal))
    assert all(s.wait(2) for s in sinais) and runner.active() == 2 and len(threads) == 2
    with pytest.raises(SimulationLimitError):
        runner.start("excesso", esperar_cancelamento(threading.Event()))
    assert runner.cancel_all(timeout=2) and runner.active() == 0
    # Depois do cancelamento, novas simulações voltam a ser aceitas.
    fim = threading.Event()
    runner.start("nova", lambda parar: fim.set()).join(2)
    assert fim.is_set()


def test_falha_na_simulacao_vai_para_o_log(caplog):
    runner = SimulationRunner([], max_active=1)

    def falha(_parar):
        raise RuntimeError("quebrou")

    with caplog.at_level(logging.ERROR):
        runner.start("ESP-01", falha).join(2)
    assert "ESP-01" in caplog.text and "quebrou" in caplog.text
    assert runner.active() == 0


def test_limite_invalido():
    with pytest.raises(ValueError):
        SimulationRunner([], max_active=0)
