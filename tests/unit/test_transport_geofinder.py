"""GeoFinder con un transporte inyectado y la red bloqueada (US1, SC-001; US4)."""

import asyncio
import inspect
import types

import httpx
import pytest

from geofinder import (
    ConfigurationError,
    GeoFinder,
    GeoResponse,
    GeoResult,
    ServiceConnectionError,
    ServiceError,
    ServiceHTTPError,
    ServiceTimeoutError,
    TransportResponse,
)
from tests.fakes import RecordingTransport, icgc_fixture_handler


@pytest.fixture
def transport():
    return RecordingTransport(icgc_fixture_handler)


@pytest.fixture
def gf(transport):
    return GeoFinder(transport=transport, cache_size=0)


async def test_find_placename(gf, transport):
    results = await gf.find("Montserrat")
    assert results and all(isinstance(r, GeoResult) for r in results)
    assert "/geocodificador/cerca" in transport.urls[0]


async def test_find_address_and_road(gf, transport):
    assert await gf.find("Barcelona, Diagonal 100")
    assert await gf.find("C-32 km 10")
    assert "layers=address" in transport.urls[0]


async def test_find_coordinates_uses_reverse(gf, transport):
    results = await gf.find("2.1734 41.3851 EPSG:4326")
    assert results
    assert all("/geocodificador/invers" in u for u in transport.urls)


async def test_find_response(gf):
    resp = await gf.find_response("Montserrat")
    assert isinstance(resp, GeoResponse) and resp.count > 0


async def test_find_reverse_and_response(gf):
    assert await gf.find_reverse(2.1734, 41.3851, epsg=4326)
    resp = await gf.find_reverse_response(2.1734, 41.3851, epsg=4326)
    assert resp.count > 0


async def test_autocomplete(gf, transport):
    assert await gf.autocomplete("Montse")
    assert "/geocodificador/autocompletar" in transport.urls[0]


async def test_search_nearby(gf, transport):
    results = await gf.search_nearby("Montserrat", radius_km=1)
    assert results
    assert any("/invers" in u for u in transport.urls)


async def test_batches(gf):
    responses = await gf.find_batch(["Montserrat", "C-32 km 10"])
    assert [r.error for r in responses] == [None, None]
    reverse = await gf.find_reverse_batch([(2.1734, 41.3851)], epsg=4326)
    assert reverse[0].count > 0


def test_sync_methods(transport):
    gf = GeoFinder(transport=transport, cache_size=0)
    assert gf.find_sync("Montserrat")
    assert gf.find_response_sync("Montserrat").count > 0
    assert gf.find_reverse_sync(2.1734, 41.3851, epsg=4326)
    assert gf.find_reverse_response_sync(2.1734, 41.3851, epsg=4326).count > 0
    assert gf.autocomplete_sync("Montse")
    assert gf.find_batch_sync(["Montserrat"])[0].count > 0
    assert gf.find_reverse_batch_sync([(2.1734, 41.3851)], epsg=4326)[0].count > 0
    assert transport.closed is False


async def test_shared_transport_concurrent_and_not_closed(transport):
    a = GeoFinder(transport=transport, cache_size=0)
    b = GeoFinder(transport=transport, cache_size=0)
    ra, rb = await asyncio.gather(a.find("Montserrat"), b.autocomplete("Montse"))
    assert ra and rb
    await a.close()
    await b.close()
    assert transport.closed is False
    c = GeoFinder(transport=transport, cache_size=0)
    assert await c.find("Montserrat")


# --- T030: configuración incompatible --------------------------------------------------------


async def test_geofinder_http_client_and_transport_is_configuration_error(transport):
    async with httpx.AsyncClient() as c:
        with pytest.raises(ConfigurationError):
            GeoFinder(http_client=c, transport=transport)
    assert transport.calls == []


# --- T017: adaptador tipo SafeHTTP (SC-002) --------------------------------------------------


class FakeSecureError(Exception):
    """Misma forma que la excepción de mcp-secure-core: un motivo corto."""

    def __init__(self, reason: str):
        super().__init__(f"egress denied: {reason}")
        self.reason = reason


class FakeSafeHTTP:
    """Doble de SafeHTTP: solo devuelve el cuerpo de un 200; todo lo demás es excepción."""

    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = 0

    async def fetch_text(self, url):
        self.calls += 1
        if isinstance(self.outcome, str):
            raise FakeSecureError(self.outcome)
        return types.SimpleNamespace(final_url=url, text=self.outcome(url))


class SafeHTTPTransport:
    def __init__(self, http):
        self._http = http

    async def get(self, url, *, timeout):
        try:
            result = await self._http.fetch_text(url)
        except FakeSecureError as e:
            if e.reason.startswith("status:"):
                code = int(e.reason.removeprefix("status:"))
                raise ServiceHTTPError(str(e), url=url, status_code=code) from e
            if e.reason == "timeout":
                raise ServiceTimeoutError(str(e), url=url) from e
            if e.reason == "network":
                raise ServiceConnectionError(str(e), url=url) from e
            raise
        return TransportResponse(200, result.text, result.final_url)


def test_safehttp_adapter_is_short():
    lines = [ln for ln in inspect.getsource(SafeHTTPTransport).splitlines() if ln.strip()]
    assert len(lines) <= 30


async def test_safehttp_adapter_success():
    gf = GeoFinder(transport=SafeHTTPTransport(FakeSafeHTTP(icgc_fixture_handler)), cache_size=0)
    assert await gf.find("Montserrat")


@pytest.mark.parametrize(
    ("reason", "expected", "attempts"),
    [
        ("status:503", ServiceHTTPError, 3),
        ("status:404", ServiceHTTPError, 1),
        ("timeout", ServiceTimeoutError, 3),
        ("network", ServiceConnectionError, 3),
        ("host_not_allowed", ServiceError, 1),
    ],
)
async def test_safehttp_adapter_failures(reason, expected, attempts):
    http = FakeSafeHTTP(reason)
    gf = GeoFinder(
        transport=SafeHTTPTransport(http), cache_size=0, max_retries=2, retry_base_delay=0.001
    )
    with pytest.raises(expected) as info:
        await gf.find("Montserrat")
    assert http.calls == attempts
    if reason.startswith("status:"):
        assert info.value.status_code == int(reason[7:])
    if reason == "host_not_allowed":
        assert isinstance(info.value.__cause__, FakeSecureError)
