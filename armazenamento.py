import csv
import json
import os
from datetime import datetime
from pathlib import Path
from statistics import median
from threading import Lock
from uuid import UUID, uuid4

from infiltro.core.identifiers import DEVICE_ID_PATTERN, GATEWAY_ID_PATTERN


# Contrato provisório (v0). Formato, unidades e frequência definitivos serão
# alinhados com o firmware antes da coleta física.
CONTRATO = "v0-provisorio"
CAMPOS_LEITURA = ("sequencia", "tempo_ms", "pressao_ar_kpa", "pressao_coluna_agua_kpa", "nivel_mm")
COLUNAS = ("recebido_em", "infiltrometro_id", "ensaio_id") + CAMPOS_LEITURA
# Ensaios criados antes do contrato v0 (um CSV por ensaio, sem infiltrômetro).
COLUNAS_LEGADO = ("sequencia", "tempo_ms", "nivel_mm")
# Formatos de ID definidos no núcleo (fonte única desde a A04).
ID_INFILTROMETRO = DEVICE_ID_PATTERN
ID_GATEWAY = GATEWAY_ID_PATTERN  # mesmo formato de ID para a ESP que repassa as leituras
ORIGENS = ("simulado", "equipamento")

# Hipótese reversível para o estado online/offline: o limite acompanha a
# frequência de envio. Usa FATOR_LIMITE vezes a mediana dos intervalos entre as
# últimas leituras, com piso em LIMITE_MINIMO_S. Sem intervalo conhecido (uma
# leitura só), usa LIMITE_PADRAO_S.
FATOR_LIMITE = 3
LIMITE_MINIMO_S = 10.0
LIMITE_PADRAO_S = 30.0


class Conflito(Exception):
    pass


def agora():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def _numero(texto):
    return float(texto) if texto != "" else None


class EnsaiosCSV:
    """Um CSV por infiltrômetro e ensaio: dados/<infiltrometro_id>/<ensaio_id>.csv.

    Ao lado do CSV (dados brutos) ficam <ensaio_id>.json (metadados) e o
    marcador <ensaio_id>.encerrado. Ensaios antigos, sem infiltrômetro,
    continuam em dados/<ensaio_id>.csv com o nome em <ensaio_id>.nome.
    """

    def __init__(self, pasta=Path(__file__).parent / "dados"):
        self.pasta = Path(pasta)
        self._lock = Lock()
        self._indices = {}
        self._caminhos = {}

    def criar(self, colunas, nome=None, linhas=(), infiltrometro=None, origem=None, gateway=None):
        colunas = tuple(colunas)
        if not colunas or not all(isinstance(c, str) and c.strip() for c in colunas):
            raise ValueError("Informe nomes de colunas preenchidos.")
        if len(set(colunas)) != len(colunas):
            raise ValueError("Os nomes das colunas devem ser únicos.")
        if infiltrometro is not None and not ID_INFILTROMETRO.fullmatch(infiltrometro):
            raise ValueError("ID de infiltrômetro inválido.")
        if gateway is not None and (not infiltrometro or not ID_GATEWAY.fullmatch(gateway)):
            raise ValueError("ID de gateway inválido ou sem infiltrômetro.")
        pasta = self.pasta / infiltrometro if infiltrometro else self.pasta
        pasta.mkdir(parents=True, exist_ok=True)
        identificador = uuid4()
        caminho = pasta / f"{identificador}.csv"
        with self._lock:
            arquivo = caminho.open("x", newline="", encoding="utf-8-sig")
            try:
                with arquivo:
                    escritor = csv.DictWriter(arquivo, colunas, delimiter=";")
                    escritor.writeheader()
                    escritor.writerows(linhas)
                if infiltrometro:
                    meta = {
                        "ensaio_id": str(identificador), "infiltrometro_id": infiltrometro,
                        "nome": nome, "origem": origem, "criado_em": agora(), "contrato": CONTRATO,
                        "gateway_id": gateway,
                    }
                    caminho.with_suffix(".json").write_text(
                        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                elif nome:
                    caminho.with_suffix(".nome").write_text(nome, encoding="utf-8")
            except Exception:
                for sufixo in (".csv", ".json", ".nome"):
                    caminho.with_suffix(sufixo).unlink(missing_ok=True)
                raise
            self._caminhos[identificador] = caminho
        return identificador

    def _arquivo(self, identificador):
        identificador = UUID(str(identificador))
        caminho = self._caminhos.get(identificador)
        if caminho is None or not caminho.exists():
            candidatos = [self.pasta / f"{identificador}.csv", *self.pasta.glob(f"*/{identificador}.csv")]
            caminho = next((c for c in candidatos if c.is_file()), None)
            if caminho is None:
                raise FileNotFoundError(identificador)
            self._caminhos[identificador] = caminho
        return caminho

    def _descricao(self, caminho):
        meta_arquivo, nome = caminho.with_suffix(".json"), caminho.with_suffix(".nome")
        meta = json.loads(meta_arquivo.read_text(encoding="utf-8")) if meta_arquivo.exists() else {}
        if not meta.get("nome") and nome.exists():
            meta["nome"] = nome.read_text(encoding="utf-8")
        return {
            "id": caminho.stem,
            "nome": meta.get("nome") or "Ensaio",
            "infiltrometro_id": meta.get("infiltrometro_id"),
            "origem": meta.get("origem"),
            "gateway_id": meta.get("gateway_id"),
            "encerrado": caminho.with_suffix(".encerrado").exists(),
        }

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
            return {**self._descricao(caminho), "linhas": self.ler(identificador)}

    def historico(self):
        ensaios = []
        for caminho in [*self.pasta.glob("*.csv"), *self.pasta.glob("*/*.csv")]:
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

    def _cauda(self, caminho, quantidade=6):
        """Últimas linhas do CSV, sem ler o arquivo inteiro."""
        with caminho.open("rb") as arquivo:
            cabecalho = arquivo.readline().decode("utf-8-sig").rstrip("\r\n")
            inicio_dados = arquivo.tell()
            tamanho = arquivo.seek(0, 2)
            bloco = min(tamanho - inicio_dados, 8192)
            arquivo.seek(tamanho - bloco)
            texto = arquivo.read().decode("utf-8", errors="replace")
        linhas = texto.splitlines()
        if bloco < tamanho - inicio_dados:
            linhas = linhas[1:]  # primeira linha do bloco pode estar cortada
        linhas = [linha for linha in linhas if linha.strip()][-quantidade:]
        return list(csv.DictReader(linhas, fieldnames=next(csv.reader([cabecalho], delimiter=";")),
                                   delimiter=";"))

    def infiltrometros(self, conhecidos=(), momento=None):
        """Resumo de cada infiltrômetro: ensaios, última leitura válida e estado online.

        Lista os IDs com pasta em dados/ e os IDs conhecidos (mesmo sem dados).
        """
        momento = momento or datetime.now().astimezone()
        ensaios = [e for e in self.historico() if e["infiltrometro_id"]]
        ids = {*conhecidos, *(e["infiltrometro_id"] for e in ensaios)}
        return [self._resumo(i, [e for e in ensaios if e["infiltrometro_id"] == i], momento)
                for i in sorted(ids)]

    def infiltrometro(self, infiltrometro, momento=None):
        if not ID_INFILTROMETRO.fullmatch(infiltrometro):
            raise FileNotFoundError(infiltrometro)
        momento = momento or datetime.now().astimezone()
        ensaios = [e for e in self.historico() if e["infiltrometro_id"] == infiltrometro]
        return {**self._resumo(infiltrometro, ensaios, momento), "lista_ensaios": ensaios}

    def _resumo(self, infiltrometro, ensaios, momento):
        resumo = {
            "infiltrometro_id": infiltrometro,
            "ensaios": len(ensaios), "simulado": any(e["origem"] == "simulado" for e in ensaios),
            "ensaio_ativo": next(({"id": e["id"], "nome": e["nome"]} for e in ensaios
                                  if not e["encerrado"]), None),
            # Gateway do ensaio mais recente: por onde as leituras desta unidade chegam.
            "gateway_id": next((e["gateway_id"] for e in ensaios), None),
        }
        # historico() já vem do CSV gravado mais recentemente para o mais antigo.
        return {**resumo, **self._estado(next((e for e in ensaios if e["quantidade"]), None), momento)}

    def _estado(self, recente, momento):
        """Online/offline pela última leitura válida do ensaio ``recente``."""
        resumo = {"online": False, "ultima_leitura": None, "segundos_desde": None,
                  "limite_s": None, "ultimo_nivel_mm": None}
        if recente is None:
            return resumo
        with self._lock:
            cauda = self._cauda(self._arquivo(recente["id"]))
        horarios = []
        for linha in cauda:
            try:
                horarios.append(datetime.fromisoformat(linha["recebido_em"]))
            except (KeyError, TypeError, ValueError):
                continue
        if not horarios:
            return resumo
        intervalos = [(b - a).total_seconds() for a, b in zip(horarios, horarios[1:])]
        limite = (max(LIMITE_MINIMO_S, FATOR_LIMITE * median(intervalos))
                  if intervalos else LIMITE_PADRAO_S)
        desde = max(0.0, (momento - horarios[-1]).total_seconds())
        resumo.update(online=desde <= limite, ultima_leitura=horarios[-1].isoformat(),
                      segundos_desde=round(desde, 1), limite_s=round(limite, 1),
                      ultimo_nivel_mm=_numero(cauda[-1].get("nivel_mm") or ""))
        return resumo

    def gateways(self, conhecidos=(), momento=None):
        """Resumo de cada gateway (ESP que repassa as leituras dos infiltrômetros).

        O gateway não grava CSV próprio: o estado dele sai dos ensaios vinculados
        a ele. Fica online se ao menos um infiltrômetro que ele repassa está
        online, isto é, se ele entregou uma leitura válida dentro do limite.
        """
        momento = momento or datetime.now().astimezone()
        ensaios = [e for e in self.historico() if e["infiltrometro_id"] and e["gateway_id"]]
        ids = {*conhecidos, *(e["gateway_id"] for e in ensaios)}
        return [self._resumo_gateway(g, [e for e in ensaios if e["gateway_id"] == g], momento)
                for g in sorted(ids)]

    def gateway(self, gateway, conhecidos=(), momento=None):
        if not ID_GATEWAY.fullmatch(gateway):
            raise FileNotFoundError(gateway)
        momento = momento or datetime.now().astimezone()
        ensaios = [e for e in self.historico() if e["infiltrometro_id"] and e["gateway_id"] == gateway]
        if not ensaios and gateway not in conhecidos:
            raise FileNotFoundError(gateway)
        return self._resumo_gateway(gateway, ensaios, momento)

    def _resumo_gateway(self, gateway, ensaios, momento):
        unidades = sorted({e["infiltrometro_id"] for e in ensaios})
        estados = {i: self._estado(next((e for e in ensaios if e["infiltrometro_id"] == i and e["quantidade"]),
                                        None), momento) for i in unidades}
        recebidas = [(s["ultima_leitura"], i) for i, s in estados.items() if s["ultima_leitura"]]
        ultima = max(recebidas, key=lambda par: datetime.fromisoformat(par[0]), default=(None, None))[0]
        ativos = {}
        for e in ensaios:  # do mais recente para o mais antigo: fica o ativo mais novo
            if not e["encerrado"]:
                ativos.setdefault(e["infiltrometro_id"], {"infiltrometro_id": e["infiltrometro_id"],
                                                          "ensaio_id": e["id"], "nome": e["nome"]})
        return {
            "gateway_id": gateway,
            "online": any(s["online"] for s in estados.values()),
            "ultima_leitura": ultima,
            "segundos_desde": (round(max(0.0, (momento - datetime.fromisoformat(ultima)).total_seconds()), 1)
                               if ultima else None),
            "infiltrometros": unidades,
            "infiltrometros_online": [i for i, s in estados.items() if s["online"]],
            "ensaios_ativos": [ativos[i] for i in sorted(ativos)],
            "simulado": any(e["origem"] == "simulado" for e in ensaios),
        }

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
                    raise Conflito("Este ensaio usa um formato de CSV anterior ao contrato atual.")
                self._indices[identificador] = {
                    int(r["sequencia"]): (int(r["tempo_ms"]), float(r["pressao_ar_kpa"]),
                                          float(r["pressao_coluna_agua_kpa"]), _numero(r["nivel_mm"]))
                    for r in leitor
                }
        return self._indices[identificador]

    def receber(self, identificador, infiltrometro, leitura, gateway=None):
        """Grava uma leitura já validada. Devolve um dicionário com o resultado.

        Só retorna depois de o sistema operacional confirmar a escrita em disco.
        Uma retransmissão idêntica não gera linha nova; a mesma sequência com
        outros valores é recusada. Se ``gateway`` vier, deve ser o mesmo
        vinculado ao ensaio quando ele foi iniciado.
        """
        identificador = UUID(str(identificador))
        with self._lock:
            caminho = self._arquivo(identificador)
            descricao = self._descricao(caminho)
            if descricao["infiltrometro_id"] != infiltrometro:
                raise Conflito(f"O ensaio {identificador} não pertence ao infiltrômetro {infiltrometro}.")
            if gateway is not None and descricao["gateway_id"] != gateway:
                raise Conflito(f"O ensaio {identificador} não está vinculado ao gateway {gateway}.")
            indice = self._indice(identificador)
            seq = leitura["sequencia"]
            valores = (leitura["tempo_ms"], leitura["pressao_ar_kpa"],
                       leitura["pressao_coluna_agua_kpa"], leitura["nivel_mm"])
            if seq in indice:
                if indice[seq] != valores:
                    raise Conflito("Sequência já utilizada com valores diferentes.")
                resultado = {"resultado": "duplicada", "recebido_em": None}
            else:
                if caminho.with_suffix(".encerrado").exists():
                    raise Conflito("Ensaio encerrado.")
                recebido_em = agora()
                linha = {**leitura, "recebido_em": recebido_em,
                         "infiltrometro_id": infiltrometro, "ensaio_id": str(identificador)}
                with caminho.open("a", newline="", encoding="utf-8") as arquivo:
                    csv.DictWriter(arquivo, COLUNAS, delimiter=";").writerow(linha)
                    arquivo.flush()
                    os.fsync(arquivo.fileno())
                indice[seq] = valores
                resultado = {"resultado": "gravada", "recebido_em": recebido_em}
            # Sequências únicas e positivas: o que falta até a maior é lacuna.
            resultado["sequencias_ausentes"] = max(indice) - len(indice)
            return resultado

    def lacunas(self, identificador):
        with self._lock:
            indice = self._indice(UUID(str(identificador)))
            return sorted(set(range(1, max(indice, default=0) + 1)) - set(indice))

    def encerrar(self, identificador):
        identificador = UUID(str(identificador))
        with self._lock:
            self._arquivo(identificador).with_suffix(".encerrado").touch()
            self._indices.pop(identificador, None)
