"""Disponibilidade por ESP (C03): presença informada, ocupação e a mesma regra na página e no início."""

import pytest

from armazenamento import EnsaiosCSV
from infiltro.config import Settings
from infiltro.core.exceptions import ConflictError
from infiltro.main import create_app
from infiltro.modules.devices.availability import AvailabilityService, NoDiscovery
from infiltro.modules.devices.device_manager import UnknownGatewayError
from infiltro.modules.gateway.mock_inventory import DEFAULT_LAYOUT, MockInventory, parse_layout


def servico(layout=DEFAULT_LAYOUT, ocupados=()):
    return AvailabilityService(MockInventory(layout, clock=lambda: "2026-12-15T10:00:00-03:00"), lambda: ocupados)


def test_inventario_padrao_tem_cinco_disponiveis_e_um_offline():
    itens = servico().of("ESP-01")
    assert [(a.device_id, a.online) for a in itens] == [(f"INF-0{i}", i < 6) for i in range(1, 7)]
    assert itens[0].confirmed_at == "2026-12-15T10:00:00-03:00" and itens[5].confirmed_at is None
    assert itens[5].to_json() == {"infiltrometro_id": "INF-06", "presenca": "offline", "ocupado": False,
                                  "selecionavel": False, "motivo": "Sem comunicação com a ESP",
                                  "confirmado_em": None}


def test_ids_seguem_entre_esps_e_quantidades_sao_configuraveis():
    layout = parse_layout("ESP-01:5:1, ESP-02:3:0")
    assert layout == (("ESP-01", 5, 1), ("ESP-02", 3, 0))
    assert [a.device_id for a in servico(layout).of("ESP-02")] == ["INF-07", "INF-08", "INF-09"]
    assert [a.device_id for a in servico((("ESP-01", 12, 0),)).of("ESP-01")][-3:] == ["INF-10", "INF-11", "INF-12"]
    for texto in ("", "ESP-01:5", "ESP-01:a:1", "ESP-01:1:1,ESP-01:2:0", "../x:1:0", "ESP-01:-1:0"):
        with pytest.raises(ValueError):
            parse_layout(texto)


def test_ocupado_e_offline_ficam_bloqueados_com_motivo():
    itens = {a.device_id: a for a in servico(ocupados={"INF-02"}).of("ESP-01")}
    assert not itens["INF-02"].selectable and itens["INF-02"].reason == "Em outro ensaio ativo"
    assert not itens["INF-06"].selectable and itens["INF-01"].selectable


def test_validacao_do_inicio_usa_a_mesma_regra():
    disponibilidade = servico(parse_layout("ESP-01:5:1,ESP-02:3:0"), ocupados={"INF-03"})
    disponibilidade.ensure_selectable("ESP-01", ["INF-02", "INF-05"])
    with pytest.raises(ConflictError) as erro:
        disponibilidade.ensure_selectable("ESP-01", ["INF-03", "INF-06", "INF-07"])
    mensagem = str(erro.value)
    assert "INF-03: em outro ensaio ativo" in mensagem and "INF-06: sem comunicação" in mensagem
    assert "INF-07: não está ligado à ESP-01" in mensagem


def test_esps_elegiveis_e_zero_disponiveis():
    disponibilidade = servico(parse_layout("ESP-01:0:2,ESP-02:3:0"))
    assert disponibilidade.eligible_gateways() == ("ESP-02",)
    with pytest.raises(UnknownGatewayError):
        disponibilidade.of("ESP-77")


def test_real_sem_descoberta_nao_inventa_presenca():
    disponibilidade = AvailabilityService(NoDiscovery(["ESP-01"]), lambda: set())
    assert disponibilidade.of("ESP-01") is None and disponibilidade.eligible_gateways() == ()


def test_rota_de_disponibilidade(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    cliente = create_app(lambda: dados, Settings(simulated_inventory=parse_layout("ESP-01:5:1,ESP-02:3:0"))
                         ).test_client()
    cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"})  # ocupa INF-01
    simulado = cliente.get("/api/gateways/ESP-01/disponibilidade?origem=simulado").json
    assert simulado["descoberta"] and (simulado["disponiveis"], simulado["total"]) == (4, 6)
    assert simulado["infiltrometros"][0]["motivo"] == "Em outro ensaio ativo"
    real = cliente.get("/api/gateways/ESP-01/disponibilidade").json
    assert real == {"gateway_id": "ESP-01", "origem": "equipamento", "descoberta": False, "infiltrometros": [],
                    "disponiveis": 0, "total": 0}
    assert cliente.get("/api/gateways/ESP-02/disponibilidade?origem=simulado").json["total"] == 3
    assert cliente.get("/api/gateways/ESP-02/disponibilidade").status_code == 404  # não é uma ESP real configurada
    assert cliente.get("/api/gateways/ESP-01/disponibilidade?origem=xyz").status_code == 400
