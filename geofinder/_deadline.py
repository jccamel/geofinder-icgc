"""Plazo de tiempo compartido para ``total_timeout`` (privado; research R6 de la feature 002).

El plazo es un instante absoluto (``time.monotonic()``) guardado en un ``ContextVar``. Así lo
comparten todas las peticiones de una llamada pública, también las que ``asyncio.gather`` lanza
en tareas hijas (copian el contexto), sin pasarlo como argumento.
"""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# Un temporizador de asyncio puede vencer hasta una resolución de reloj antes de lo pedido
# (~15 ms en Windows): dentro de este margen el plazo se da por agotado.
CLOCK_TOLERANCE = time.get_clock_info("monotonic").resolution + 0.002

_DEADLINE: ContextVar[float | None] = ContextVar("geofinder_deadline", default=None)


def remaining() -> float | None:
    """Segundos que quedan del plazo actual, o ``None`` si no hay plazo."""
    deadline = _DEADLINE.get()
    if deadline is None:
        return None
    return deadline - time.monotonic()


def expired() -> bool:
    """``True`` si hay plazo y lo que queda no supera ``CLOCK_TOLERANCE``."""
    left = remaining()
    return left is not None and left <= CLOCK_TOLERANCE


@contextmanager
def deadline_scope(seconds: float | None) -> Iterator[None]:
    """Fija un plazo de ``seconds`` desde ahora sin ampliar nunca el plazo ya activo.

    Con ``seconds=None`` no cambia nada. Al salir se restaura el plazo anterior.
    """
    if seconds is None:
        yield
        return
    current = _DEADLINE.get()
    candidate = time.monotonic() + seconds
    token = _DEADLINE.set(candidate if current is None else min(current, candidate))
    try:
        yield
    finally:
        _DEADLINE.reset(token)
