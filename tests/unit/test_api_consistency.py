"""La API se comporta igual en todas sus variantes (feature 003, US4: B1–B5, B10, B11)."""

import asyncio
import json

import httpx
import pytest

import geofinder.pelias
from geofinder import GeoFinder, ServiceError, TransportResponse
from geofinder.geofinder import _layers_for
from tests.fakes import (
    RecordingTransport,
    icgc_fixture_handler,
    layered_handler,
    load_fixture,
    params_of,
)


def _gf(handler=icgc_fixture_handler, **kwargs):
    transport = RecordingTransport(handler)
    return GeoFinder(transport=transport, **kwargs), transport


# --- B1 -------------------------------------------------------------------------------------


async def test_find_reverse_response_desde_cache_tiene_time_ms():
    gf, transport = _gf()
    await gf.find_reverse_response(2.17, 41.38, 4326)
    cached = await gf.find_reverse_response(2.17, 41.38, 4326)
    assert len(transport.calls) == 1
    assert cached.time_ms is not None


# --- B2 -------------------------------------------------------------------------------------


def _failing(url: str):
    params = params_of(url)
    if params.get("text") == "falla" or params.get("lat") == "0.5":
        return TransportResponse(400, '{"error": "bad"}', url)
    return icgc_fixture_handler(url)


def test_find_sync_y_find_response_sync_aceptan_size():
    gf, _ = _gf(cache_size=0)
    assert 0 < len(gf.find_sync("Barcelona", size=2)) <= 2
    assert 0 < gf.find_response_sync("Barcelona", size=2).count <= 2


def test_batch_sync_aceptan_ignore_errors():
    gf, _ = _gf(_failing, cache_size=0)
    responses = gf.find_batch_sync(["Barcelona", "falla"], ignore_errors=True)
    assert responses[0].results and responses[1].error
    reverse = gf.find_reverse_batch_sync([(2.17, 41.38), (0.5, 0.5)], epsg=4326, ignore_errors=True)
    assert reverse[0].results and reverse[1].error

    with pytest.raises(ServiceError):
        gf.find_batch_sync(["Barcelona", "falla"])
    with pytest.raises(ServiceError):
        gf.find_reverse_batch_sync([(0.5, 0.5)], epsg=4326)


# --- B3 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["Barcelona", "430000 4580000"])
async def test_find_desde_cache_igual_que_sin_cache(text):
    gf, transport = _gf(layered_handler())
    first = await gf.find(text, size=3)
    calls = len(transport.calls)
    second = await gf.find(text, size=3)
    assert len(transport.calls) == calls
    assert second == first


# --- B4 -------------------------------------------------------------------------------------


async def test_is_rectangle_y_get_rectangle():
    gf, _ = _gf(layered_handler(), cache_size=0)
    results = await gf.find("1.0 42.0 2.0 41.0 EPSG:4326")
    assert len(results) > 1
    assert gf.is_rectangle(results)
    assert gf.get_rectangle(results) == (1.0, 42.0, 2.0, 41.0, 4326)

    assert not gf.is_rectangle(await gf.find("Barcelona"))
    assert not gf.is_rectangle([])


# --- B5 -------------------------------------------------------------------------------------


async def test_close_y_reutilizar(monkeypatch):
    real_client = httpx.AsyncClient
    mock = httpx.MockTransport(lambda request: httpx.Response(200, text=load_fixture("toponimo.json")))
    monkeypatch.setattr(
        geofinder.pelias.httpx, "AsyncClient", lambda **kw: real_client(transport=mock, **kw)
    )
    gf = GeoFinder(cache_size=0)
    assert await gf.find("Barcelona")
    await gf.close()
    assert await gf.find("Barcelona")
    await gf.close()
    await gf.close()


async def test_close_no_cierra_el_transporte_inyectado():
    gf, transport = _gf(cache_size=0)
    await gf.find("Barcelona")
    await gf.close()
    assert not transport.closed
    assert await gf.find("Barcelona")


# --- B10 ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("layers", "sent"),
    [("topo1,address", "tops,address"), ("topo1,topo2", "tops"), ("foo,pk", "foo,pk")],
)
async def test_capas_de_toponimo_en_busqueda_inversa(layers, sent):
    gf, transport = _gf(cache_size=0)
    await gf.find_reverse(2.17, 41.38, 4326, layers=layers)
    assert params_of(transport.urls[-1])["layers"] == sent

    transport.calls.clear()
    await gf.search_nearby("Barcelona", layers=layers)
    reverse = [u for u in transport.urls if "/invers" in u]
    assert params_of(reverse[-1])["layers"] == sent


def test_layers_for():
    assert _layers_for("invers", "address,tops,pk") == "address,tops,pk"
    assert _layers_for("invers", "topo2,topo1") == "tops"
    assert _layers_for("cerca", "tops,address") == "topo1,topo2,address"
    assert _layers_for("cerca", "topo1,address") == "topo1,address"


# --- B11 ------------------------------------------------------------------------------------


def _reverse_with(features):
    def handler(url: str) -> str:
        return json.dumps({"type": "FeatureCollection", "features": features})

    return handler


async def test_dedup_por_capa_nombre_tipo_y_coordenadas():
    feature = json.loads(load_fixture("inversa_toponimo.json"))["features"][0]
    gf, _ = _gf(_reverse_with([feature]), cache_size=0)
    results = await gf.find("2.17 41.38 EPSG:4326")
    assert [r.nomTipus for r in results].count("Coordenada") == 1
    assert len(results) == 2  # la feature una vez + Coordenada

    other_layer = json.loads(json.dumps(feature))
    other_layer["properties"]["layer"] = "topo1"
    gf, _ = _gf(_reverse_with([feature, other_layer]), cache_size=0)
    results = await gf.find("2.17 41.38 EPSG:4326")
    assert len(results) == 3


# --- Revisión previa a 3.0.0 ------------------------------------------------------------------


def test_get_rectangle_lista_vacia():
    assert GeoFinder().get_rectangle([]) == (None, None, None, None, None)


async def test_error_http_sin_codigo_se_propaga_tal_cual():
    original = geofinder.ServiceHTTPError("el transporte no sabe el código")

    def handler(url):
        raise original

    gf, _ = _gf(handler, max_retries=0, cache_size=0)
    with pytest.raises(geofinder.ServiceHTTPError) as exc:
        await gf.find_placename("Barcelona")
    assert exc.value is original or exc.value.__cause__ is original
    assert exc.value.status_code is None
    assert "Error HTTP 0" not in str(exc.value)


class _PerUrlTransport:
    """Falla al instante para «falla» y tarda ``delay`` en el resto; anota las que terminan."""

    def __init__(self, delay: float):
        self.delay = delay
        self.finished: list[str] = []

    async def get(self, url: str, *, timeout: float) -> TransportResponse:
        if "falla" in url:
            raise ServiceError("fallo definitivo")
        await asyncio.sleep(self.delay)
        self.finished.append(url)
        return TransportResponse(200, load_fixture("toponimo.json"), url)


async def test_find_batch_cancela_las_pendientes_al_fallar():
    transport = _PerUrlTransport(delay=0.3)
    gf = GeoFinder(transport=transport, cache_size=0, max_retries=0)
    with pytest.raises(ServiceError):
        await gf.find_batch(["falla", "lenta"])
    await asyncio.sleep(0.4)
    assert transport.finished == []


async def test_find_reverse_batch_cancela_las_pendientes_al_fallar():
    transport = _PerUrlTransport(delay=0.3)

    class _Failing(_PerUrlTransport):
        async def get(self, url, *, timeout):
            if "2.5" in url:
                raise ServiceError("fallo definitivo")
            return await super().get(url, timeout=timeout)

    transport = _Failing(delay=0.3)
    gf = GeoFinder(transport=transport, cache_size=0, max_retries=0)
    with pytest.raises(ServiceError):
        await gf.find_reverse_batch([(2.5, 41.5), (2.1, 41.3)], epsg=4326)
    await asyncio.sleep(0.4)
    assert transport.finished == []
