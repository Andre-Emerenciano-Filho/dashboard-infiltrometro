import app
import csv
from armazenamento import EnsaiosCSV


def test_simulacao_e_download(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "dados", EnsaiosCSV(tmp_path))
    cliente = app.app.test_client()
    assert cliente.post("/painel/simular", data={"quantidade": "0"}).status_code == 400
    assert not list(tmp_path.iterdir())
    for quantidade in (5, 10, 20):
        inicio = cliente.post("/painel/simular", data={"quantidade": quantidade})
        assert inicio.status_code == 303
        # C04: o início leva à coleta iniciada, mesmo com um só infiltrômetro.
        assert "/painel/campanhas/" in inicio.location
        pagina = cliente.get(inicio.location).text
        assert "Simulação de teste" in pagina and "SIMULADO" in pagina and "INF-01" in pagina
        campanha = inicio.location.rsplit("/", 1)[1]
        (ensaio,) = [e for e in app.dados.historico() if e["campanha_id"] == campanha]
        assert "Dados simulados" in cliente.get(f"/painel/{ensaio['id']}").text
        arquivo = cliente.get(f"/painel/{ensaio['id']}/csv")
        assert "attachment" in arquivo.headers["Content-Disposition"]
        linhas = list(csv.DictReader(arquivo.data.decode("utf-8-sig").splitlines(), delimiter=";"))
        assert len(linhas) == quantidade
        assert int(linhas[-1]["tempo_ms"]) == (quantidade - 1) * 1000
        assert linhas[-1]["nivel_mm"] == ""
        assert float(linhas[-1]["pressao_ar_kpa"]) == round(101.30 - (quantidade - 1) * 0.02, 3)
    assert len(list(tmp_path.glob("INF-01/*.csv"))) == 3


def test_painel_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "dados", EnsaiosCSV(tmp_path))
    cliente = app.app.test_client()
    assert "Iniciar ensaio" in cliente.get("/painel").text
    assert cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-02", "nome": " "}).status_code == 400
    inicio = cliente.post("/api/ensaios", json={"infiltrometro_id": "INF-02", "nome": "Parcela A"})
    assert inicio.status_code == 201
    identificador = inicio.json["ensaio_id"]
    assert "Baixar CSV" not in cliente.get(f"/painel/{identificador}").text
    assert cliente.get(f"/painel/{identificador}/csv").status_code == 409
    base = f"/api/ensaios/{identificador}"
    assert cliente.post("/api/medicoes", json={
        "infiltrometro_id": "INF-02", "ensaio_id": identificador, "sequencia": 1, "tempo_ms": 500,
        "pressao_ar_kpa": 101.25, "pressao_coluna_agua_kpa": 0.975, "nivel_mm": 99.5,
    }).status_code == 201
    pagina = cliente.get(f"/painel/{identificador}").text
    assert all(texto in pagina for texto in ["Parcela A", "Ensaio ativo", "INF-02", "99.5", "500", "101.25", "0.975"])
    assert "Dados simulados" not in pagina
    cliente.post(base + "/encerrar")
    monkeypatch.setattr(app, "dados", EnsaiosCSV(tmp_path))
    pagina = cliente.get(f"/painel/{identificador}").text
    assert "Ensaio encerrado" in pagina and "Parcela A" in pagina
    assert 'id="encerrar"' not in pagina
