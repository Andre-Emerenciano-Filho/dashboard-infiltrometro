"""Modo ESP do simulador (D05, D07): mesmo caminho HTTP, falhas reproduzíveis e reconciliação."""

from threading import Thread

import pytest
from werkzeug.serving import make_server

import simulador
from armazenamento import COLUNAS, EnsaiosCSV
from infiltro.main import create_app
from infiltro.modules.gateway.esp_emulator import FAULTS, EspEmulator, FaultPlan, ledger_readings
from infiltro.modules.gateway.mock_gateway import MockGateway
from infiltro.modules.gateway.transport import GatewayTransportError, HttpTransport

CAMPOS = ("tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa")


@pytest.fixture
def servidor(tmp_path):
    dados = EnsaiosCSV(tmp_path / "dados")
    srv = make_server("127.0.0.1", 0, create_app(storage_provider=lambda: dados), threaded=True)
    Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()
    srv.server_close()


def rodar(servidor, tmp_path, falhas=(), leituras=30, dispositivos=("INF-01", "INF-02", "INF-03"), **opcoes):
    registro = tmp_path / "registro.jsonl"
    with HttpTransport(servidor) as transporte:
        ensaios = MockGateway("ESP-01", dispositivos, transporte).open_sessions()
        relatorio = EspEmulator("ESP-01", ensaios, transporte, plan=FaultPlan(frozenset(falhas), seed=3, rate=0.2),
                                seed=3, interval_s=0, ledger=registro, sleep=lambda _: None,
                                **opcoes).run(leituras)
        gravado = {}
        for ensaio in ensaios.values():
            resposta = transporte.get(f"/api/ensaios/{ensaio}/medicoes?limite=1000")
            for linha in resposta["medicoes"]:
                gravado[(ensaio, int(linha["sequencia"]))] = tuple(float(linha[c]) for c in CAMPOS)
    esperado = {(c["ensaio_id"], c["sequencia"]): tuple(float(c[k]) for k in CAMPOS)
                for c in ledger_readings(registro)}
    return relatorio, gravado, esperado


@pytest.mark.parametrize("falhas", [(), *[(f,) for f in FAULTS], FAULTS])
def test_toda_leitura_unica_e_gravada_uma_vez(servidor, tmp_path, falhas):
    relatorio, gravado, esperado = rodar(servidor, tmp_path, falhas)
    assert gravado == esperado and len(esperado) == relatorio.geradas == 90
    assert relatorio.gravadas + (relatorio.duplicadas if "perda_resposta" in falhas else 0) >= 90
    assert not relatorio.pendentes and not relatorio.recusadas
    assert set(relatorio.recusas) <= {400} and relatorio.recusas[400] == relatorio.invalidas_enviadas
    if "invalida" in falhas:
        assert relatorio.invalidas_enviadas > 0
    if "duplicada" in falhas or "perda_resposta" in falhas:
        assert relatorio.duplicadas > 0
    if "queda" in falhas or "perda_resposta" in falhas:
        assert relatorio.sem_confirmacao > 0


def test_mesma_semente_repete_valores_e_falhas(servidor, tmp_path):
    resultados = []
    for nome in ("a", "b"):
        (tmp_path / nome).mkdir()
        relatorio, gravado, esperado = rodar(servidor, tmp_path / nome, FAULTS, dispositivos=("INF-05", "INF-06"))
        resumo = relatorio.summary()
        # Os UUIDs mudam; comparam-se os valores por sequência.
        resultados.append((resumo, sorted((chave[1], *valores) for chave, valores in esperado.items())))
        with HttpTransport(servidor) as transporte:
            for ensaio in {chave[0] for chave in gravado}:
                transporte.post(f"/api/ensaios/{ensaio}/encerrar", {})
    assert resultados[0] == resultados[1]
    with pytest.raises(ValueError):
        FaultPlan(frozenset({"outra"}))


def test_queda_longa_nao_estoura_a_espera():
    class Fora:
        def post(self, *_):
            raise GatewayTransportError("fora do ar")

    relatorio = EspEmulator("ESP-01", {"INF-01": "x"}, Fora(), interval_s=0, max_attempts=2,
                            sleep=lambda _: None).run(1100)
    assert len(relatorio.pendentes) == 1100


def test_descoberta_ignora_ensaio_antigo_de_fora_da_coleta(servidor, tmp_path):
    with HttpTransport(servidor) as transporte:
        dados = EnsaiosCSV(tmp_path / "dados")  # ensaio de equipamento anterior às campanhas
        antigo = dados.criar(COLUNAS, infiltrometro="INF-09", origem="equipamento", gateway="ESP-01")
        novo = MockGateway("ESP-01", ["INF-01"], transporte).open_sessions()
        assert str(antigo) in {e["ensaio_id"] for e in transporte.get("/api/gateways/ESP-01")["ensaios_ativos"]}
        assert simulador.descobrir_ensaios(transporte, "ESP-01") == novo


def test_sem_servidor_as_leituras_ficam_pendentes_e_contadas():
    class Fora:
        def post(self, *_):
            raise GatewayTransportError("fora do ar")

    esperas = []
    relatorio = EspEmulator("ESP-01", {"INF-01": "x"}, Fora(), interval_s=0, max_attempts=4,
                            retry_delay_s=1, sleep=esperas.append).run(3)
    assert len(relatorio.pendentes) == 3 and relatorio.gravadas == 0
    assert esperas == [1, 2, 4, 1, 2, 4, 8]  # três rodadas e, ao fim, mais quatro tentativas


def test_ensaio_encerrado_isola_a_leitura_sem_redirecionar(servidor):
    with HttpTransport(servidor) as transporte:
        ensaios = MockGateway("ESP-01", ["INF-01"], transporte).open_sessions()
        transporte.post(f"/api/ensaios/{ensaios['INF-01']}/encerrar", {})
        MockGateway("ESP-01", ["INF-01"], transporte).open_sessions()  # coleta nova
        relatorio = EspEmulator("ESP-01", ensaios, transporte, interval_s=0, sleep=lambda _: None).run(2)
    assert relatorio.recusas == {409: 2} and len(relatorio.recusadas) == 2 and relatorio.gravadas == 0


def test_descoberta_recusa_coleta_de_equipamento(servidor):
    with HttpTransport(servidor) as transporte:
        with pytest.raises(ValueError, match="Não há coleta ativa"):
            simulador.descobrir_ensaios(transporte, "ESP-01")
        transporte.post("/api/ensaios", {"infiltrometro_id": "INF-01", "gateway_id": "ESP-01"})
        with pytest.raises(ValueError, match="equipamento"):
            simulador.descobrir_ensaios(transporte, "ESP-01")


def test_linha_de_comando_descobre_e_nao_encerra(servidor, tmp_path, monkeypatch, capsys):
    with HttpTransport(servidor) as transporte:
        ensaios = MockGateway("ESP-01", ["INF-02", "INF-03"], transporte).open_sessions()
        monkeypatch.setattr("sys.argv", ["simulador.py", "--url", servidor, "--emular-esp", "--descobrir",
                                         "--quantidade", "4", "--intervalo", "0", "--registro",
                                         str(tmp_path / "r.jsonl")])
        simulador.main()
        estado = transporte.get("/api/gateways/ESP-01")
    assert '"gravadas": 8' in capsys.readouterr().out
    assert {e["ensaio_id"] for e in estado["ensaios_ativos"]} == set(ensaios.values())
