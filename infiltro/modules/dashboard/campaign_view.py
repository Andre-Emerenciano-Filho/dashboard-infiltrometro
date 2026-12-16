"""Resumo de uma campanha para a tela de acompanhamento e para a API (C05).

Os estados vêm do servidor, num só lugar, para a página e para a atualização no navegador.
"""

from datetime import datetime
from typing import Any

from infiltro.modules.devices.device import natural_key
from infiltro.modules.devices.device_manager import DeviceManager
from infiltro.modules.experiment.models import Campaign

WAITING = "Aguardando primeira leitura"
RECEIVING = "Recebendo"
SILENT = "Sem comunicação"
FAILURE = "Falha de leitura"
CLOSED = "Encerrado"


def participant_state(session: dict[str, Any], status: dict[str, Any]) -> str:
    """Estado de um infiltrômetro na campanha; perda do servidor é tratada à parte, no navegador."""
    if session.get("defeito") or status.get("diagnostico"):
        return FAILURE
    if session["encerrado"]:
        return CLOSED
    if not session["quantidade"]:
        return WAITING
    return RECEIVING if status.get("online") else SILENT


def campaign_summary(campaign: Campaign, history: list[dict[str, Any]], devices: DeviceManager,
                     now: datetime | None = None) -> dict[str, Any]:
    """Campanha, participantes (um por ensaio) e totais, com o horário do servidor."""
    now = now or datetime.now().astimezone()
    ensaios = sorted((e for e in history if e["campanha_id"] == campaign.campaign_id),
                     key=lambda e: (natural_key(e["infiltrometro_id"] or ""), e["criado_em"] or "", e["id"]))
    participantes = []
    for ensaio in ensaios:
        status = devices.session_status(ensaio, now) if ensaio["infiltrometro_id"] else {}
        ultima = status.get("ultima_leitura")
        participantes.append({
            "infiltrometro_id": ensaio["infiltrometro_id"], "ensaio_id": ensaio["id"], "nome": ensaio["nome"],
            "criado_em": ensaio["criado_em"], "encerrado": ensaio["encerrado"], "medicoes": ensaio["quantidade"],
            "ultima_leitura": ultima, "estado": participant_state(ensaio, status),
            **({"defeito": ensaio["defeito"]} if ensaio.get("defeito") else {})})
    ausentes = sorted(set(campaign.sessions) - {e["id"] for e in ensaios})
    leituras = [p["ultima_leitura"] for p in participantes if p["ultima_leitura"]]
    return {**campaign.to_json(), "ativa": campaign.active, "agora": now.isoformat(timespec="seconds"),
            "participantes": participantes,
            **({"ensaios_ausentes": ausentes} if ausentes else {}),
            "totais": {"participantes": len(participantes),
                       "comunicando": sum(p["estado"] == RECEIVING for p in participantes),
                       "medicoes": sum(p["medicoes"] for p in participantes),
                       "ultima_leitura": max(leituras, key=datetime.fromisoformat, default=None),
                       "com_falha": [p["infiltrometro_id"] for p in participantes if p["estado"] == FAILURE]}}
