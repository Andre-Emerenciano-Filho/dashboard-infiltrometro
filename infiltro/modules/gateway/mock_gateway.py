"""ESP principal simulada: uma fonte única que repassa as leituras de N infiltrômetros (ADR-0002).

Usa a mesma API de ingestão prevista para o hardware, por um ``GatewayTransport``.
Todos os ensaios são abertos com ``origem: "simulado"``.
"""

import logging
import math
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from infiltro.core.identifiers import is_valid_device_id, is_valid_gateway_id
from infiltro.modules.gateway.series import SyntheticSeries
from infiltro.modules.gateway.transport import GatewayRejectedError, GatewayTransport, GatewayTransportError

logger = logging.getLogger(__name__)

ReadingFactory = Callable[[str, str, int, int, "str | None"], dict[str, Any]]
NOT_SENT = "nao_enviada"


@dataclass(frozen=True)
class FaultScenario:
    """Falhas determinísticas por infiltrômetro, indicadas pelas sequências afetadas.

    - ``dropped``: desconexão; a leitura nunca é enviada (lacuna no ensaio).
    - ``delayed``: atraso; a leitura chega depois da rodada seguinte, fora de ordem.
    - ``resent``: reenvio; a mesma leitura é enviada de novo após a confirmação.
    """

    dropped: Mapping[str, frozenset[int]] = field(default_factory=dict)
    delayed: Mapping[str, frozenset[int]] = field(default_factory=dict)
    resent: Mapping[str, frozenset[int]] = field(default_factory=dict)

    def affects(self, kind: Mapping[str, frozenset[int]], device_id: str, sequence: int) -> bool:
        return sequence in kind.get(device_id, ())


@dataclass
class GatewayRunResult:
    """Ensaio aberto para cada infiltrômetro e contagem de respostas da API por infiltrômetro."""

    sessions: dict[str, str]
    results: dict[str, Counter]
    cancelled: bool = False


class MockGateway:
    """Simula a ESP principal: abre um ensaio por infiltrômetro e envia leituras intercaladas.

    A cada rodada envia uma leitura de cada infiltrômetro, na ordem de ``device_ids``.
    ``step_ms`` fixa o tempo decorrido em (sequência − 1) × ``step_ms`` (geração em lote);
    sem ele, o tempo vem de ``clock`` (tempo real). ``sleep`` e ``clock`` são injetáveis
    para testes determinísticos. Sem resposta do servidor, a mesma leitura é reenviada
    até ``max_attempts`` vezes, como a ESP deve fazer.
    """

    def __init__(self, gateway_id: str, device_ids: Iterable[str], transport: GatewayTransport, *,
                 reading_factory: ReadingFactory | None = None, interval_s: float = 0.0,
                 step_ms: int | None = None, scenario: FaultScenario | None = None,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
                 max_attempts: int = 3, retry_delay_s: float = 0.5):
        devices = tuple(device_ids)
        if not is_valid_gateway_id(gateway_id):
            raise ValueError(f"gateway_id inválido: {gateway_id!r}")
        if not devices or len(set(devices)) != len(devices) or not all(map(is_valid_device_id, devices)):
            raise ValueError("Informe IDs de infiltrômetros válidos e distintos.")
        if not math.isfinite(interval_s) or interval_s < 0:
            raise ValueError("O intervalo deve ser um número finito não negativo.")
        if max_attempts < 1:
            raise ValueError("max_attempts deve ser pelo menos 1.")
        self.gateway_id = gateway_id
        self.device_ids = devices
        self._transport = transport
        self._reading = reading_factory or SyntheticSeries().reading
        self._interval = interval_s
        self._step_ms = step_ms
        self._scenario = scenario or FaultScenario()
        self._clock = clock
        self._sleep = sleep
        self._max_attempts = max_attempts
        self._retry_delay = retry_delay_s

    def run(self, count: int, name: str | None = None, stop: threading.Event | None = None,
            sessions: Mapping[str, str] | None = None) -> GatewayRunResult:
        """Abre os ensaios, envia ``count`` rodadas e encerra os ensaios.

        Se ``stop`` for sinalizado, para entre rodadas e encerra os ensaios abertos. Para que o
        cancelamento interrompa a pausa, passe ``sleep=stop.wait`` ao construir o gateway.
        Com ``sessions`` (ensaios já abertos pelo painel, como no campo), só envia e encerra.
        """
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("A quantidade de leituras deve ser um inteiro positivo.")
        if sessions is None:
            sessions = self.open_sessions(name)
        elif set(sessions) != set(self.device_ids):
            raise ValueError("Informe um ensaio aberto para cada infiltrômetro do gateway.")
        sessions = dict(sessions)
        results = {d: Counter() for d in self.device_ids}
        cancelled = False
        pendentes: list[dict[str, Any]] = []
        origem = self._clock()
        for seq in range(1, count + 1):
            if stop is not None and stop.is_set():
                cancelled = True
                break
            atrasadas, pendentes = pendentes, []
            for device in self.device_ids:
                if self._scenario.affects(self._scenario.dropped, device, seq):
                    results[device][NOT_SENT] += 1
                    logger.info("[%s] %s sequência %d não enviada (desconexão simulada)", self.gateway_id, device, seq)
                    continue
                tempo_ms = ((seq - 1) * self._step_ms if self._step_ms is not None
                            else int((self._clock() - origem) * 1000))
                corpo = self._reading(device, sessions[device], seq, tempo_ms, self.gateway_id)
                if self._scenario.affects(self._scenario.delayed, device, seq):
                    pendentes.append(corpo)
                    continue
                self._deliver(corpo, results)
            for corpo in atrasadas:
                self._deliver(corpo, results)
            if seq < count and self._interval:
                self._sleep(self._interval)
        for corpo in pendentes:
            if not cancelled:
                self._deliver(corpo, results)
        for session_id in sessions.values():
            self._transport.post(f"/api/ensaios/{session_id}/encerrar", {})
        logger.info("[%s] ensaios encerrados%s: %s", self.gateway_id, " (cancelado)" if cancelled else "",
                    ", ".join(sessions.values()))
        return GatewayRunResult(sessions, results, cancelled)

    def open_sessions(self, name: str | None = None) -> dict[str, str]:
        """Abre um ensaio por infiltrômetro; se um for recusado, encerra os já abertos e propaga o erro."""
        sessions: dict[str, str] = {}
        try:
            for device in self.device_ids:
                resposta = self._transport.post("/api/ensaios", {
                    "infiltrometro_id": device, "gateway_id": self.gateway_id, "origem": "simulado",
                    "nome": name or f"Simulação {device} via {self.gateway_id}",
                })
                sessions[device] = resposta["ensaio_id"]
                logger.info("[%s] %s: ensaio %s", self.gateway_id, device, sessions[device])
        except Exception:
            for session_id in sessions.values():
                self._transport.post(f"/api/ensaios/{session_id}/encerrar", {})
            raise
        return sessions

    def _deliver(self, corpo: dict[str, Any], results: dict[str, Counter]) -> None:
        device, seq = corpo["infiltrometro_id"], corpo["sequencia"]
        resposta = self._send(corpo)
        results[device][resposta.get("resultado", "?")] += 1
        if self._scenario.affects(self._scenario.resent, device, seq):
            results[device][self._send(corpo).get("resultado", "?")] += 1
        logger.debug("[%s] %s sequência %d: %s", self.gateway_id, device, seq, resposta.get("resultado"))

    def _send(self, corpo: dict[str, Any]) -> dict[str, Any]:
        for tentativa in range(1, self._max_attempts + 1):
            try:
                return self._transport.post("/api/medicoes", corpo)
            except (GatewayTransportError, GatewayRejectedError) as erro:
                # 503 é falha temporária sem gravação (ADR-0010): o reenvio é seguro.
                if isinstance(erro, GatewayRejectedError) and erro.status != 503:
                    raise
                if tentativa == self._max_attempts:
                    raise
                logger.warning("[%s] %s sequência %d sem confirmação; reenviando (%d/%d)", self.gateway_id,
                               corpo["infiltrometro_id"], corpo["sequencia"], tentativa + 1, self._max_attempts)
                self._sleep(self._retry_delay)
        raise AssertionError("inalcançável")
