"""Ciclo de vida de campanhas e ensaios, num único lugar e sob um lock (ADR-0003, ADR-0007).

Regras (hipóteses reversíveis confirmadas na A07):

- um ensaio ativo por infiltrômetro, qualquer que seja a origem; o segundo gera ``ConflictError`` (409);
- uma campanha ativa por gateway; abrir ensaio nesse gateway entra nela;
- sem campanha ativa, cria-se uma (``painel`` ou implícita ``api_v0``); sem gateway, uma por abertura;
- não se misturam dados simulados e de equipamento na mesma campanha;
- a campanha encerra quando o último ensaio ativo dela é encerrado, ou ao encerrar o gateway;
- nada é encerrado sem pedido: estados herdados com dois ativos só bloqueiam novas aberturas.

O estado vem sempre dos metadados persistidos, então um reinício recupera tudo.
"""

import logging
import threading
import uuid
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import datetime

from infiltro.core.exceptions import ConflictError
from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id
from infiltro.modules.experiment.campaign_store import JsonCampaignStore
from infiltro.modules.experiment.models import CREATORS, ORIGINS, Campaign, Session
from infiltro.modules.experiment.session_store import SessionStore

logger = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class ExperimentManager:
    """Abre e encerra campanhas e ensaios; um por pasta de dados (o lock vale para o processo)."""

    def __init__(self, sessions: SessionStore, campaigns: JsonCampaignStore, clock: Callable[[], str] = _now):
        self._sessions = sessions
        self._campaigns = campaigns
        self._clock = clock
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ consultas
    def active_campaign(self, gateway_id: str) -> Campaign | None:
        ativas = [c for c in self._campaigns.list() if c.active and c.gateway_id == gateway_id]
        if len(ativas) > 1:
            logger.warning("Gateway %s com %d campanhas ativas; usando a mais recente", gateway_id, len(ativas))
        return max(ativas, key=lambda c: c.created_at, default=None)

    def campaigns(self) -> list[Campaign]:
        """Todas as campanhas, da mais recente para a mais antiga."""
        return sorted(self._campaigns.list(), key=lambda c: c.created_at, reverse=True)

    def active_sessions(self, device_id: str) -> list[Session]:
        return [s for s in self._sessions.sessions() if s.device_id == device_id and not s.closed]

    def busy_devices(self) -> set[str]:
        """Infiltrômetros com ensaio ativo, de qualquer origem."""
        return {s.device_id for s in self._sessions.sessions() if not s.closed}

    def campaign_sessions(self, campaign_id: str) -> list[Session]:
        return [s for s in self._sessions.sessions() if s.campaign_id == campaign_id]

    def campaign(self, campaign_id: str) -> Campaign | None:
        return self._campaigns.get(campaign_id)

    def lifecycle(self) -> threading.RLock:
        """Lock de abertura e encerramento, para quem precisa compor uma operação maior com eles."""
        return self._lock

    # ------------------------------------------------------------------ abertura
    def ensure_gateway_free(self, gateway_id: str) -> None:
        """Levanta ``ConflictError`` se a ESP já tiver uma coleta em andamento."""
        ativa = self.active_campaign(gateway_id)
        if ativa is not None:
            raise ConflictError(f"A {gateway_id} já tem a coleta “{ativa.name}” em andamento. "
                                "Acompanhe-a ou encerre-a antes de iniciar outra.")

    def start_sessions(self, device_ids: Iterable[str], *, name: str | None, origin: str,
                       gateway_id: str | None, created_by: str = "painel",
                       exclusive: bool = False) -> tuple[Campaign, dict[str, str]]:
        """Abre um ensaio por infiltrômetro, todos na mesma campanha (tudo ou nada nas recusas).

        Com ``exclusive``, a abertura não entra numa coleta que já esteja em andamento na ESP.
        """
        devices = tuple(device_ids)
        self._validate(devices, origin, gateway_id, created_by)
        with self._lock:
            if exclusive and gateway_id is not None:
                self.ensure_gateway_free(gateway_id)
            self._check_free(devices)
            campanha = self.active_campaign(gateway_id) if gateway_id is not None else None
            self._check_origin(campanha, origin)
            nova = campanha is None
            if nova:
                campanha = Campaign(str(uuid.uuid4()), name or f"Coleta {devices[0]}", gateway_id, origin,
                                    self._clock(), created_by)
                self._campaigns.save(campanha)
                logger.info("Campanha %s aberta (%s, gateway=%s, origem=%s)", campanha.campaign_id, created_by,
                            gateway_id, origin)
            criados: dict[str, str] = {}
            try:
                for device in devices:
                    criados[device] = self._sessions.create(device, name or f"Ensaio {device}", origin, gateway_id,
                                                            campanha.campaign_id)
                # A lista permite ao consolidado perceber um ensaio que sumiu do disco.
                campanha = replace(campanha, sessions=(*campanha.sessions, *criados.values()))
                self._campaigns.save(campanha)
            except Exception:
                for session_id in criados.values():
                    self._sessions.close(session_id)
                if nova or not self._has_active(campanha.campaign_id):
                    self._campaigns.save(campanha.close(self._clock()))
                logger.error("Abertura interrompida na campanha %s; %d ensaio(s) criados foram encerrados",
                             campanha.campaign_id, len(criados))
                raise
            for device, session_id in criados.items():
                logger.info("Ensaio %s aberto para %s na campanha %s", session_id, device, campanha.campaign_id)
            return campanha, criados

    # ------------------------------------------------------------------ encerramento
    def close_session(self, session_id: str) -> None:
        """Encerra o ensaio (idempotente) e, se era o último ativo, a campanha dele."""
        with self._lock:
            sessao = next((s for s in self._sessions.sessions() if s.session_id == str(session_id)), None)
            self._sessions.close(session_id)
            if sessao is not None and sessao.campaign_id and not self._has_active(sessao.campaign_id):
                self._close_campaign_record(sessao.campaign_id)

    def close_campaign(self, campaign_id: str) -> list[str]:
        """Encerra os ensaios ativos e a campanha; devolve os ensaios encerrados agora."""
        with self._lock:
            if self._campaigns.get(campaign_id) is None:
                raise LookupError(f"Campanha inexistente: {campaign_id}")
            ativos = [s.session_id for s in self._sessions.sessions()
                      if s.campaign_id == campaign_id and not s.closed]
            for session_id in ativos:
                self._sessions.close(session_id)
            self._close_campaign_record(campaign_id)
            return ativos

    def close_gateway(self, gateway_id: str) -> list[str]:
        """Encerra a campanha ativa do gateway e qualquer ensaio ativo dele, inclusive os anteriores à A07."""
        with self._lock:
            encerrados = []
            campanha = self.active_campaign(gateway_id)
            if campanha is not None:
                encerrados += self.close_campaign(campanha.campaign_id)
            for sessao in self._sessions.sessions():
                if sessao.gateway_id == gateway_id and not sessao.closed:
                    self.close_session(sessao.session_id)
                    encerrados.append(sessao.session_id)
            return encerrados

    # ------------------------------------------------------------------ auxiliares
    @staticmethod
    def _validate(devices: tuple[str, ...], origin: str, gateway_id: str | None, created_by: str) -> None:
        if not devices or len(set(devices)) != len(devices) or not all(map(is_valid_device_id, devices)):
            raise ValueError("Informe IDs de infiltrômetros válidos e distintos.")
        if origin not in ORIGINS:
            raise ValueError(f"origem inválida: {origin!r}")
        if gateway_id is not None and not is_valid_gateway_id(gateway_id):
            raise ValueError(f"gateway_id inválido: {gateway_id!r}")
        if created_by not in CREATORS:
            raise ValueError(f"criada_por inválido: {created_by!r}")

    def _check_free(self, devices: tuple[str, ...]) -> None:
        ativos: dict[str, list[str]] = {d: [] for d in devices}
        for sessao in self._sessions.sessions():
            if sessao.device_id in devices and not sessao.closed:
                ativos.setdefault(sessao.device_id, []).append(sessao.session_id)
        ativos = {d: ids for d, ids in ativos.items() if ids}  # na ordem pedida
        for device, ids in ativos.items():
            if len(ids) > 1:
                logger.warning("Infiltrômetro %s com %d ensaios ativos herdados (%s); nova abertura bloqueada "
                               "até o operador encerrar", device, len(ids), ", ".join(ids))
        if ativos:
            detalhes = "; ".join(f"{d}: {', '.join(ids)}" for d, ids in ativos.items())
            raise ConflictError(f"Encerre antes o ensaio ativo de {', '.join(ativos)} ({detalhes}).")

    @staticmethod
    def _check_origin(campanha: Campaign | None, origin: str) -> None:
        if campanha is not None and campanha.origin != origin:
            raise ConflictError(
                f"O gateway {campanha.gateway_id} tem a campanha ativa {campanha.campaign_id} com dados "
                f"{'simulados' if campanha.origin == 'simulado' else 'de equipamento'}. "
                "Encerre-a antes de misturar dados simulados e de equipamento.")

    def _has_active(self, campaign_id: str) -> bool:
        return any(s.campaign_id == campaign_id and not s.closed for s in self._sessions.sessions())

    def _close_campaign_record(self, campaign_id: str) -> None:
        campanha = self._campaigns.get(campaign_id)
        if campanha is not None and campanha.active:
            self._campaigns.save(campanha.close(self._clock()))
            logger.info("Campanha %s encerrada", campaign_id)
