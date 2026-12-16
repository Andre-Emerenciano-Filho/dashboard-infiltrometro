"""Fachada de compatibilidade do armazenamento (ADR-0012).

A persistência mora em ``infiltro.modules.storage.CsvRepository`` (A08). Este módulo
mantém os nomes em português usados pelas rotas, pelos scripts e pelos testes.
"""

from datetime import datetime
from pathlib import Path

from infiltro.core.exceptions import ConflictError
from infiltro.core.identifiers import DEVICE_ID_PATTERN, GATEWAY_ID_PATTERN
from infiltro.modules.devices import connection_status
from infiltro.modules.devices.device_manager import DeviceManager, UnknownDeviceError, UnknownGatewayError
from infiltro.modules.storage.csv_repository import CsvRepository
from infiltro.modules.storage.schema import COLUMNS, CONTRACT, LEGACY_COLUMNS, READING_FIELDS


# Contrato provisório (v0). Formato, unidades e frequência definitivos serão
# alinhados com o firmware antes da coleta física.
CONTRATO = CONTRACT
CAMPOS_LEITURA = READING_FIELDS
COLUNAS = COLUMNS
# Ensaios criados antes do contrato v0 (um CSV por ensaio, sem infiltrômetro).
COLUNAS_LEGADO = LEGACY_COLUMNS
# Formatos de ID definidos no núcleo (fonte única desde a A04).
ID_INFILTROMETRO = DEVICE_ID_PATTERN
ID_GATEWAY = GATEWAY_ID_PATTERN  # mesmo formato de ID para a ESP que repassa as leituras
ORIGENS = ("simulado", "equipamento")

# Hipótese reversível do estado online/offline, definida em
# infiltro/modules/devices/connection_status.py (nomes mantidos por compatibilidade).
FATOR_LIMITE = connection_status.FACTOR
LIMITE_MINIMO_S = connection_status.MINIMUM_S
LIMITE_PADRAO_S = connection_status.DEFAULT_S

Conflito = ConflictError  # nome anterior à A07


def agora():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class EnsaiosCSV(CsvRepository):
    """``CsvRepository`` com os métodos em português e os resumos de equipamentos."""

    def __init__(self, pasta=Path(__file__).parent / "dados"):
        super().__init__(pasta, clock=lambda: agora())

    def criar(self, colunas, nome=None, linhas=(), infiltrometro=None, origem=None, gateway=None, campanha=None):
        return self.create(colunas, nome, linhas, infiltrometro, origem, gateway, campanha)

    def exportar(self, identificador):
        return self.raw_export(identificador)

    def consultar(self, identificador):
        return self.consult(identificador)

    def historico(self):
        return self.history()

    def cauda(self, identificador, quantidade=6):
        """Últimas ``quantidade`` linhas do CSV do ensaio (leitura para o registro de equipamentos)."""
        return self.tail(identificador, quantidade)

    def registrar(self, identificador, medicao):
        self.append_row(identificador, medicao)

    def ler(self, identificador):
        return self.read(identificador)

    def receber(self, identificador, infiltrometro, leitura, gateway=None):
        return self.receive(identificador, infiltrometro, leitura, gateway)

    def lacunas(self, identificador):
        return self.gaps(identificador)

    def encerrar(self, identificador):
        self.close(identificador)

    def _arquivo(self, identificador):
        return self.path(identificador)

    def _cauda(self, caminho, quantidade=6):
        return self.tail_of(caminho, quantidade)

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
