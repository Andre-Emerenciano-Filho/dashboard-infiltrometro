"""Modelo imutável Measurement e identificadores do contrato v0 (A04)."""

import dataclasses
import math
from uuid import UUID, uuid4

import pytest

from infiltro.core.exceptions import ValidationError
from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id, parse_session_id
from infiltro.core.measurement import Measurement

ENSAIO = uuid4()


def medicao(**alteracoes):
    base = dict(infiltrometro_id="INF-01", ensaio_id=ENSAIO, sequencia=1, tempo_ms=0,
                pressao_ar_kpa=101.3, pressao_coluna_agua_kpa=2.5)
    return Measurement(**{**base, **alteracoes})


def test_medicao_valida_e_imutavel():
    m = medicao(gateway_id="ESP-01")
    assert (m.tempo_ms, m.pressao_ar_kpa, m.pressao_coluna_agua_kpa) == (0, 101.3, 2.5)
    with pytest.raises(dataclasses.FrozenInstanceError):
        m.sequencia = 2


def test_valores_preservados_sem_transformacao():
    for valor in (101.30000000000001, 1e-07, -0.0, 5e-324, 1.7976931348623157e308, -12.5):
        m = medicao(pressao_ar_kpa=valor, pressao_coluna_agua_kpa=valor)
        assert repr(m.pressao_ar_kpa) == repr(valor)
        assert m.to_reading()["pressao_coluna_agua_kpa"] is valor


def test_leitura_para_armazenamento_mantem_campos_do_csv_v0():
    leitura = medicao(nivel_mm_legado=12.0).to_reading()
    assert leitura == {"sequencia": 1, "tempo_ms": 0, "pressao_ar_kpa": 101.3,
                       "pressao_coluna_agua_kpa": 2.5, "nivel_mm": 12.0}
    assert medicao().to_reading()["nivel_mm"] is None


@pytest.mark.parametrize("alteracao", [
    {"infiltrometro_id": ""}, {"infiltrometro_id": "../x"}, {"infiltrometro_id": "A" * 33},
    {"infiltrometro_id": 1}, {"ensaio_id": "texto"}, {"gateway_id": "ESP 01"},
    {"sequencia": 0}, {"sequencia": True}, {"sequencia": 1.0},
    {"tempo_ms": -1}, {"tempo_ms": None}, {"tempo_ms": 1.5},
    {"pressao_ar_kpa": math.nan}, {"pressao_ar_kpa": math.inf}, {"pressao_coluna_agua_kpa": -math.inf},
    {"pressao_ar_kpa": 101}, {"pressao_ar_kpa": "101"}, {"pressao_ar_kpa": True},
    {"nivel_mm_legado": -1.0}, {"nivel_mm_legado": math.nan},
])
def test_invariantes_rejeitam_estrutura_invalida(alteracao):
    with pytest.raises(ValidationError):
        medicao(**alteracao)


def test_sem_limites_cientificos_arbitrarios():
    # Pressões negativas ou muito grandes são estruturalmente válidas (sem faixa física acordada).
    assert medicao(pressao_ar_kpa=-500.0, pressao_coluna_agua_kpa=1e12).pressao_ar_kpa == -500.0
    assert medicao(sequencia=2 ** 63, tempo_ms=2 ** 63).sequencia == 2 ** 63


def test_identificadores():
    assert is_valid_device_id("INF-01") and is_valid_device_id("a_b-9")
    assert not is_valid_device_id("_campanhas") and not is_valid_device_id("INF/01")
    assert not is_valid_device_id(None)
    assert is_valid_gateway_id("ESP-01") and not is_valid_gateway_id("")
    assert parse_session_id(str(ENSAIO)) == ENSAIO
    assert parse_session_id("abc") is None and parse_session_id(123) is None
    assert isinstance(parse_session_id(str(uuid4()).upper()), UUID)
