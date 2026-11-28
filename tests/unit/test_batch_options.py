"""find_batch y find_reverse_batch respetan tamaño y caché (FR-001, FR-002, SC-002)."""

import pytest

from geofinder import GeoFinder


def _features(n: int) -> dict:
    """Respuesta con la forma real del ICGC: n topónimos distintos."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [2.17 + i / 1000, 41.38]},
                "properties": {
                    "layer": "topo1",
                    "nom": f"Lloc {i}",
                    "etiqueta": f"Lloc {i}, Barcelona",
                    "municipi": "Barcelona",
                    "comarca": "Barcelonès",
                    "id_municipi": "080193",
                    "id_comarca": "13",
                    "addendum": {"id_tipus": 16, "tipus": "Barri"},
                },
            }
            for i in range(n)
        ],
    }


@pytest.mark.asyncio
async def test_find_batch_returns_same_results_as_find_response(pelias_mock):
    pelias_mock.add_response(json_data=_features(5))
    gf = GeoFinder()

    batch = await gf.find_batch(["Barcelona"])
    single = await gf.find_response("Barcelona", use_cache=False)

    assert batch[0].count == single.count == 5
    assert [r.nom for r in batch[0].results] == [r.nom for r in single.results]
    await gf.close()


@pytest.mark.asyncio
async def test_find_batch_use_cache_false_hits_service(pelias_mock):
    pelias_mock.add_response(json_data=_features(2))
    gf = GeoFinder()

    await gf.find_batch(["X"], use_cache=False)
    await gf.find_batch(["X"], use_cache=False)
    assert pelias_mock.call_count == 2

    pelias_mock.call_count = 0
    gf.clear_cache()
    await gf.find_batch(["Y"], use_cache=True)
    await gf.find_batch(["Y"], use_cache=True)
    assert pelias_mock.call_count == 1
    await gf.close()


@pytest.mark.asyncio
async def test_find_reverse_batch_respects_size_and_cache(pelias_mock):
    pelias_mock.add_response(json_data=_features(3))
    gf = GeoFinder()

    first = await gf.find_reverse_batch([(2.17, 41.38)], epsg=4326, size=3, use_cache=False)
    second = await gf.find_reverse_batch([(2.17, 41.38)], epsg=4326, size=3, use_cache=False)

    assert first[0].count <= 3
    assert second[0].count <= 3
    assert pelias_mock.call_count == 2
    await gf.close()


@pytest.mark.asyncio
async def test_find_batch_preserves_order_with_duplicates(pelias_mock):
    pelias_mock.add_pattern_response("A", json_data=_features(1))
    pelias_mock.add_pattern_response("B", json_data=_features(2))
    gf = GeoFinder()

    responses = await gf.find_batch(["A", "B", "A"])

    assert [r.query for r in responses] == ["A", "B", "A"]
    assert [r.count for r in responses] == [1, 2, 1]
    await gf.close()
