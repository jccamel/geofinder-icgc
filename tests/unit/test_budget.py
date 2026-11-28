"""Presupuesto de tiempo por método público de GeoFinder (US2, research R6, SC-003)."""

import asyncio
import time

import pytest

from geofinder import GeoFinder, ServiceConnectionError, ServiceTimeoutError
from geofinder._deadline import deadline_scope, remaining
from tests.fakes import RecordingTransport, icgc_fixture_handler

LIMIT = 0.8  # T + 0,5 s con T = 0,3


def _always_fails(url):
    raise ServiceConnectionError("caída")


def _gf(handler, delay=0.0, **kwargs):
    t = RecordingTransport(handler, delay=delay)
    kwargs.setdefault("retry_base_delay", 0.05)
    kwargs.setdefault("retry_max_delay", 0.05)
    kwargs.setdefault("max_retries", 50)
    return GeoFinder(transport=t, cache_size=0, total_timeout=0.3, **kwargs), t


async def _timed(coro):
    start = time.monotonic()
    with pytest.raises(ServiceTimeoutError):
        await coro
    return time.monotonic() - start


async def test_coordinate_search_two_parallel_requests_share_budget():
    gf, t = _gf(_always_fails)
    assert await _timed(gf.find("2.17 41.38 EPSG:4326")) <= LIMIT


async def test_search_nearby_serial_requests_share_budget():
    # Primera petición (find) rápida y bien; la segunda (invers) se cuelga
    def handler(url):
        return icgc_fixture_handler(url)

    t = RecordingTransport(handler)
    gf = GeoFinder(transport=t, cache_size=0, total_timeout=0.3)
    original_get = t.get

    async def slow_reverse(url, *, timeout):
        if "/invers" in url:
            await asyncio.sleep(5)
        return await original_get(url, timeout=timeout)

    t.get = slow_reverse  # type: ignore[method-assign]
    assert await _timed(gf.search_nearby("Montserrat")) <= LIMIT


async def test_slow_transport_cut_in_find():
    gf, _ = _gf(lambda url: '{"features": []}', delay=5)
    assert await _timed(gf.find("Montserrat")) <= LIMIT


def test_sync_method_respects_budget():
    gf, _ = _gf(lambda url: '{"features": []}', delay=5)
    start = time.monotonic()
    with pytest.raises(ServiceTimeoutError):
        gf.find_sync("Montserrat")
    assert time.monotonic() - start <= LIMIT


async def test_nested_call_does_not_extend_outer_budget():
    gf, _ = _gf(lambda url: '{"features": []}', delay=5)
    with deadline_scope(0.2):
        assert await _timed(gf.find("Montserrat")) <= 0.6


async def _batch_gf():
    t = RecordingTransport(icgc_fixture_handler)
    original_get = t.get

    async def get(url, *, timeout):
        if "Lento" in url:
            await asyncio.sleep(5)
        return await original_get(url, timeout=timeout)

    t.get = get  # type: ignore[method-assign]
    return GeoFinder(transport=t, cache_size=0, total_timeout=0.3)


async def test_batch_keeps_results_and_marks_timeouts():
    gf = await _batch_gf()
    start = time.monotonic()
    responses = await gf.find_batch(["Montserrat", "Lento"], ignore_errors=True)
    assert time.monotonic() - start <= LIMIT
    by_query = {r.query: r for r in responses}
    assert by_query["Montserrat"].error is None and by_query["Montserrat"].count > 0
    assert by_query["Lento"].error


async def test_batch_without_ignore_errors_raises_timeout():
    gf = await _batch_gf()
    assert await _timed(gf.find_batch(["Montserrat", "Lento"])) <= LIMIT


async def test_each_call_gets_full_budget():
    gf, _ = _gf(lambda url: '{"features": []}', delay=0.2)
    await gf.find("Montserrat")
    await gf.find("Montserrat")  # 0,4 s en total: cada llamada tiene sus 0,3 s


async def test_without_budget_no_deadline():
    t = RecordingTransport(icgc_fixture_handler)
    gf = GeoFinder(transport=t, cache_size=0)
    assert await gf.find("Montserrat")
    assert remaining() is None


# --- deadline_scope / remaining --------------------------------------------------------------


async def test_deadline_scope_nested_takes_minimum_and_restores():
    assert remaining() is None
    with deadline_scope(10):
        outer = remaining()
        assert outer is not None and 9 < outer <= 10
        with deadline_scope(0.5):
            assert remaining() <= 0.5
        with deadline_scope(100):
            assert remaining() <= 10
        assert remaining() > 9
    assert remaining() is None


async def test_deadline_scope_none_changes_nothing():
    with deadline_scope(None):
        assert remaining() is None


async def test_deadline_propagates_to_gather_tasks():
    async def child():
        return remaining()

    with deadline_scope(1):
        values = await asyncio.gather(child(), child())
    assert all(v is not None and v <= 1 for v in values)


# --- Temporizador que vence un poco antes que el reloj (revisión previa a 3.0.0) -------------

EARLY = 0.0005  # menos que la resolución del reloj en Windows (~15 ms)


@pytest.fixture
def early_timer(monkeypatch):
    """``remaining()`` sigue dando un margen mínimo positivo cuando el plazo ya venció."""
    import geofinder._deadline as deadline_mod
    import geofinder.geofinder as gf_mod
    import geofinder.pelias as pelias_mod

    real = deadline_mod.remaining

    def fake():
        left = real()
        return left if left is None or left > EARLY else EARLY

    for mod in (deadline_mod, gf_mod, pelias_mod):
        if hasattr(mod, "remaining"):
            monkeypatch.setattr(mod, "remaining", fake)


async def test_wrapper_temporizador_adelantado_da_service_timeout(early_timer):
    from geofinder.geofinder import _with_budget

    class Slow(GeoFinder):
        @_with_budget()
        async def slow(self):
            await asyncio.sleep(1)

    gf = Slow(transport=RecordingTransport(), cache_size=0, total_timeout=0.05)
    with pytest.raises(ServiceTimeoutError):
        await gf.slow()


async def test_send_temporizador_adelantado_da_service_timeout(early_timer):
    from geofinder.pelias import PeliasClient

    client = PeliasClient(
        "https://example.invalid/",
        transport=RecordingTransport(icgc_fixture_handler, delay=1),
        total_timeout=0.05,
        max_retries=0,
    )
    with pytest.raises(ServiceTimeoutError):
        await client.geocode("Barcelona")
