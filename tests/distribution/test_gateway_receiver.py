"""Validação estrutural centralizada dos payloads v0 (A04)."""

from uuid import uuid4

import pytest

from infiltro.core.exceptions import ValidationError
from infiltro.core.measurement import Measurement
from infiltro.modules.distribution.gateway_receiver import GatewayReceiver, SessionRequest

ENSAIO = str(uuid4())
VALIDO = {"infiltrometro_id": "INF-01", "ensaio_id": ENSAIO, "sequencia": 3, "tempo_ms": 2000,
          "pressao_ar_kpa": 101.25, "pressao_coluna_agua_kpa": 0.5}


@pytest.fixture
def receptor():
    return GatewayReceiver()


def test_payload_valido_vira_measurement(receptor):
    m = receptor.receive(dict(VALIDO, gateway_id="ESP-01"))
    assert isinstance(m, Measurement)
    assert (m.infiltrometro_id, str(m.ensaio_id), m.sequencia, m.gateway_id) == ("INF-01", ENSAIO, 3, "ESP-01")
    assert m.nivel_mm_legado is None


def test_pressao_inteira_aceita_como_numero(receptor):
    # Comportamento v0 preservado: inteiro é aceito e gravado como float (101 -> 101.0).
    assert receptor.receive(dict(VALIDO, pressao_ar_kpa=101)).pressao_ar_kpa == 101.0


def test_nivel_mm_legado_ainda_aceito_no_v0(receptor):
    assert receptor.receive(dict(VALIDO, nivel_mm=10)).nivel_mm_legado == 10.0
    assert receptor.receive(dict(VALIDO, nivel_mm=None)).nivel_mm_legado is None


@pytest.mark.parametrize("payload", [
    None, [], "x", {},
    {k: v for k, v in VALIDO.items() if k != "tempo_ms"},
    dict(VALIDO, extra=1),
    dict(VALIDO, infiltrometro_id=""), dict(VALIDO, infiltrometro_id="../x"),
    dict(VALIDO, ensaio_id="abc"), dict(VALIDO, ensaio_id=123),
    dict(VALIDO, gateway_id="ESP 01"), dict(VALIDO, gateway_id=1),
    dict(VALIDO, sequencia=0), dict(VALIDO, sequencia=True), dict(VALIDO, sequencia="1"),
    dict(VALIDO, tempo_ms=-1), dict(VALIDO, tempo_ms=None), dict(VALIDO, tempo_ms=1.0),
    dict(VALIDO, pressao_ar_kpa="101"), dict(VALIDO, pressao_ar_kpa=float("nan")),
    dict(VALIDO, pressao_coluna_agua_kpa=float("inf")), dict(VALIDO, pressao_ar_kpa=10 ** 400),
    dict(VALIDO, pressao_ar_kpa=False), dict(VALIDO, nivel_mm=-1), dict(VALIDO, nivel_mm="1"),
])
def test_payload_invalido_rejeitado_com_mensagem(receptor, payload):
    with pytest.raises(ValidationError) as erro:
        receptor.receive(payload)
    assert str(erro.value)


def test_erro_traz_contexto_disponivel(receptor):
    with pytest.raises(ValidationError) as erro:
        receptor.receive(dict(VALIDO, tempo_ms=-1))
    assert erro.value.context == {"infiltrometro_id": "INF-01", "ensaio_id": ENSAIO, "sequencia": 3}


def test_pedido_de_ensaio(receptor):
    pedido = receptor.parse_session_request({"infiltrometro_id": "INF-05", "nome": "  Parcela  ",
                                             "gateway_id": "ESP-01"})
    assert pedido == SessionRequest("INF-05", "Parcela", "equipamento", "ESP-01")
    assert receptor.parse_session_request({"infiltrometro_id": "X", "origem": "simulado"}).origem == "simulado"


@pytest.mark.parametrize("payload", [
    None, {}, {"nome": "a"}, {"infiltrometro_id": "../x"}, {"infiltrometro_id": "X", "extra": 1},
    {"infiltrometro_id": "X", "nome": ""}, {"infiltrometro_id": "X", "nome": "a\nb"},
    {"infiltrometro_id": "X", "nome": "a" * 81}, {"infiltrometro_id": "X", "origem": "outro"},
    {"infiltrometro_id": "X", "gateway_id": ""},
])
def test_pedido_de_ensaio_invalido(receptor, payload):
    with pytest.raises(ValidationError):
        receptor.parse_session_request(payload)
