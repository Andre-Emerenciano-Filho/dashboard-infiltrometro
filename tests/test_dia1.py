import pytest

from app import app
from armazenamento import EnsaiosCSV


def test_servidor():
    resposta = app.test_client().get("/")
    assert resposta.status_code == 200
    assert resposta.json["status"] == "online"


def test_gravacao_incremental(tmp_path):
    dados = EnsaiosCSV(tmp_path)
    primeiro = dados.criar(["nível", "sensor"])
    segundo = dados.criar(["nível", "sensor"])
    linhas = [{"nível": str(n), "sensor": "água; A"} for n in (12, 11)]
    for linha in linhas:
        dados.registrar(primeiro, linha)
    with pytest.raises(ValueError):
        dados.registrar(primeiro, {"sensor": "B"})
    assert EnsaiosCSV(tmp_path).ler(primeiro) == linhas
    assert dados.ler(segundo) == []
