"""Seleção da quantidade de equipamentos do ensaio (match/case), no painel e no simulador."""

import csv
import subprocess
import sys
from pathlib import Path

import pytest

import app
from armazenamento import EnsaiosCSV
from selecao import SelecaoInvalida, intervalo_de_envio, selecionar_equipamentos
from simulador import INFILTROMETROS, leitura_simulada

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def dados(tmp_path, monkeypatch):
    storage = EnsaiosCSV(tmp_path)
    monkeypatch.setattr(app, "dados", storage)
    return storage


@pytest.fixture
def cliente(dados):
    return app.app.test_client()


def test_selecao_aceita_inteiro_texto_e_todos():
    ids = ("A", "B", "C")
    assert selecionar_equipamentos(1, ids) == ("A",)
    assert selecionar_equipamentos(3, ids) == ids
    assert selecionar_equipamentos(" 2 ", ids) == ("A", "B")
    assert selecionar_equipamentos("TODOS", ids) == ids


@pytest.mark.parametrize("invalido", [0, -1, 4, True, False, 2.0, "", None, "2.5", "dois", "²", [2]])
def test_selecao_recusa_fora_da_faixa_ou_de_outro_tipo(invalido):
    with pytest.raises(SelecaoInvalida):
        selecionar_equipamentos(invalido, ("A", "B", "C"))


def test_selecao_sem_equipamentos_e_modos_de_envio():
    with pytest.raises(SelecaoInvalida, match="Nenhum equipamento"):
        selecionar_equipamentos(1, ())
    assert intervalo_de_envio("agora") == intervalo_de_envio(None) == 0
    assert intervalo_de_envio("tempo-real") == 1
    with pytest.raises(SelecaoInvalida):
        intervalo_de_envio("rapido")


def test_formulario_lista_de_1_ao_total_de_unidades(cliente):
    pagina = cliente.get("/painel").text
    assert "Quantidade de equipamentos" in pagina
    seletor = pagina.split('name="equipamentos"', 1)[1].split("</select>", 1)[0]
    valores = [int(trecho.split('"', 1)[0]) for trecho in seletor.split('<option value="')[1:]]
    assert valores == list(range(1, len(INFILTROMETROS) + 1))
    assert f"({', '.join(INFILTROMETROS)})" in seletor  # a última opção mostra todos os IDs


@pytest.mark.parametrize("quantidade", range(1, len(INFILTROMETROS) + 1))
def test_painel_grava_um_csv_por_equipamento_escolhido(cliente, dados, quantidade):
    resposta = cliente.post("/painel/simular", data={"equipamentos": quantidade, "quantidade": 5})
    assert resposta.status_code == 303
    escolhidos = INFILTROMETROS[:quantidade]
    # Só as unidades escolhidas ganham ensaio; as demais ficam sem pasta.
    assert sorted(p.name for p in dados.pasta.iterdir() if p.is_dir()) == list(escolhidos)
    for infiltrometro in escolhidos:
        (arquivo,) = (dados.pasta / infiltrometro).glob("*.csv")
        with arquivo.open(encoding="utf-8-sig", newline="") as f:
            linhas = list(csv.DictReader(f, delimiter=";"))
        assert [int(r["sequencia"]) for r in linhas] == [1, 2, 3, 4, 5]
        assert [int(r["tempo_ms"]) for r in linhas] == [0, 1000, 2000, 3000, 4000]
        assert {r["nivel_mm"] for r in linhas} == {""}
        assert [float(r["pressao_ar_kpa"]) for r in linhas] == [
            leitura_simulada(infiltrometro, "", s, 0)["pressao_ar_kpa"] for s in range(1, 6)]
        meta = dados.consultar(arquivo.stem)
        assert meta["origem"] == "simulado" and f"{quantidade} equipamento" in meta["nome"]
    # C04: sempre a coleta efetivamente iniciada, com um ou N infiltrômetros.
    assert "/painel/campanhas/" in resposta.location and "SIMULADO" in cliente.get(resposta.location).text


@pytest.mark.parametrize("campos", [
    {"equipamentos": "0", "quantidade": "5"},
    {"equipamentos": str(len(INFILTROMETROS) + 1), "quantidade": "5"},
    {"equipamentos": "abc", "quantidade": "5"},
    {"equipamentos": "", "quantidade": "5"},
    {"equipamentos": "2", "quantidade": "7"},
    {"equipamentos": "2", "quantidade": "5", "envio": "turbo"},
])
def test_painel_recusa_escolha_invalida_sem_gravar(cliente, dados, campos):
    resposta = cliente.post("/painel/simular", data=campos)
    assert resposta.status_code == 400 and resposta.json["erro"]
    assert not list(dados.pasta.iterdir())


def test_tempo_real_continua_em_segundo_plano(cliente, dados):
    antes = set(app.simulacoes)
    resposta = cliente.post("/painel/simular", data={"equipamentos": "2", "quantidade": "5", "envio": "tempo-real"})
    assert resposta.status_code == 303  # responde antes de terminar o envio
    (tarefa,) = [t for t in app.simulacoes if t not in antes]  # as terminadas saem da lista
    tarefa.join(timeout=15)
    assert not tarefa.is_alive()
    for infiltrometro in INFILTROMETROS[:2]:
        resumo = dados.infiltrometro(infiltrometro)
        (ensaio,) = resumo["lista_ensaios"]
        assert ensaio["quantidade"] == 5 and ensaio["encerrado"]
    assert not (dados.pasta / INFILTROMETROS[2]).exists()


def test_simulador_de_linha_de_comando_valida_equipamentos():
    comando = [sys.executable, str(RAIZ / "simulador.py"), "--url", "http://127.0.0.1:9", "--quantidade", "1"]
    fora = subprocess.run(comando + ["--equipamentos", "9"], capture_output=True, text=True, cwd=RAIZ)
    assert fora.returncode == 2 and "Escolha de 1 a" in fora.stderr
    ambos = subprocess.run(comando + ["--equipamentos", "2", "--infiltrometros", "INF-01"],
                           capture_output=True, text=True, cwd=RAIZ)
    assert ambos.returncode == 2
