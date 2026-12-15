"""DeviceManager: identificação, registro automático e estado por infiltrômetro (A06, ADR-0006)."""

import logging
from datetime import datetime, timedelta

import pytest

import armazenamento
from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.core.exceptions import ValidationError
from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import DeviceManager, UnknownDeviceError, parse_device_ids
from infiltro.modules.gateway.series import SyntheticSeries, default_device_ids


@pytest.fixture
def dados(tmp_path):
    return EnsaiosCSV(tmp_path)


def enviar(dados, infiltrometro, ensaio, seq, gateway="ESP-01"):
    corpo = SyntheticSeries().reading(infiltrometro, ensaio, seq, (seq - 1) * 1000, None)
    leitura = {k: corpo[k] for k in ("sequencia", "tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")}
    dados.receber(ensaio, infiltrometro, leitura | {"nivel_mm": None}, gateway)


def abrir(dados, infiltrometro, gateway="ESP-01", leituras=2, origem="simulado"):
    ensaio = dados.criar(COLUNAS, f"Ensaio {infiltrometro}", infiltrometro=infiltrometro, origem=origem,
                         gateway=gateway)
    for seq in range(1, leituras + 1):
        enviar(dados, infiltrometro, ensaio, seq, gateway)
    return str(ensaio)


def test_ordenacao_natural():
    ids = ["INF-10", "INF-2", "INF-1", "A", "INF-100", "inf-3"]
    assert sorted(ids, key=natural_key) == ["A", "INF-1", "INF-2", "inf-3", "INF-10", "INF-100"]


@pytest.mark.parametrize("n", [1, 2, 4, 5, 50])
def test_n_dinamico_sem_limite_e_sem_mistura(dados, n):
    ids = default_device_ids(n)
    ensaios = {i: abrir(dados, i) for i in ids}
    devices = DeviceManager(dados).list_devices()
    assert [d.device_id for d in devices] == list(ids)
    for device in devices:
        assert [s["id"] for s in device.sessions] == [ensaios[device.device_id]]
        assert device.gateway_id == "ESP-01" and device.simulated and device.status["online"]


def test_conhecidos_aparecem_sem_dados_e_registro_automatico_ao_abrir_ensaio(dados):
    gerente = DeviceManager(dados, known_devices=("INF-01", "INF-02"))
    assert [d.device_id for d in gerente.list_devices()] == ["INF-01", "INF-02"]
    novo = gerente.device("SOLO_A9")
    assert not gerente.is_registered(novo) and novo.sessions == ()
    abrir(dados, "SOLO_A9", leituras=0)
    assert gerente.is_registered(gerente.device("SOLO_A9"))
    assert [d.device_id for d in gerente.list_devices()] == ["INF-01", "INF-02", "SOLO_A9"]


@pytest.mark.parametrize("invalido", ["", "../INF-01", "INF 01", "x" * 33, None, 5])
def test_id_invalido_e_recusado_sem_criar_pasta(dados, invalido):
    with pytest.raises(UnknownDeviceError):
        DeviceManager(dados).device(invalido)
    assert not any(dados.pasta.iterdir())


def test_ids_de_gateway_e_de_infiltrometro_sao_independentes(dados):
    abrir(dados, "INF-01", gateway="ESP-01")
    abrir(dados, "ESP-01", gateway="ESP-02")  # um infiltrômetro pode ter o mesmo texto de um gateway
    gerente = DeviceManager(dados, known_gateways=("ESP-01",))
    assert [d.device_id for d in gerente.list_devices()] == ["ESP-01", "INF-01"]
    gateways = {g["gateway_id"]: g for g in gerente.list_gateways()}
    assert gateways["ESP-01"]["infiltrometros"] == ["INF-01"]
    assert gateways["ESP-02"]["infiltrometros"] == ["ESP-01"]


def test_queda_de_um_equipamento_nao_afeta_os_outros(dados, monkeypatch):
    inicio = datetime(2026, 12, 15, 12, 0).astimezone()
    relogio = [inicio]
    monkeypatch.setattr(armazenamento, "agora", lambda: relogio[0].isoformat(timespec="milliseconds"))
    caiu = abrir(dados, "INF-01", leituras=0)
    segue = abrir(dados, "INF-02", leituras=0)
    for seq in range(1, 7):  # leituras a cada 10 s; INF-01 para depois da segunda
        relogio[0] = inicio + timedelta(seconds=10 * (seq - 1))
        enviar(dados, "INF-02", segue, seq)
        if seq <= 2:
            enviar(dados, "INF-01", caiu, seq)
    estados = {d.device_id: d.status["online"] for d in DeviceManager(dados).list_devices(now=relogio[0])}
    assert estados == {"INF-01": False, "INF-02": True}


def test_falha_de_leitura_fica_isolada_no_equipamento_e_no_log(dados, caplog):
    abrir(dados, "INF-01")
    quebrado = abrir(dados, "INF-02")
    (dados.pasta / "INF-02" / f"{quebrado}.csv").write_bytes(b"\xef\xbb\xbfrecebido_em;x\r\nnao-e-data;1\r\n")
    with caplog.at_level(logging.WARNING):
        devices = {d.device_id: d for d in DeviceManager(dados).list_devices()}
    assert devices["INF-01"].status["online"]
    assert not devices["INF-02"].status["online"] and devices["INF-02"].status["diagnostico"]
    assert "diagnostico" not in devices["INF-01"].status


def test_arquivo_ilegivel_nao_derruba_a_lista(dados, caplog, monkeypatch):
    abrir(dados, "INF-01")
    falho = abrir(dados, "INF-02")
    original = dados.cauda

    def cauda(ensaio, quantidade=6):
        if str(ensaio) == falho:
            raise OSError("disco simulado")
        return original(ensaio, quantidade)

    monkeypatch.setattr(dados, "cauda", cauda)
    with caplog.at_level(logging.WARNING):
        devices = {d.device_id: d for d in DeviceManager(dados).list_devices()}
    assert devices["INF-01"].status["online"] and not devices["INF-02"].status["online"]
    assert "INF-02" in caplog.text and falho in caplog.text


def test_resumo_preserva_o_formato_da_api_v0(dados):
    ensaio = abrir(dados, "INF-01")
    resumo = DeviceManager(dados).device("INF-01").to_summary()
    assert set(resumo) >= {"infiltrometro_id", "ensaios", "simulado", "ensaio_ativo", "gateway_id", "online",
                           "ultima_leitura", "segundos_desde", "limite_s", "ultimo_nivel_mm"}
    assert resumo["ensaio_ativo"] == {"id": ensaio, "nome": "Ensaio INF-01"}
    assert resumo["ultimo_nivel_mm"] is None


@pytest.mark.parametrize("texto, esperado", [
    ("INF-05", ("INF-05",)),
    ("INF-05, INF-10  SOLO_1", ("INF-05", "INF-10", "SOLO_1")),
    ("INF-05,INF-05", ("INF-05",)),
    ("", ()),
    (None, ()),
])
def test_ids_informados_no_formulario(texto, esperado):
    assert parse_device_ids(texto) == esperado


@pytest.mark.parametrize("texto", ["../x", "INF-01, ok;mal", "x" * 33])
def test_ids_informados_invalidos(texto):
    with pytest.raises(ValidationError):
        parse_device_ids(texto)
