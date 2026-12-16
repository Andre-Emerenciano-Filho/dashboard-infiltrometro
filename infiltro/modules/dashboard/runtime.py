"""Dependências da camada HTTP, registradas pela factory e lidas pelas rotas."""

import threading
import weakref
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Thread
from typing import Any

from flask import current_app

from infiltro.config import Settings
from infiltro.modules.devices.availability import AvailabilityService, NoDiscovery
from infiltro.modules.devices.device_manager import DeviceManager
from infiltro.modules.experiment.campaign_store import JsonCampaignStore
from infiltro.modules.experiment.experiment_manager import ExperimentManager
from infiltro.modules.experiment.session_store import CsvSessionStore
from infiltro.modules.export.csv_exporter import CsvExporter
from infiltro.modules.gateway.mock_inventory import MockInventory
from infiltro.modules.gateway.simulation_runner import SimulationRunner

# Um ExperimentManager (e um lock de ciclo de vida) por objeto de armazenamento.
_experimentos: "weakref.WeakKeyDictionary[Any, ExperimentManager]" = weakref.WeakKeyDictionary()
_experimentos_lock = threading.Lock()

EXTENSAO = "infiltro"


@dataclass
class Runtime:
    """Armazenamento (via provedor), configuração e simulações (``SimulationRunner``) de uma aplicação.

    O armazenamento é obtido a cada requisição por ``storage_provider`` para que a
    fachada ``app.py`` continue permitindo substituir ``app.dados`` (testes atuais).
    """

    storage_provider: Callable[[], Any]
    settings: Settings
    simulations: list[Thread] = field(default_factory=list)
    simulation_runner: SimulationRunner = field(init=False)
    inventory: MockInventory = field(init=False)

    def __post_init__(self) -> None:
        self.simulation_runner = SimulationRunner(self.simulations, self.settings.max_simulations)
        self.inventory = MockInventory(self.settings.simulated_inventory)

    @property
    def storage(self) -> Any:
        return self.storage_provider()

    @property
    def experiments(self) -> ExperimentManager:
        """Ciclo de vida de campanhas e ensaios do armazenamento atual (ADR-0003, ADR-0007)."""
        storage = self.storage
        with _experimentos_lock:
            gerente = _experimentos.get(storage)
            if gerente is None:
                gerente = ExperimentManager(CsvSessionStore(storage), JsonCampaignStore(storage.pasta))
                _experimentos[storage] = gerente
            return gerente

    @property
    def exporter(self) -> CsvExporter:
        return CsvExporter(self.storage)

    @property
    def devices(self) -> DeviceManager:
        """Registro de infiltrômetros e gateways sobre o armazenamento atual (ADR-0006)."""
        return self.devices_of(None)

    def availability(self, origin: str | None) -> AvailabilityService:
        """Presença e ocupação por ESP: inventário simulado ou, no real, sem descoberta ainda (C03)."""
        fonte = self.inventory if origin == "simulado" else NoDiscovery(self.settings.gateways)
        return AvailabilityService(fonte, self.experiments.busy_devices)

    def devices_of(self, origin: str | None) -> DeviceManager:
        """Registro de um ambiente. Os IDs configurados são do equipamento: a simulação lista só o que simulou."""
        conhecidos = () if origin == "simulado" else self.settings.devices
        return DeviceManager(self.storage, conhecidos, self.settings.gateways, origin=origin)


def runtime() -> Runtime:
    """Dependências da aplicação Flask ativa."""
    return current_app.extensions[EXTENSAO]
