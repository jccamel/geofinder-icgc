"""API síncrona: error claro con loop activo, funciona sin él (FR-003, FR-004, FR-005, SC-003)."""

import asyncio
import threading

import httpx
import pytest

from geofinder import GeoFinder, ServiceError

FEATURES = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [2.17, 41.38]},
            "properties": {
                "layer": "topo1",
                "nom": "Barcelona",
                "etiqueta": "Barcelona",
                "municipi": "Barcelona",
                "comarca": "Barcelonès",
                "id_municipi": "080193",
                "id_comarca": "13",
                "addendum": {"id_tipus": 1, "tipus": "Cap de municipi"},
            },
        }
    ],
}


@pytest.mark.filterwarnings("error::RuntimeWarning")
async def test_sync_inside_running_loop_raises_clear_error(pelias_mock):
    pelias_mock.add_response(json_data=FEATURES)
    gf = GeoFinder()

    with pytest.raises(RuntimeError, match="await"):
        gf.find_sync("Barcelona")

    # No se ha llegado a crear cliente ni a llamar al servicio
    assert pelias_mock.call_count == 0
    assert gf._icgc_client is None


def test_sync_twice_without_loop(pelias_mock):
    pelias_mock.add_response(json_data=FEATURES)
    gf = GeoFinder(cache_size=0)

    assert gf.find_sync("Barcelona")
    assert gf.find_sync("Barcelona")
    assert pelias_mock.call_count == 2


def test_sync_after_network_failure(pelias_mock):
    pelias_mock.add_response(exception=httpx.ConnectError("caído"))
    pelias_mock.add_response(json_data=FEATURES)
    gf = GeoFinder(cache_size=0, max_retries=0)

    with pytest.raises(ServiceError):
        gf.find_sync("Barcelona")

    assert gf.find_sync("Barcelona")


@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_sync_emits_no_deprecation_warning(pelias_mock):
    pelias_mock.add_response(json_data=FEATURES)
    gf = GeoFinder()

    assert gf.find_sync("Barcelona")
    assert gf.autocomplete_sync("Barc")


async def test_sync_from_thread_without_loop(pelias_mock):
    """Solo cuenta el loop del hilo actual: otro hilo sin loop puede usar la API síncrona."""
    pelias_mock.add_response(json_data=FEATURES)
    gf = GeoFinder()
    outcome: dict = {}

    def worker() -> None:
        try:
            outcome["results"] = gf.find_sync("Barcelona")
        except Exception as exc:  # pragma: no cover - solo para informar del fallo
            outcome["error"] = exc

    assert asyncio.get_running_loop() is not None
    thread = threading.Thread(target=worker)
    thread.start()
    thread.join(timeout=10)

    assert "error" not in outcome, outcome.get("error")
    assert outcome["results"]
