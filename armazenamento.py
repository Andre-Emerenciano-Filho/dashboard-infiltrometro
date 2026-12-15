import csv
import json
import os
from datetime import datetime
from pathlib import Path
from threading import Lock
from uuid import UUID, uuid4

from infiltro.core.identifiers import DEVICE_ID_PATTERN, GATEWAY_ID_PATTERN
from infiltro.modules.devices import connection_status
from infiltro.modules.devices.device_manager import DeviceManager, UnknownDeviceError, UnknownGatewayError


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

# Hipótese reversível do estado online/offline, definida em
# infiltro/modules/devices/connection_status.py (nomes mantidos por compatibilidade).
FATOR_LIMITE = connection_status.FACTOR
LIMITE_MINIMO_S = connection_status.MINIMUM_S
LIMITE_PADRAO_S = connection_status.DEFAULT_S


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

    def criar(self, colunas, nome=None, linhas=(), infiltrometro=None, origem=None, gateway=None, campanha=None):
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
                    if campanha is not None:
                        meta["campanha_id"] = str(campanha)  # só nos ensaios novos (ADR-0003)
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
            "campanha_id": meta.get("campanha_id"),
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
            if caminho.parent.name.startswith("_"):
                continue  # _campanhas/ e outras pastas internas não são infiltrômetros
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

    def cauda(self, identificador, quantidade=6):
        """Últimas ``quantidade`` linhas do CSV do ensaio (leitura para o registro de equipamentos)."""
        with self._lock:
            return self._cauda(self._arquivo(identificador), quantidade)

    # Fachadas de compatibilidade (A06): o resumo de infiltrômetros e gateways mora em
    # infiltro.modules.devices.DeviceManager, que só lê este armazenamento.
    def infiltrometros(self, conhecidos=(), momento=None):
        """Resumo de cada infiltrômetro com ensaios ou conhecido, em ordem natural de ID."""
        return [d.to_summary() for d in DeviceManager(self, conhecidos).list_devices(momento)]

    def infiltrometro(self, infiltrometro, momento=None):
        try:
            device = DeviceManager(self).device(infiltrometro, momento)
        except UnknownDeviceError as erro:
            raise FileNotFoundError(infiltrometro) from erro
        return {**device.to_summary(), "lista_ensaios": list(device.sessions)}

    def gateways(self, conhecidos=(), momento=None):
        """Resumo de cada gateway (ESP que repassa as leituras dos infiltrômetros)."""
        return DeviceManager(self, known_gateways=conhecidos).list_gateways(momento)

    def gateway(self, gateway, conhecidos=(), momento=None):
        try:
            return DeviceManager(self, known_gateways=conhecidos).gateway(gateway, momento)
        except UnknownGatewayError as erro:
            raise FileNotFoundError(gateway) from erro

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
