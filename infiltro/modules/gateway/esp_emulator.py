"""Emissor que se comporta como a ESP principal: fila, reenvio e falhas reproduzíveis (Plano D).

Envia pelas rotas HTTP do servidor, nunca grava arquivos de dados. Cada leitura gerada e cada
tentativa vão para um registro próprio (JSON por linha), usado para conferir o que foi gravado.
A fila fica em memória, como numa ESP sem armazenamento: não sobrevive a uma queda de energia.
"""

import json
import logging
import random
import time
from collections import Counter, deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from infiltro.modules.gateway.series import SyntheticSeries
from infiltro.modules.gateway.transport import GatewayRejectedError, GatewayTransportError

logger = logging.getLogger(__name__)

FAULTS = ("duplicada", "atraso", "desordem", "invalida", "perda_resposta", "queda")
RETRY_STATUS = (500, 503)


class EmitterTransport(Protocol):
    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class FaultPlan:
    """Falhas escolhidas por semente: a mesma semente repete as mesmas falhas nas mesmas leituras."""

    faults: frozenset[str] = frozenset()
    seed: int = 0
    rate: float = 0.1

    def __post_init__(self) -> None:
        desconhecidas = self.faults - set(FAULTS)
        if desconhecidas:
            raise ValueError(f"Falhas desconhecidas: {', '.join(sorted(desconhecidas))}. Use: {', '.join(FAULTS)}.")

    def hits(self, fault: str, device_id: str, sequence: int) -> bool:
        if fault not in self.faults:
            return False
        return random.Random(f"{self.seed}:{fault}:{device_id}:{sequence}").random() < self.rate

    def offline(self, round_number: int, rounds: int) -> bool:
        """``queda``: o enlace fica fora do ar no segundo quarto das rodadas (pelo menos uma)."""
        if "queda" not in self.faults:
            return False
        inicio = rounds // 4 + 1
        return inicio <= round_number <= max(inicio, rounds // 2)


@dataclass
class EmitterReport:
    """Contagens de um cenário. Reenvios não somam em ``geradas``."""

    geradas: int = 0
    gravadas: int = 0
    duplicadas: int = 0
    tentativas: int = 0
    sem_confirmacao: int = 0
    recusas: Counter = field(default_factory=Counter)  # código HTTP → mensagens isoladas
    invalidas_enviadas: int = 0
    recusadas: list[dict[str, Any]] = field(default_factory=list)  # leituras válidas que o servidor recusou
    pendentes: list[dict[str, Any]] = field(default_factory=list)  # sem confirmação ao terminar
    latencias_ms: list[float] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        return {"geradas": self.geradas, "gravadas": self.gravadas, "duplicadas": self.duplicadas,
                "tentativas": self.tentativas, "sem_confirmacao": self.sem_confirmacao,
                "invalidas_enviadas": self.invalidas_enviadas,
                "recusas": {str(k): v for k, v in sorted(self.recusas.items())},
                "leituras_recusadas": len(self.recusadas), "pendentes": len(self.pendentes)}


@dataclass
class _Message:
    body: dict[str, Any]
    kind: str = "leitura"  # leitura | reenvio | invalida
    lose_response: bool = False


class EspEmulator:
    """Uma ESP principal com N instrumentos, enviando aos ensaios já abertos em ``sessions``."""

    def __init__(self, gateway_id: str, sessions: Mapping[str, str], transport: EmitterTransport, *,
                 seed: int = 0, plan: FaultPlan | None = None, interval_s: float = 1.0, step_ms: int = 1000,
                 max_attempts: int = 8, retry_delay_s: float = 0.5, max_delay_s: float = 8.0,
                 ledger: Path | None = None, sleep: Callable[[float], object] = time.sleep):
        if not sessions:
            raise ValueError("Não há ensaio ativo para enviar leituras.")
        if max_attempts < 1:
            raise ValueError("max_attempts deve ser pelo menos 1.")
        self.gateway_id = gateway_id
        self.sessions = dict(sessions)
        self._transport = OutageTransport(transport)
        self._series = SyntheticSeries(seed)
        self._plan = plan or FaultPlan(seed=seed)
        self._seed = seed
        self._interval = interval_s
        self._step_ms = step_ms
        self._max_attempts = max_attempts
        self._retry_delay = retry_delay_s
        self._max_delay = max_delay_s
        self._ledger = ledger
        self._sleep = sleep
        self._queue: deque[_Message] = deque()
        self._failures = 0

    def run(self, count: int) -> EmitterReport:
        """Gera ``count`` leituras por instrumento e envia; o que não for confirmado fica em ``pendentes``."""
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ValueError("A quantidade de leituras deve ser um inteiro positivo.")
        report = EmitterReport()
        atrasadas: list[_Message] = []
        for numero in range(1, count + 1):
            prontas, novas_atrasadas = [], []
            for mensagem in self._round(numero, report):
                chave = (mensagem.body["infiltrometro_id"], numero)
                (novas_atrasadas if self._plan.hits("atraso", *chave) else prontas).append(mensagem)
            if "desordem" in self._plan.faults:
                random.Random(f"{self._seed}:ordem:{numero}").shuffle(prontas)
            self._queue.extend(prontas)
            self._queue.extend(atrasadas)  # as da rodada anterior chegam depois das novas
            atrasadas = novas_atrasadas
            self._transport.down = self._plan.offline(numero, count)
            self._drain(report)
            if numero < count and self._interval:
                self._sleep(self._interval)
        self._queue.extend(atrasadas)
        self._transport.down = False
        self._failures = 0
        while self._queue and self._failures < self._max_attempts:
            self._drain(report)
        report.pendentes = [m.body for m in self._queue if m.kind == "leitura"]
        if report.pendentes:
            logger.error("[%s] %d leitura(s) sem confirmação ao terminar", self.gateway_id, len(report.pendentes))
        return report

    def _round(self, numero: int, report: EmitterReport) -> list[_Message]:
        lote = []
        for device, session in self.sessions.items():
            corpo = self._series.reading(device, session, numero, (numero - 1) * self._step_ms, self.gateway_id)
            report.geradas += 1
            self._record({"tipo": "gerada", "corpo": corpo})
            if self._plan.hits("invalida", device, numero):
                lote.append(_Message({**corpo, "pressao_ar_kpa": str(corpo["pressao_ar_kpa"])}, "invalida"))
            lote.append(_Message(corpo, lose_response=self._plan.hits("perda_resposta", device, numero)))
        return lote

    def _drain(self, report: EmitterReport) -> None:
        """Envia a fila em ordem; para na primeira mensagem sem confirmação e espera, cada vez mais."""
        while self._queue:
            mensagem = self._queue[0]
            codigo, resposta = self._send(mensagem, report)
            if codigo is None or codigo in RETRY_STATUS:
                self._failures += 1
                report.sem_confirmacao += 1
                self._sleep(min(self._max_delay, self._retry_delay * 2 ** min(self._failures - 1, 30)))
                return
            self._failures = 0
            self._queue.popleft()
            if codigo >= 400:
                report.recusas[codigo] += 1
                if mensagem.kind == "leitura":
                    report.recusadas.append({"status": codigo, "erro": resposta, "corpo": mensagem.body})
                logger.warning("[%s] %s sequência %s recusada (%d): %s", self.gateway_id,
                               mensagem.body["infiltrometro_id"], mensagem.body["sequencia"], codigo, resposta)
                continue
            if resposta == "gravada":
                report.gravadas += 1
            else:
                report.duplicadas += 1
            chave = (mensagem.body["infiltrometro_id"], mensagem.body["sequencia"])
            if mensagem.kind == "leitura" and self._plan.hits("duplicada", *chave):
                self._queue.appendleft(_Message(mensagem.body, "reenvio"))

    def _send(self, message: _Message, report: EmitterReport) -> tuple[int | None, Any]:
        """``(201|200, resultado)``, ``(4xx|5xx, motivo)`` ou ``(None, motivo)`` sem resposta."""
        report.tentativas += 1
        report.invalidas_enviadas += message.kind == "invalida"
        inicio = time.perf_counter()
        try:
            resposta = self._transport.post("/api/medicoes", message.body)
            resultado = resposta.get("resultado")
            if resultado not in ("gravada", "duplicada"):
                raise GatewayTransportError(f"Resposta sem confirmação: {resposta!r}")
            codigo, detalhe = (201 if resultado == "gravada" else 200), resultado
        except GatewayRejectedError as erro:
            codigo = erro.status
            detalhe = erro.body.get("erro") if isinstance(erro.body, dict) else str(erro.body)
        except GatewayTransportError as erro:
            codigo, detalhe = None, str(erro)
        if message.lose_response and codigo in (200, 201):
            message.lose_response = False
            codigo, detalhe = None, "resposta perdida (simulada)"
        milissegundos = (time.perf_counter() - inicio) * 1000
        if codigo is not None:
            report.latencias_ms.append(milissegundos)
        self._record({"tipo": "tentativa", "mensagem": message.kind, "status": codigo,
                      "ms": round(milissegundos, 2), **{k: message.body[k] for k in
                                                       ("infiltrometro_id", "ensaio_id", "sequencia")}})
        return codigo, detalhe

    def _record(self, entry: dict[str, Any]) -> None:
        if self._ledger is None:
            return
        with self._ledger.open("a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(entry, ensure_ascii=False) + "\n")


class OutageTransport:
    """Envolve um transporte e simula o enlace fora do ar (nada é enviado enquanto ``down``)."""

    def __init__(self, inner: EmitterTransport):
        self._inner = inner
        self.down = False

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        if self.down:
            raise GatewayTransportError("Enlace fora do ar (simulado).")
        return self._inner.post(path, body)


def ledger_readings(path: Path) -> Iterable[dict[str, Any]]:
    """Leituras únicas geradas, lidas do registro independente."""
    with Path(path).open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            entrada = json.loads(linha)
            if entrada["tipo"] == "gerada":
                yield entrada["corpo"]
