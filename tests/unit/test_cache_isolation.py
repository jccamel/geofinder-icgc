"""Modificar los resultados devueltos no altera los que quedan en la caché."""

import pytest

from geofinder import GeoFinder
from tests.fakes import RecordingTransport, icgc_fixture_handler

SEARCHES = {
    "find": lambda gf: gf.find("Barcelona"),
    "find_reverse": lambda gf: gf.find_reverse(2.1734, 41.3851, 4326),
    "autocomplete": lambda gf: gf.autocomplete("Barcel"),
    "search_nearby": lambda gf: gf.search_nearby("Barcelona"),
}


@pytest.mark.parametrize("search", SEARCHES.values(), ids=SEARCHES.keys())
async def test_changing_results_does_not_change_the_cache(search):
    transport = RecordingTransport(icgc_fixture_handler)
    gf = GeoFinder(transport=transport)
    first = await search(gf)
    expected = [r.model_copy() for r in first]
    requests = len(transport.calls)
    assert expected

    # Tanto los resultados recién pedidos como los que salen de la caché son del usuario
    for results in (first, await search(gf)):
        results[0].nom = "modificado"
        results.clear()

    assert await search(gf) == expected
    assert len(transport.calls) == requests  # todo salió de la caché


async def test_responses_from_cache_are_independent():
    gf = GeoFinder(transport=RecordingTransport(icgc_fixture_handler))
    first = await gf.find_reverse_response(2.1734, 41.3851, 4326)
    name = first.results[0].nom
    first.results[0].nom = "modificado"

    assert (await gf.find_reverse_response(2.1734, 41.3851, 4326)).results[0].nom == name
