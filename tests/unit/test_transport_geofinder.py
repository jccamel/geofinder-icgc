"""GeoFinder con un transporte inyectado y la red bloqueada (US1, SC-001; US4)."""

import asyncio

import httpx
import pytest

from geofinder import ConfigurationError, GeoFinder, GeoResponse, GeoResult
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
