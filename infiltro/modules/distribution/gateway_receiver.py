"""Validação estrutural centralizada dos payloads do gateway (contrato v0).

Ponto único que transforma o JSON recebido em objetos do domínio, com as mesmas
regras e mensagens das rotas anteriores à A04. Não conhece Flask nem arquivos.
"""

from dataclasses import dataclass
from typing import Any

from infiltro.core.exceptions import ValidationError
from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id, parse_session_id
from infiltro.core.measurement import LEGACY_LEVEL_FIELD, Measurement, is_finite_number

MEASUREMENT_REQUIRED = ("infiltrometro_id", "ensaio_id", "sequencia", "tempo_ms",
                        "pressao_ar_kpa", "pressao_coluna_agua_kpa")
MEASUREMENT_OPTIONAL = (LEGACY_LEVEL_FIELD, "gateway_id")
SESSION_FIELDS = ("infiltrometro_id", "nome", "origem", "gateway_id")
ORIGINS = ("simulado", "equipamento")


@dataclass(frozen=True)
class SessionRequest:
    """Pedido validado de abertura de ensaio (``POST /api/ensaios``)."""

    infiltrometro_id: str
    nome: str | None = None
    origem: str = "equipamento"
    gateway_id: str | None = None


def _as_float(value: Any) -> Any:
    """``float`` para números finitos; qualquer outro valor é devolvido sem mudança."""
    return float(value) if is_finite_number(value) else value


class GatewayReceiver:
    """Converte payloads JSON v0 em ``Measurement`` e ``SessionRequest``."""

    def receive(self, payload: Any) -> Measurement:
        """Valida uma medição; levanta ``ValidationError`` com mensagem e contexto."""
        obrigatorios, permitidos = set(MEASUREMENT_REQUIRED), set(MEASUREMENT_REQUIRED + MEASUREMENT_OPTIONAL)
        if not isinstance(payload, dict) or not obrigatorios <= set(payload) <= permitidos:
            raise ValidationError(
                "Campos esperados: " + ", ".join((*MEASUREMENT_REQUIRED, LEGACY_LEVEL_FIELD))
                + " (nivel_mm e gateway_id são opcionais).")
        contexto = {k: payload[k] for k in ("infiltrometro_id", "ensaio_id", "sequencia")}
        if not is_valid_device_id(payload["infiltrometro_id"]):
            raise ValidationError("infiltrometro_id inválido.", contexto)
        ensaio = parse_session_id(payload["ensaio_id"])
        if ensaio is None:
            raise ValidationError("ensaio_id deve ser o identificador devolvido ao iniciar o ensaio.", contexto)
        # Inteiros finitos são aceitos e passam a float (comportamento v0); nada mais é
        # convertido. Valores fora do tipo seguem crus e são recusados pela Measurement,
        # na mesma ordem de verificação das rotas anteriores à A04.
        return Measurement(
            infiltrometro_id=payload["infiltrometro_id"], ensaio_id=ensaio,
            sequencia=payload["sequencia"], tempo_ms=payload["tempo_ms"],
            pressao_ar_kpa=_as_float(payload["pressao_ar_kpa"]),
            pressao_coluna_agua_kpa=_as_float(payload["pressao_coluna_agua_kpa"]),
            gateway_id=payload.get("gateway_id"),
            nivel_mm_legado=_as_float(payload.get(LEGACY_LEVEL_FIELD)))

    def parse_session_request(self, payload: Any) -> SessionRequest:
        """Valida o pedido de abertura de ensaio do contrato v0."""
        if not isinstance(payload, dict) or not {"infiltrometro_id"} <= set(payload) <= set(SESSION_FIELDS):
            raise ValidationError(
                "Envie um objeto JSON com infiltrometro_id e, se quiser, nome, origem e gateway_id.")
        infiltrometro = payload["infiltrometro_id"]
        if not is_valid_device_id(infiltrometro):
            raise ValidationError("infiltrometro_id deve ter de 1 a 32 letras, números, - ou _.")
        nome = payload.get("nome")
        if nome is not None:
            if not isinstance(nome, str) or not 1 <= len(nome.strip()) <= 80 or not nome.strip().isprintable():
                raise ValidationError("Use um nome de 1 a 80 caracteres em uma linha.",
                                      {"infiltrometro_id": infiltrometro})
            nome = nome.strip()
        origem = payload.get("origem", "equipamento")
        if origem not in ORIGINS:
            raise ValidationError("origem deve ser simulado ou equipamento.", {"infiltrometro_id": infiltrometro})
        gateway = payload.get("gateway_id")
        if gateway is not None and not is_valid_gateway_id(gateway):
            raise ValidationError("gateway_id deve ter de 1 a 32 letras, números, - ou _.",
                                  {"infiltrometro_id": infiltrometro})
        return SessionRequest(infiltrometro, nome, origem, gateway)
