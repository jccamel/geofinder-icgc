"""Dobles de transporte compartidos por los tests de la feature 002."""

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from geofinder import TransportResponse

FIXTURES = Path(__file__).parent / "fixtures" / "icgc"


def load_fixture(name: str) -> str:
    """Devuelve el cuerpo de una captura real sin la clave interna ``_captured``."""
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    data.pop("_captured", None)
    return json.dumps(data)


class RecordingTransport:
    """Transporte que registra cada llamada y responde con ``handler(url)``.

    ``handler`` puede devolver un ``TransportResponse``, un ``str`` (cuerpo 200) o lanzar.
    """

    def __init__(self, handler: Callable[[str], object] | None = None, delay: float = 0.0):
        self.calls: list[tuple[str, float]] = []
        self.handler = handler or (lambda url: '{"features": []}')
        self.delay = delay
        self.closed = False

    @property
    def urls(self) -> list[str]:
        return [u for u, _ in self.calls]

    async def get(self, url: str, *, timeout: float) -> TransportResponse:
        self.calls.append((url, timeout))
        if self.delay:
            await asyncio.sleep(self.delay)
        result = self.handler(url)
        if isinstance(result, TransportResponse):
            return result
        return TransportResponse(200, str(result), url)

    async def aclose(self) -> None:  # pragma: no cover - la librería no debe llamarlo
        self.closed = True


def params_of(url: str) -> dict[str, str]:
    return dict(parse_qsl(urlsplit(url).query))


def icgc_fixture_handler(url: str) -> str:
    """Sirve capturas reales según el endpoint y las capas pedidas."""
    path = urlsplit(url).path
    params = params_of(url)
    if path.endswith("/autocompletar"):
        return load_fixture("autocompletado.json")
    if path.endswith("/invers"):
        if "tops" in params.get("layers", ""):
            return load_fixture("inversa_toponimo.json")
        return load_fixture("inversa_direccion.json")
    layers = params.get("layers", "")
    if layers == "address":
        return load_fixture("direccion.json")
    if "pk" in layers and "address" not in layers:
        return load_fixture("punto_km.json")
    return load_fixture("toponimo.json")
