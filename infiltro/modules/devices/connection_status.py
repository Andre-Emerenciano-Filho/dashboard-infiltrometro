"""Estado online/offline a partir dos horários de recebimento (função pura).

Hipótese reversível: o limite acompanha a frequência de envio. Usa ``factor`` vezes
a mediana dos intervalos entre as últimas leituras, com piso em ``minimum_s``. Com
uma leitura só, usa ``default_s``. Os horários são os do servidor (``recebido_em``);
o tempo do equipamento não é usado, porque os relógios não são sincronizados.
"""

from collections.abc import Sequence
from datetime import datetime
from statistics import median
from typing import Any

FACTOR = 3
MINIMUM_S = 10.0
DEFAULT_S = 30.0


def compute(received_times: Sequence[datetime], now: datetime, factor: float = FACTOR,
            minimum_s: float = MINIMUM_S, default_s: float = DEFAULT_S) -> dict[str, Any]:
    """Resumo do estado de comunicação com as chaves da API v0."""
    if not received_times:
        return {"online": False, "ultima_leitura": None, "segundos_desde": None, "limite_s": None}
    intervalos = [(b - a).total_seconds() for a, b in zip(received_times, received_times[1:], strict=False)]
    limite = max(minimum_s, factor * median(intervalos)) if intervalos else default_s
    desde = max(0.0, (now - received_times[-1]).total_seconds())
    return {"online": desde <= limite, "ultima_leitura": received_times[-1].isoformat(),
            "segundos_desde": round(desde, 1), "limite_s": round(limite, 1)}
