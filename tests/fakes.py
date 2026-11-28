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


MUNICIPIS_DIR = FIXTURES / "municipis"


def municipi_fixture_handler(name: str) -> Callable[[str], str]:
    """Sirve la captura del municipio para ``cerca``/``autocompletar``; el resto, como siempre."""
    body = load_fixture(f"municipis/{name}.json")

    def handler(url: str) -> str:
        path = urlsplit(url).path
        if path.endswith("/cerca") and not params_of(url).get("layers"):
            return body
        if path.endswith("/autocompletar"):
            return body
        return icgc_fixture_handler(url)

    return handler


def layered_handler(layers: tuple[str, ...] = ("address", "topo1", "topo2")) -> Callable[[str], str]:
    """Responde como el ICGC con ``size`` por capa: ``size`` features por cada capa pedida.

    Las capas son las del parámetro ``layers`` de la URL o, si no lo hay, las de ``layers``.
    Como el ICGC, ``invers`` usa ``tops`` para los topónimos y ``cerca`` ``topo1``/``topo2``.
    Las features salen de capturas reales (toponimo.json, inversa_toponimo.json,
    punto_km.json) con coordenadas distintas para que no se deduplican entre sí.
    """
    base = {
        f["properties"]["layer"]: f
        for name in ("toponimo.json", "inversa_toponimo.json", "punto_km.json")
        for f in json.loads(load_fixture(name))["features"]
    }

    def handler(url: str) -> str:
        params = params_of(url)
        size = int(params.get("size", "10"))
        is_reverse = urlsplit(url).path.endswith("/invers")
        requested = params["layers"].split(",") if params.get("layers") else list(layers)
        wanted: list[str] = []
        for lay in requested:
            if is_reverse and lay in ("topo1", "topo2"):
                mapped = ["tops"]
            elif not is_reverse and lay == "tops":
                mapped = ["topo1", "topo2"]
            else:
                mapped = [lay]
            wanted += [m for m in mapped if m in base and m not in wanted]
        features = []
        for layer in wanted:
            for i in range(size):
                f = json.loads(json.dumps(base[layer]))
                lon, lat = f["geometry"]["coordinates"]
                f["geometry"]["coordinates"] = [lon + i * 0.001, lat + i * 0.001]
                f["properties"]["nom"] = f"{f['properties'].get('nom') or 'pk'} {layer} {i}"
                features.append(f)
        return json.dumps({"type": "FeatureCollection", "features": features})

    return handler
