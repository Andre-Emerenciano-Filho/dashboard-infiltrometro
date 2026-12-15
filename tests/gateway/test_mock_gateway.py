"""MockGateway: uma única ESP simulada repassando N infiltrômetros (A05, ADR-0002).

Usa um transporte em memória determinístico; a integração com a API real fica
em ``test_gateway_integration.py``.
"""

import threading
from collections import Counter

import pytest

from infiltro.modules.gateway.mock_gateway import FaultScenario, MockGateway
from infiltro.modules.gateway.series import SyntheticSeries, default_device_ids
from infiltro.modules.gateway.transport import GatewayRejectedError, GatewayTransportError


class FakeTransport:
    """Imita a API v0: abre ensaios, deduplica por (ensaio, sequência) e encerra."""

    def __init__(self, failures=0):
        self.posts = []
        self.failures = failures  # quantas chamadas a /api/medicoes falham antes de responder
        self._seen = {}
        self._next = 0

    def post(self, path, body):
        self.posts.append((path, dict(body)))
        if path == "/api/ensaios":
            self._next += 1
            return {"ensaio_id": f"00000000-0000-4000-8000-{self._next:012d}"}
        if path == "/api/medicoes":
            if self.failures:
                self.failures -= 1
                raise GatewayTransportError("timeout simulado")
            chave = (body["ensaio_id"], body["sequencia"])
            if chave in self._seen:
                if self._seen[chave] != body:
                    raise GatewayRejectedError(409, {"erro": "conflito"})
                return {"resultado": "duplicada"}
            self._seen[chave] = dict(body)
            return {"resultado": "gravada"}
        return {"encerrado": True}

    def readings(self):
        return [b for p, b in self.posts if p == "/api/medicoes"]


def gateway(devices, transport, **kwargs):
    kwargs.setdefault("step_ms", 1000)
    kwargs.setdefault("sleep", lambda _s: None)
    kwargs.setdefault("retry_delay_s", 0)
    return MockGateway("ESP-01", devices, transport, **kwargs)


@pytest.mark.parametrize("n", [1, 2, 4, 5, 50])
def test_n_infiltrometros_intercalados_com_ids_proprios(n):
    devices = default_device_ids(n)
    transporte = FakeTransport()
    resultado = gateway(devices, transporte).run(3)
    assert len(set(devices)) == n and set(resultado.sessions) == set(devices)
    assert len(set(resultado.sessions.values())) == n
    leituras = transporte.readings()
    # Intercaladas: uma leitura de cada equipamento por rodada, na ordem dos IDs.
    assert [(b["infiltrometro_id"], b["sequencia"]) for b in leituras] == [
        (d, s) for s in range(1, 4) for d in devices]
    assert all(b["ensaio_id"] == resultado.sessions[b["infiltrometro_id"]] for b in leituras)
    assert all(b["gateway_id"] == "ESP-01" for b in leituras)
    fechados = [p for p, _ in transporte.posts if p.endswith("/encerrar")]
    assert sorted(fechados) == sorted(f"/api/ensaios/{e}/encerrar" for e in resultado.sessions.values())
    assert all(c == Counter(gravada=3) for c in resultado.results.values())


def test_ensaios_abertos_como_simulados_e_vinculados_ao_gateway():
    transporte = FakeTransport()
    gateway(["INF-01", "INF-07"], transporte).run(1, name="Teste")
    aberturas = [b for p, b in transporte.posts if p == "/api/ensaios"]
    assert aberturas == [
        {"infiltrometro_id": "INF-01", "gateway_id": "ESP-01", "origem": "simulado", "nome": "Teste"},
        {"infiltrometro_id": "INF-07", "gateway_id": "ESP-01", "origem": "simulado", "nome": "Teste"},
    ]


def test_payload_tem_so_tres_grandezas_e_metadados_sem_nivel():
    transporte = FakeTransport()
    gateway(["INF-01"], transporte).run(2)
    for corpo in transporte.readings():
        assert set(corpo) == {"infiltrometro_id", "ensaio_id", "gateway_id", "sequencia", "tempo_ms",
                              "pressao_ar_kpa", "pressao_coluna_agua_kpa"}


def test_tempo_por_passo_fixo_ou_pelo_relogio_controlado():
    transporte = FakeTransport()
    gateway(["INF-01"], transporte, step_ms=250).run(3)
    assert [b["tempo_ms"] for b in transporte.readings()] == [0, 250, 500]

    agora = [10.0]
    pausas = []

    def dormir(segundos):
        pausas.append(segundos)
        agora[0] += segundos

    transporte = FakeTransport()
    gateway(["INF-01", "INF-02"], transporte, step_ms=None, interval_s=2.0, clock=lambda: agora[0],
            sleep=dormir).run(3)
    assert [b["tempo_ms"] for b in transporte.readings()] == [0, 0, 2000, 2000, 4000, 4000]
    assert pausas == [2.0, 2.0]  # sem pausa depois da última rodada


def test_repetivel_com_a_mesma_semente_e_series_diferentes_por_equipamento():
    def valores(seed):
        transporte = FakeTransport()
        gateway(default_device_ids(6), transporte, reading_factory=SyntheticSeries(seed).reading).run(4)
        return [(b["infiltrometro_id"], b["sequencia"], b["pressao_ar_kpa"], b["pressao_coluna_agua_kpa"])
                for b in transporte.readings()]

    assert valores(7) == valores(7)
    assert valores(7) != valores(8)
    por_id = {}
    for i, _s, ar, agua in valores(7):
        por_id.setdefault(i, []).append((ar, agua))
    assert len({tuple(v) for v in por_id.values()}) == 6


def test_reenvio_identico_vira_duplicada_sem_nova_leitura():
    transporte = FakeTransport()
    cenario = FaultScenario(resent={"INF-02": frozenset({2})})
    resultado = gateway(["INF-01", "INF-02"], transporte, scenario=cenario).run(3)
    enviados = [(b["infiltrometro_id"], b["sequencia"]) for b in transporte.readings()]
    assert enviados.count(("INF-02", 2)) == 2
    assert resultado.results["INF-02"] == Counter(gravada=3, duplicada=1)
    assert resultado.results["INF-01"] == Counter(gravada=3)


def test_desconexao_perde_leituras_so_do_equipamento_afetado():
    transporte = FakeTransport()
    cenario = FaultScenario(dropped={"INF-01": frozenset({2, 3})})
    resultado = gateway(["INF-01", "INF-02"], transporte, scenario=cenario).run(4)
    enviados = [(b["infiltrometro_id"], b["sequencia"]) for b in transporte.readings()]
    assert [s for i, s in enviados if i == "INF-01"] == [1, 4]
    assert [s for i, s in enviados if i == "INF-02"] == [1, 2, 3, 4]
    assert resultado.results["INF-01"] == Counter(gravada=2, nao_enviada=2)


def test_atraso_entrega_fora_de_ordem_depois_da_rodada_seguinte():
    transporte = FakeTransport()
    cenario = FaultScenario(delayed={"INF-01": frozenset({1, 3})})
    resultado = gateway(["INF-01", "INF-02"], transporte, scenario=cenario).run(3)
    enviados = [(b["infiltrometro_id"], b["sequencia"]) for b in transporte.readings()]
    assert enviados == [("INF-02", 1), ("INF-01", 2), ("INF-02", 2), ("INF-01", 1),
                        ("INF-02", 3), ("INF-01", 3)]
    assert resultado.results["INF-01"] == Counter(gravada=3)


def test_falha_de_transporte_reenvia_a_mesma_leitura():
    transporte = FakeTransport(failures=2)
    resultado = gateway(["INF-01"], transporte).run(1)
    corpos = transporte.readings()
    assert len(corpos) == 3 and corpos[0] == corpos[1] == corpos[2]
    assert resultado.results["INF-01"] == Counter(gravada=1)


def test_falha_persistente_de_transporte_propaga_o_erro():
    transporte = FakeTransport(failures=10)
    with pytest.raises(GatewayTransportError):
        gateway(["INF-01"], transporte, max_attempts=3).run(1)
    assert len(transporte.readings()) == 3


def test_cancelamento_para_entre_rodadas_e_encerra_os_ensaios():
    transporte = FakeTransport()
    parar = threading.Event()

    def dormir(_s):
        parar.set()  # cancela durante a primeira pausa

    resultado = gateway(["INF-01", "INF-02"], transporte, interval_s=1.0, sleep=dormir).run(10, stop=parar)
    assert resultado.cancelled
    assert len(transporte.readings()) == 2
    assert sum(p.endswith("/encerrar") for p, _ in transporte.posts) == 2


@pytest.mark.parametrize("devices, gateway_id, extra", [
    ([], "ESP-01", {}),
    (["INF-01", "INF-01"], "ESP-01", {}),
    (["../x"], "ESP-01", {}),
    (["INF-01"], "x y", {}),
    (["INF-01"], "ESP-01", {"interval_s": -1}),
    (["INF-01"], "ESP-01", {"interval_s": float("nan")}),
    (["INF-01"], "ESP-01", {"max_attempts": 0}),
])
def test_configuracao_invalida_e_recusada(devices, gateway_id, extra):
    with pytest.raises(ValueError):
        MockGateway(gateway_id, devices, FakeTransport(), **extra)


def test_quantidade_de_leituras_invalida_e_recusada():
    with pytest.raises(ValueError):
        gateway(["INF-01"], FakeTransport()).run(0)
