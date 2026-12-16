"""Simulações em segundo plano no servidor, com limite e cancelamento (ADR-0002, A01 P-15)."""

import logging
import threading
from collections.abc import Callable

from infiltro.core.exceptions import InfiltroError

logger = logging.getLogger(__name__)


class SimulationLimitError(InfiltroError):
    """Já há o número máximo de simulações em andamento."""


class SimulationRunner:
    """Executa simulações em threads próprias; ``work`` recebe o ``Event`` de cancelamento.

    ``threads`` é a lista compartilhada com a fachada ``app.simulacoes`` (testes atuais).
    """

    def __init__(self, threads: list[threading.Thread], max_active: int = 4):
        if max_active < 1:
            raise ValueError("max_active deve ser pelo menos 1.")
        self._threads = threads
        self._max_active = max_active
        self._stops: dict[threading.Thread, threading.Event] = {}
        self._lock = threading.Lock()

    def active(self) -> int:
        """Quantidade de simulações ainda em execução."""
        return sum(t.is_alive() for t in list(self._threads))

    def start(self, label: str, work: Callable[[threading.Event], object]) -> threading.Thread:
        """Inicia ``work`` em segundo plano; levanta ``SimulationLimitError`` acima do limite."""
        with self._lock:
            if self.active() >= self._max_active:
                raise SimulationLimitError(
                    f"Já há {self._max_active} simulações em andamento. Aguarde uma terminar.")
            parar = threading.Event()
            thread = threading.Thread(target=self._run, args=(label, work, parar), daemon=True,
                                      name=f"simulacao-{label}")
            self._stops[thread] = parar
            self._threads.append(thread)  # _run a retira ao terminar
            thread.start()
            return thread

    def is_running(self, label: str) -> bool:
        return any(t.is_alive() and t.name == f"simulacao-{label}" for t in list(self._threads))

    def cancel(self, label: str, timeout: float = 5.0) -> bool:
        """Pede o cancelamento das simulações com ``label`` e aguarda; ``True`` se terminaram."""
        with self._lock:
            alvo = [(t, e) for t, e in self._stops.items() if t.is_alive() and t.name == f"simulacao-{label}"]
        for _thread, parar in alvo:
            parar.set()
        for thread, _parar in alvo:
            thread.join(timeout)
        return all(not t.is_alive() for t, _ in alvo)

    def cancel_all(self, timeout: float = 5.0) -> bool:
        """Pede o cancelamento de todas e aguarda; ``True`` se todas terminaram no prazo."""
        with self._lock:
            ativos = [(t, e) for t, e in self._stops.items() if t.is_alive()]
        for _thread, parar in ativos:
            parar.set()
        for thread, _parar in ativos:
            thread.join(timeout)
        return all(not t.is_alive() for t, _ in ativos)

    def _run(self, label: str, work: Callable[[threading.Event], object], parar: threading.Event) -> None:
        try:
            work(parar)
        except Exception:  # noqa: BLE001 - a thread não tem a quem devolver o erro; fica no log
            logger.exception("Simulação em segundo plano interrompida (%s)", label)
        finally:
            with self._lock:  # nenhuma referência a threads terminadas
                atual = threading.current_thread()
                self._stops.pop(atual, None)
                self._threads.remove(atual)
