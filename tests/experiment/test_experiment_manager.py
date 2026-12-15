"""ExperimentManager: ciclo de vida de campanhas e ensaios com dependências controladas (A07)."""

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from infiltro.core.exceptions import ConflictError
from infiltro.modules.experiment.campaign_store import JsonCampaignStore
from infiltro.modules.experiment.experiment_manager import ExperimentManager
from infiltro.modules.experiment.models import Session


class FakeSessionStore:
    """Ensaios em memória; ``falhar_em`` simula falha de gravação na N-ésima criação."""

    def __init__(self, falhar_em=None):
        self.itens = {}
        self.falhar_em = falhar_em
        self.criados = 0

    def create(self, device_id, name, origin, gateway_id, campaign_id):
        self.criados += 1
        if self.falhar_em == self.criados:
            raise OSError("disco cheio simulado")
        sid = str(uuid.uuid4())
        self.itens[sid] = Session(sid, device_id, campaign_id, gateway_id, origin, name, False)
        return sid

    def close(self, session_id):
        s = self.itens[session_id]
        self.itens[session_id] = Session(s.session_id, s.device_id, s.campaign_id, s.gateway_id, s.origin,
                                         s.name, True)

    def sessions(self):
        return list(self.itens.values())


@pytest.fixture
def lojas(tmp_path):
    return FakeSessionStore(), JsonCampaignStore(tmp_path)


@pytest.fixture
def gerente(lojas):
    return ExperimentManager(*lojas)


@pytest.mark.parametrize("n", [1, 2, 5, 12])
def test_campanha_com_n_ensaios_associados_explicitamente(gerente, lojas, n):
    ids = [f"INF-{i:02d}" for i in range(1, n + 1)]
    campanha, ensaios = gerente.start_sessions(ids, name="Parcela A", origin="equipamento", gateway_id="ESP-01",
                                               created_by="painel")
    assert list(ensaios) == ids and len(set(ensaios.values())) == n
    assert {lojas[0].itens[e].campaign_id for e in ensaios.values()} == {campanha.campaign_id}
    assert campanha.active and campanha.gateway_id == "ESP-01" and campanha.created_by == "painel"
    assert gerente.active_campaign("ESP-01") == campanha
    assert lojas[1].get(campanha.campaign_id) == campanha  # persistida


def test_segundo_ensaio_ativo_do_mesmo_infiltrometro_e_recusado(gerente):
    _, primeiro = gerente.start_sessions(["INF-01"], name="a", origin="equipamento", gateway_id="ESP-01")
    with pytest.raises(ConflictError, match=primeiro["INF-01"]):
        gerente.start_sessions(["INF-01"], name="b", origin="equipamento", gateway_id="ESP-01")
    with pytest.raises(ConflictError):  # tudo ou nada: INF-02 não é criado
        gerente.start_sessions(["INF-02", "INF-01"], name="c", origin="equipamento", gateway_id="ESP-01")
    assert gerente.active_sessions("INF-02") == []
    gerente.close_session(primeiro["INF-01"])
    _, novo = gerente.start_sessions(["INF-01"], name="d", origin="equipamento", gateway_id="ESP-01")
    assert novo["INF-01"] != primeiro["INF-01"]


def test_abertura_concorrente_cria_exatamente_um_ensaio(gerente):
    def abrir(_):
        try:
            gerente.start_sessions(["INF-01"], name="x", origin="equipamento", gateway_id="ESP-01")
            return True
        except ConflictError:
            return False

    with ThreadPoolExecutor(8) as pool:
        resultados = list(pool.map(abrir, range(16)))
    assert resultados.count(True) == 1 and len(gerente.active_sessions("INF-01")) == 1


def test_mesmo_gateway_entra_na_campanha_ativa_e_origem_diferente_e_recusada(gerente):
    c1, _ = gerente.start_sessions(["INF-01"], name="api", origin="simulado", gateway_id="ESP-01",
                                   created_by="api_v0")
    c2, _ = gerente.start_sessions(["INF-02"], name="outro nome", origin="simulado", gateway_id="ESP-01",
                                   created_by="api_v0")
    assert c2.campaign_id == c1.campaign_id and c1.name == "api"
    with pytest.raises(ConflictError, match="simulad"):
        gerente.start_sessions(["INF-03"], name="real", origin="equipamento", gateway_id="ESP-01")
    c3, _ = gerente.start_sessions(["INF-03"], name="outra ESP", origin="equipamento", gateway_id="ESP-02")
    assert c3.campaign_id != c1.campaign_id


def test_sem_gateway_cada_abertura_cria_campanha_implicita(gerente):
    c1, _ = gerente.start_sessions(["INF-01"], name="a", origin="equipamento", gateway_id=None, created_by="api_v0")
    c2, _ = gerente.start_sessions(["INF-02"], name="b", origin="equipamento", gateway_id=None, created_by="api_v0")
    assert c1.campaign_id != c2.campaign_id and c1.created_by == "api_v0"


def test_ultimo_ensaio_encerrado_encerra_a_campanha_e_nova_coleta_nao_mistura(gerente, lojas):
    c1, ensaios = gerente.start_sessions(["INF-01", "INF-02"], name="a", origin="simulado", gateway_id="ESP-01")
    gerente.close_session(ensaios["INF-01"])
    assert gerente.active_campaign("ESP-01") == lojas[1].get(c1.campaign_id)  # ainda há INF-02 ativo
    gerente.close_session(ensaios["INF-02"])
    assert gerente.active_campaign("ESP-01") is None and lojas[1].get(c1.campaign_id).closed_at
    gerente.close_session(ensaios["INF-02"])  # idempotente
    c2, novos = gerente.start_sessions(["INF-01"], name="b", origin="simulado", gateway_id="ESP-01")
    assert c2.campaign_id != c1.campaign_id
    assert lojas[0].itens[novos["INF-01"]].campaign_id == c2.campaign_id


def test_encerrar_campanha_encerra_os_ativos_e_e_idempotente(gerente, lojas):
    campanha, ensaios = gerente.start_sessions(["INF-01", "INF-02", "INF-03"], name="a", origin="equipamento",
                                               gateway_id="ESP-01")
    gerente.close_session(ensaios["INF-02"])
    assert sorted(gerente.close_campaign(campanha.campaign_id)) == sorted([ensaios["INF-01"], ensaios["INF-03"]])
    assert all(s.closed for s in lojas[0].sessions())
    assert gerente.close_campaign(campanha.campaign_id) == []
    with pytest.raises(LookupError):
        gerente.close_campaign(str(uuid.uuid4()))


def test_encerrar_gateway_inclui_ensaios_antigos_sem_campanha(gerente, lojas):
    antigo = lojas[0].create("INF-09", "legado", "equipamento", "ESP-01", None)
    campanha, ensaios = gerente.start_sessions(["INF-01"], name="a", origin="equipamento", gateway_id="ESP-01")
    encerrados = gerente.close_gateway("ESP-01")
    assert sorted(encerrados) == sorted([antigo, ensaios["INF-01"]])
    assert gerente.active_campaign("ESP-01") is None and lojas[1].get(campanha.campaign_id).closed_at
    assert gerente.close_gateway("ESP-01") == []


def test_reinicio_recupera_campanha_e_ensaios_ativos(lojas):
    campanha, ensaios = ExperimentManager(*lojas).start_sessions(["INF-01"], name="a", origin="equipamento",
                                                                 gateway_id="ESP-01")
    depois = ExperimentManager(*lojas)  # novo processo sobre os mesmos dados
    assert depois.active_campaign("ESP-01") == campanha
    assert [s.session_id for s in depois.active_sessions("INF-01")] == [ensaios["INF-01"]]
    with pytest.raises(ConflictError):
        depois.start_sessions(["INF-01"], name="b", origin="equipamento", gateway_id="ESP-01")


def test_dois_ativos_herdados_bloqueiam_abertura_com_aviso(gerente, lojas, caplog):
    a = lojas[0].create("INF-01", "x", "equipamento", "ESP-01", None)
    b = lojas[0].create("INF-01", "y", "equipamento", "ESP-01", None)
    with caplog.at_level(logging.WARNING), pytest.raises(ConflictError) as erro:
        gerente.start_sessions(["INF-01"], name="z", origin="equipamento", gateway_id="ESP-01")
    assert a in str(erro.value) and b in str(erro.value)
    assert "INF-01" in caplog.text and "ativos" in caplog.text
    assert not lojas[0].itens[a].closed and not lojas[0].itens[b].closed  # nada é encerrado sozinho


def test_encerramento_concorrente_com_abertura_nao_deixa_ensaio_orfao(gerente, lojas):
    campanha, _ = gerente.start_sessions(["INF-00"], name="a", origin="equipamento", gateway_id="ESP-01")
    barreira = threading.Barrier(2)

    def abrir():
        barreira.wait()
        for i in range(1, 30):
            try:
                gerente.start_sessions([f"INF-{i:02d}"], name="a", origin="equipamento", gateway_id="ESP-01")
            except ConflictError:
                pass

    def fechar():
        barreira.wait()
        gerente.close_campaign(campanha.campaign_id)

    threads = [threading.Thread(target=abrir), threading.Thread(target=fechar)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    fechada = lojas[1].get(campanha.campaign_id)
    assert fechada.closed_at
    # Nenhum ensaio ativo ficou numa campanha encerrada.
    assert not [s for s in lojas[0].sessions() if s.campaign_id == campanha.campaign_id and not s.closed]


def test_falha_ao_criar_ensaio_nao_deixa_campanha_vazia_ativa(tmp_path):
    sessoes = FakeSessionStore(falhar_em=1)
    campanhas = JsonCampaignStore(tmp_path)
    gerente = ExperimentManager(sessoes, campanhas)
    with pytest.raises(OSError):
        gerente.start_sessions(["INF-01"], name="a", origin="equipamento", gateway_id="ESP-01")
    assert gerente.active_campaign("ESP-01") is None


@pytest.mark.parametrize("kwargs", [
    {"device_ids": []},
    {"device_ids": ["INF-01", "INF-01"]},
    {"device_ids": ["../x"]},
    {"device_ids": ["INF-01"], "origin": "real"},
    {"device_ids": ["INF-01"], "gateway_id": "x y"},
    {"device_ids": ["INF-01"], "created_by": "outro"},
])
def test_pedidos_invalidos(gerente, kwargs):
    base = {"name": "a", "origin": "equipamento", "gateway_id": "ESP-01", "created_by": "painel"}
    with pytest.raises(ValueError):
        gerente.start_sessions(**{**base, **kwargs})
