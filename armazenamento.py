import csv
import os
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import UUID, uuid4


COLUNAS = ("sequencia", "tempo_ms", "nivel_mm")


class Conflito(Exception):
    pass


class EnsaiosCSV:
    def __init__(self, pasta=Path(__file__).parent / "dados"):
        self.pasta = Path(pasta)
        self._lock = Lock()
        self._indices = {}

    def criar(self, colunas, nome=None, linhas=()):
        colunas = tuple(colunas)
        if not colunas or not all(isinstance(c, str) and c.strip() for c in colunas):
            raise ValueError("Informe nomes de colunas preenchidos.")
        if len(set(colunas)) != len(colunas):
            raise ValueError("Os nomes das colunas devem ser únicos.")
        self.pasta.mkdir(parents=True, exist_ok=True)
        identificador = uuid4()
        caminho = self._arquivo(identificador)
        with self._lock:
            arquivo = caminho.open("x", newline="", encoding="utf-8-sig")
            try:
                with arquivo:
                    escritor = csv.DictWriter(arquivo, colunas, delimiter=";")
                    escritor.writeheader()
                    escritor.writerows(linhas)
                if nome:
                    caminho.with_suffix(".nome").write_text(nome, encoding="utf-8")
            except Exception:
                caminho.unlink(missing_ok=True)
                caminho.with_suffix(".nome").unlink(missing_ok=True)
                raise
        return identificador

    def exportar(self, identificador):
        with self._lock:
            with self._arquivo(identificador).open("rb") as arquivo:
                arquivo.readline()
                if not arquivo.read(1):
                    raise Conflito("Este ensaio ainda não tem medições para exportar.")
                arquivo.seek(0)
                return arquivo.read()

    def consultar(self, identificador):
        with self._lock:
            caminho = self._arquivo(identificador)
            linhas = self.ler(identificador)
            return {**self._descricao(caminho), "linhas": linhas}

    def _descricao(self, caminho):
        nome = caminho.with_suffix(".nome")
        return {
            "id": caminho.stem,
            "nome": nome.read_text(encoding="utf-8") if nome.exists() else "Ensaio",
            "encerrado": caminho.with_suffix(".encerrado").exists(),
        }

    def historico(self):
        ensaios = []
        for caminho in self.pasta.glob("*.csv"):
            try:
                identificador = UUID(caminho.stem)
            except ValueError:
                continue
            if caminho.stem != str(identificador):
                continue
            with self._lock:
                if not caminho.is_file():
                    continue
                with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
                    quantidade = sum(1 for _ in csv.DictReader(arquivo, delimiter=";"))
                ensaios.append({
                    **self._descricao(caminho),
                    "quantidade": quantidade,
                    "gravacao": datetime.fromtimestamp(caminho.stat().st_mtime),
                })
        return sorted(ensaios, key=lambda item: item["gravacao"], reverse=True)

    def _arquivo(self, identificador):
        return self.pasta / f"{UUID(str(identificador))}.csv"

    def registrar(self, identificador, medicao):
        with self._arquivo(identificador).open("r+", newline="", encoding="utf-8-sig") as arquivo:
            colunas = next(csv.reader(arquivo, delimiter=";"))
            if set(medicao) != set(colunas):
                raise ValueError("Os campos da medição devem corresponder às colunas do ensaio.")
            arquivo.seek(0, 2)
            csv.DictWriter(arquivo, colunas, delimiter=";").writerow(medicao)

    def ler(self, identificador):
        with self._arquivo(identificador).open(newline="", encoding="utf-8-sig") as arquivo:
            return list(csv.DictReader(arquivo, delimiter=";"))

    def _indice(self, identificador):
        if identificador not in self._indices:
            with self._arquivo(identificador).open(newline="", encoding="utf-8-sig") as arquivo:
                leitor = csv.DictReader(arquivo, delimiter=";")
                if leitor.fieldnames != list(COLUNAS):
                    raise Conflito("CSV incompatível com a API de medições.")
                self._indices[identificador] = {
                    int(r["sequencia"]): (int(r["tempo_ms"]), float(r["nivel_mm"]))
                    for r in leitor
                }
        return self._indices[identificador]

    def receber(self, identificador, medicao):
        with self._lock:
            indice = self._indice(identificador)
            seq = medicao["sequencia"]
            valores = medicao["tempo_ms"], medicao["nivel_mm"]
            if seq in indice:
                if indice[seq] == valores:
                    return False
                raise Conflito("Sequência já utilizada com valores diferentes.")
            caminho = self._arquivo(identificador)
            if caminho.with_suffix(".encerrado").exists():
                raise Conflito("Ensaio encerrado.")
            with caminho.open("a", newline="", encoding="utf-8") as arquivo:
                csv.DictWriter(arquivo, COLUNAS, delimiter=";").writerow(medicao)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            indice[seq] = valores
            return True

    def encerrar(self, identificador):
        with self._lock:
            self._indice(identificador)
            self._arquivo(identificador).with_suffix(".encerrado").touch()
            self._indices.pop(identificador, None)
