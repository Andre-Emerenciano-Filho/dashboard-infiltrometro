"""Estado de comunicação: função pura sobre os horários de recebimento (hipótese reversível)."""

from datetime import datetime, timedelta, timezone

from infiltro.modules.devices.connection_status import DEFAULT_S, FACTOR, MINIMUM_S, compute

BASE = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def horarios(*segundos):
    return [BASE + timedelta(seconds=s) for s in segundos]


def test_sem_leituras_fica_offline_sem_limite():
    assert compute([], BASE) == {"online": False, "ultima_leitura": None, "segundos_desde": None, "limite_s": None}


def test_uma_leitura_usa_o_limite_padrao():
    estado = compute(horarios(0), BASE + timedelta(seconds=DEFAULT_S))
    assert estado["online"] and estado["limite_s"] == DEFAULT_S and estado["segundos_desde"] == DEFAULT_S
    assert not compute(horarios(0), BASE + timedelta(seconds=DEFAULT_S + 0.1))["online"]


def test_limite_acompanha_a_frequencia_com_piso():
    assert compute(horarios(0, 1, 2), BASE + timedelta(seconds=3))["limite_s"] == MINIMUM_S
    estado = compute(horarios(0, 20, 40), BASE + timedelta(seconds=40 + FACTOR * 20))
    assert estado["limite_s"] == FACTOR * 20 and estado["online"]


def test_relogio_anterior_a_ultima_leitura_nao_gera_tempo_negativo():
    estado = compute(horarios(0, 5), BASE)
    assert estado["segundos_desde"] == 0.0 and estado["online"]


def test_parametros_injetaveis():
    estado = compute(horarios(0, 1), BASE + timedelta(seconds=5), factor=1, minimum_s=2, default_s=99)
    assert estado["limite_s"] == 2 and not estado["online"]
