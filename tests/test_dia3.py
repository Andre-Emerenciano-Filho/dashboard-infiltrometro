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
        assert "Simulação de teste" in cliente.get(inicio.location).text
        arquivo = cliente.get(inicio.location + "/csv")
        assert "attachment" in arquivo.headers["Content-Disposition"]
        linhas = list(csv.DictReader(arquivo.data.decode("utf-8-sig").splitlines(), delimiter=";"))
        assert len(linhas) == quantidade
        assert int(linhas[-1]["tempo_ms"]) == (quantidade - 1) * 1000
        assert float(linhas[-1]["nivel_mm"]) == 100 - (quantidade - 1) * 0.5
    assert len(list(tmp_path.glob("*.csv"))) == 3


def test_painel_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "dados", EnsaiosCSV(tmp_path))
    cliente = app.app.test_client()
    assert "Iniciar ensaio" in cliente.get("/painel").text
    assert cliente.post("/api/ensaios", json={"nome": " "}).status_code == 400
    inicio = cliente.post("/api/ensaios", json={"nome": "Parcela A"})
    assert inicio.status_code == 201
    identificador = inicio.json["ensaio_id"]
    assert "Baixar CSV" not in cliente.get(f"/painel/{identificador}").text
    assert cliente.get(f"/painel/{identificador}/csv").status_code == 409
    base = f"/api/ensaios/{identificador}"
    assert cliente.post(base + "/medicoes", json={
        "sequencia": 1, "tempo_ms": 500, "nivel_mm": 99.5,
    }).status_code == 201
    pagina = cliente.get(f"/painel/{identificador}").text
    assert all(texto in pagina for texto in ["Parcela A", "Ensaio ativo", "99.5", "500"])
    cliente.post(base + "/encerrar")
    monkeypatch.setattr(app, "dados", EnsaiosCSV(tmp_path))
    pagina = cliente.get(f"/painel/{identificador}").text
    assert "Ensaio encerrado" in pagina and "Parcela A" in pagina
    assert 'id="encerrar"' not in pagina
