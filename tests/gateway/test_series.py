"""Séries sintéticas do mock: determinísticas, sem nível e válidas no contrato v0."""

import pytest

from infiltro.core.identifiers import is_valid_device_id
from infiltro.modules.distribution.gateway_receiver import GatewayReceiver
from infiltro.modules.gateway.series import SyntheticSeries, default_device_ids
from simulador import leitura_simulada

ENSAIO = "00000000-0000-4000-8000-000000000001"


@pytest.mark.parametrize("n", [1, 2, 4, 5, 12, 120])
def test_ids_padrao_sao_validos_distintos_e_ordenados(n):
    ids = default_device_ids(n)
    assert len(ids) == len(set(ids)) == n and all(map(is_valid_device_id, ids))
    assert ids[0] == "INF-01" and ids == tuple(sorted(ids, key=lambda i: int(i[4:])))


def test_quantidade_de_ids_invalida():
    for n in (0, -1):
        with pytest.raises(ValueError):
            default_device_ids(n)


def test_leitura_valida_no_contrato_v0_e_sem_nivel():
    leitura = SyntheticSeries().reading("INF-09", ENSAIO, 3, 2000, "ESP-01")
    assert "nivel_mm" not in leitura
    medicao = GatewayReceiver().receive(leitura)
    assert medicao.infiltrometro_id == "INF-09" and medicao.nivel_mm_legado is None


def test_unidades_conhecidas_mantem_as_pressoes_do_simulador_anterior():
    nova = SyntheticSeries(seed=99).reading("INF-02", ENSAIO, 4, 0, None)
    antiga = leitura_simulada("INF-02", ENSAIO, 4, 0)
    assert (nova["pressao_ar_kpa"], nova["pressao_coluna_agua_kpa"]) == (
        antiga["pressao_ar_kpa"], antiga["pressao_coluna_agua_kpa"])
    assert "gateway_id" not in nova


def test_semente_controla_unidades_geradas():
    a, b = SyntheticSeries(1), SyntheticSeries(2)
    assert a.reading("INF-05", ENSAIO, 1, 0, None) == SyntheticSeries(1).reading("INF-05", ENSAIO, 1, 0, None)
    assert a.reading("INF-05", ENSAIO, 1, 0, None) != b.reading("INF-05", ENSAIO, 1, 0, None)
