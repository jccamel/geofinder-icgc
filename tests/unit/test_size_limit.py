"""`size` es un máximo en todos los métodos públicos (feature 003, US2, B8)."""

import pytest

from geofinder import GeoFinder
from tests.fakes import RecordingTransport, layered_handler, municipi_fixture_handler, params_of

SIZE = 4
DEFAULT = 6


@pytest.fixture
def transport():
    return RecordingTransport(layered_handler())


@pytest.fixture
def gf(transport):
    return GeoFinder(transport=transport, cache_size=0, default_size=DEFAULT)


async def test_metodos_publicos_devuelven_como_mucho_size(gf):
    calls = {
        "autocomplete": gf.autocomplete("Barc", size=SIZE),
        "find_placename": gf.find_placename("Barcelona", size=SIZE),
        "find_road": gf.find_road("C-32", "10", size=SIZE),
        "find_address": gf.find_address("Barcelona", "Carrer", "Aragó", "50", size=SIZE),
        "find_point_coordinate_icgc": gf.find_point_coordinate_icgc(
            2.17, 41.38, 4326, layers="address,tops,pk", size=SIZE
        ),
        "find_reverse": gf.find_reverse(2.17, 41.38, 4326, size=SIZE),
        "find": gf.find("Barcelona", size=SIZE),
    }
    for name, call in calls.items():
        results = await call
        assert 0 < len(results) <= SIZE, name
    response = await gf.find_reverse_response(2.17, 41.38, 4326, size=SIZE)
    assert 0 < response.count <= SIZE


@pytest.mark.parametrize("size", [None, 0, -1])
async def test_size_no_positivo_usa_default_size(gf, transport, size):
    calls = [
        gf.autocomplete("Barc", size=size),
        gf.find_placename("Barcelona", size=size),
        gf.find_road("C-32", "10", size=size),
        gf.find_address("Barcelona", "Carrer", "Aragó", "50", size=size),
        gf.find_reverse(2.17, 41.38, 4326, size=size),
        gf.find("Barcelona", size=size),
    ]
    for call in calls:
        transport.calls.clear()
        results = await call
        assert len(results) == DEFAULT
        assert int(params_of(transport.urls[0])["size"]) == DEFAULT


@pytest.mark.parametrize(
    ("text", "own_type"),
    [("430000 4580000", "Coordenada"), ("1.0 42.0 2.0 41.0 EPSG:4326", "Rectangle")],
)
async def test_find_por_coordenadas_conserva_la_entrada_propia(gf, text, own_type):
    results = await gf.find(text, size=SIZE)
    assert results[-1].nomTipus == own_type
    assert len(results[:-1]) <= SIZE


async def test_search_nearby_como_mucho_max_results(gf):
    results = await gf.search_nearby("Barcelona", max_results=3)
    assert 0 < len(results) <= 3


async def test_find_size_3_devuelve_los_de_mayor_prioridad():
    gf = GeoFinder(transport=RecordingTransport(municipi_fixture_handler("barcelona")), cache_size=0)
    results = await gf.find("Barcelona", size=3)
    assert len(results) == 3
    assert (results[0].nom, results[0].idTipus) == ("Barcelona", 1)
    assert all(r.layer != "address" for r in results)


@pytest.mark.parametrize("text", ["430000 4580000", "1.0 42.0 2.0 41.0 EPSG:4326"])
async def test_find_por_coordenadas_size_1(gf, text):
    # Dos peticiones en paralelo (direcciones y topónimos): juntas no pasan de size
    results = await gf.find(text, size=1)
    assert len(results[:-1]) <= 1


@pytest.mark.parametrize("max_results", [0, -1])
async def test_search_nearby_max_results_no_positivo_usa_default_size(gf, max_results):
    results = await gf.search_nearby("Barcelona", max_results=max_results)
    assert 0 < len(results) <= DEFAULT
