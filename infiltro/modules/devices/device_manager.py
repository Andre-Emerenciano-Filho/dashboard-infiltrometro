"""Registro e consulta dos infiltrômetros e gateways (ADR-0006).

O registro é automático: um infiltrômetro existe quando há ensaio aberto para ele,
ou quando está na configuração (``Settings.devices``). Não há arquivo de cadastro;
a fonte de verdade são os metadados dos ensaios. Este módulo só lê o armazenamento.
"""

import csv
import logging
import math
import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any, Protocol

from infiltro.core.exceptions import InfiltroError, ValidationError
from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id
from infiltro.modules.devices import connection_status
from infiltro.modules.devices.device import Device, natural_key

logger = logging.getLogger(__name__)

_SEPARADORES = re.compile(r"[\s,]+")


class UnknownDeviceError(InfiltroError):
    """ID de infiltrômetro inválido ou sem registro."""


class UnknownGatewayError(InfiltroError):
    """ID de gateway inválido ou sem registro."""


class SessionRepository(Protocol):
    """Leitura de que o registro precisa: metadados dos ensaios e últimas linhas de um ensaio."""

    def historico(self) -> list[dict[str, Any]]: ...

    def cauda(self, session_id: str, quantidade: int = 6) -> list[dict[str, str]]: ...


def parse_device_ids(text: str | None) -> tuple[str, ...]:
    """IDs informados num campo de texto, separados por vírgula ou espaço, sem repetição."""
    partes = [p for p in _SEPARADORES.split(text or "") if p]
    invalidos = [p for p in partes if not is_valid_device_id(p)]
    if invalidos:
        raise ValidationError("IDs de infiltrômetro inválidos: " + ", ".join(invalidos[:5])
                              + ". Use de 1 a 32 letras, números, - ou _, separados por vírgula ou espaço.")
    return tuple(dict.fromkeys(partes))


class DeviceManager:
    """Lista e descreve infiltrômetros e gateways, isolando o estado de cada um."""

    def __init__(self, repository: SessionRepository, known_devices: Iterable[str] = (),
                 known_gateways: Iterable[str] = (), tail_size: int = 6, origin: str | None = None):
        """Com ``origin``, só os ensaios dessa origem contam (ambientes real e simulado, B02)."""
        self._repo = repository
        self._known_devices = tuple(d for d in known_devices if is_valid_device_id(d))
        self._known_gateways = tuple(g for g in known_gateways if is_valid_gateway_id(g))
        self._tail_size = tail_size
        self._origin = origin

    def _sessions(self) -> list[dict[str, Any]]:
        return [s for s in self._repo.historico()
                if s["infiltrometro_id"] and (self._origin is None or s["origem"] == self._origin)]

    def device(self, device_id: Any, now: datetime | None = None) -> Device:
        """Infiltrômetro com qualquer ID válido (vazio se ainda não tem ensaios)."""
        if not is_valid_device_id(device_id):
            raise UnknownDeviceError(f"ID de infiltrômetro inválido: {device_id!r}")
        sessoes = [s for s in self._sessions() if s["infiltrometro_id"] == device_id]
        return self._build(device_id, sessoes, now or datetime.now().astimezone())

    def is_registered(self, device: Device) -> bool:
        """Tem ensaios gravados ou está na configuração."""
        return bool(device.sessions) or device.device_id in self._known_devices

    def list_devices(self, now: datetime | None = None) -> list[Device]:
        """Todos os infiltrômetros registrados, em ordem natural de ID."""
        now = now or datetime.now().astimezone()
        sessoes = self._sessions()
        ids = {*self._known_devices, *(s["infiltrometro_id"] for s in sessoes)}
        return [self._build(i, [s for s in sessoes if s["infiltrometro_id"] == i], now)
                for i in sorted(ids, key=natural_key)]

    def list_gateways(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Resumo de cada gateway configurado ou com ensaios vinculados."""
        now = now or datetime.now().astimezone()
        sessoes = [s for s in self._sessions() if s["gateway_id"]]
        ids = {*self._known_gateways, *(s["gateway_id"] for s in sessoes)}
        return [self._gateway_summary(g, [s for s in sessoes if s["gateway_id"] == g], now)
                for g in sorted(ids, key=natural_key)]

    def gateway(self, gateway_id: Any, now: datetime | None = None) -> dict[str, Any]:
        """Resumo de um gateway; ``UnknownGatewayError`` se inválido ou sem registro."""
        if not is_valid_gateway_id(gateway_id):
            raise UnknownGatewayError(f"ID de gateway inválido: {gateway_id!r}")
        sessoes = [s for s in self._sessions() if s["gateway_id"] == gateway_id]
        if not sessoes and gateway_id not in self._known_gateways:
            raise UnknownGatewayError(f"Gateway sem registro: {gateway_id}")
        return self._gateway_summary(gateway_id, sessoes, now or datetime.now().astimezone())

    def session_status(self, session: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
        """Estado de comunicação de um ensaio: só as leituras dele, sem as de outras coletas."""
        return self._status(session["infiltrometro_id"], session if session["quantidade"] else None,
                            now or datetime.now().astimezone())

    def _build(self, device_id: str, sessions: list[dict[str, Any]], now: datetime) -> Device:
        recente = next((s for s in sessions if s["quantidade"]), None)  # historico(): mais recente primeiro
        return Device(device_id, tuple(sessions), self._status(device_id, recente, now))

    def _status(self, device_id: str, session: dict[str, Any] | None, now: datetime) -> dict[str, Any]:
        """Estado de um infiltrômetro; uma falha de leitura fica restrita a ele (com log)."""
        estado = {**connection_status.compute([], now), "ultimo_nivel_mm": None}
        if session is None:
            return estado
        try:
            linhas = self._repo.cauda(session["id"], self._tail_size)
        except (OSError, ValueError, csv.Error) as erro:  # inclui texto ilegível
            logger.warning("Estado do infiltrômetro %s indisponível: falha ao ler o ensaio %s (%s)",
                           device_id, session["id"], erro)
            return {**estado, "diagnostico": "Falha ao ler as últimas leituras do ensaio."}
        horarios = []
        for linha in linhas:
            try:
                horarios.append(datetime.fromisoformat(linha["recebido_em"]))
            except (KeyError, TypeError, ValueError):
                continue
        if not horarios:
            logger.warning("Infiltrômetro %s: ensaio %s sem horário de recebimento válido nas últimas linhas",
                           device_id, session["id"])
            return {**estado, "diagnostico": "Últimas linhas do ensaio sem horário de recebimento válido."}
        try:
            nivel = float(linhas[-1].get("nivel_mm") or "") if linhas[-1].get("nivel_mm") else None
            nivel = nivel if nivel is None or math.isfinite(nivel) else None
        except ValueError:
            nivel = None
        return {**connection_status.compute(horarios, now), "ultimo_nivel_mm": nivel}

    def _gateway_summary(self, gateway_id: str, sessions: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
        unidades = sorted({s["infiltrometro_id"] for s in sessions}, key=natural_key)
        estados = {i: self._status(i, next((s for s in sessions if s["infiltrometro_id"] == i and s["quantidade"]),
                                           None), now) for i in unidades}
        recebidas = [s["ultima_leitura"] for s in estados.values() if s["ultima_leitura"]]
        ultima = max(recebidas, key=datetime.fromisoformat, default=None)
        ativos: dict[str, dict[str, str]] = {}
        for s in sessions:  # do mais recente para o mais antigo: fica o ativo mais novo
            if not s["encerrado"]:
                ativos.setdefault(s["infiltrometro_id"], {"infiltrometro_id": s["infiltrometro_id"],
                                                          "ensaio_id": s["id"], "nome": s["nome"]})
        return {
            "gateway_id": gateway_id,
            "online": any(s["online"] for s in estados.values()),
            "ultima_leitura": ultima,
            "segundos_desde": (round(max(0.0, (now - datetime.fromisoformat(ultima)).total_seconds()), 1)
                               if ultima else None),
            "infiltrometros": unidades,
            "infiltrometros_online": [i for i, s in estados.items() if s["online"]],
            "ensaios_ativos": [ativos[i] for i in sorted(ativos, key=natural_key)],
            "simulado": any(s["origem"] == "simulado" for s in sessions),
        }
