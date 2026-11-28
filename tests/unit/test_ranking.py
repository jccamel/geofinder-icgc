"""Orden de los resultados de topónimo (feature 003, US1, B9)."""

import json

import pytest

from geofinder import GeoFinder, GeoResult
from geofinder.geofinder import _rank_placenames
from tests.fakes import MUNICIPIS_DIR, RecordingTransport, municipi_fixture_handler, params_of

MUNICIPIS = {
    p.stem: json.loads(p.read_text(encoding="utf-8"))["_captured"]["params"]["text"]
    for p in sorted(MUNICIPIS_DIR.glob("*.json"))
}


def _gf(name: str) -> tuple[GeoFinder, RecordingTransport]:
    transport = RecordingTransport(municipi_fixture_handler(name))
    return GeoFinder(transport=transport, cache_size=0), transport


def test_hay_diez_municipios():
    assert len(MUNICIPIS) == 10


@pytest.mark.parametrize(("slug", "nombre"), MUNICIPIS.items())
async def test_find_devuelve_el_municipio_primero(slug, nombre):
    gf, _ = _gf(slug)
    for results in (await gf.find(nombre), await gf.find_placename(nombre)):
        first = results[0]
        assert (first.nom, first.layer, first.idTipus) == (nombre, "topo1", 1)


def _r(nom: str, layer: str | None, id_tipus: int | None = None) -> GeoResult:
    return GeoResult(nom=nom, nomTipus="t", x=2.0, y=41.0, epsg=4326, layer=layer, idTipus=id_tipus)


def test_prioridades():
    results = [
        _r("a", "address"),
        _r("t2", "topo2", 1),
        _r("t1", "topo1", 3),
        _r("pk", "pk"),
        _r("mun", "topo1", 1),
        _r("none", None),
    ]
    assert [r.nom for r in _rank_placenames(results)] == ["mun", "t1", "t2", "a", "pk", "none"]


def test_orden_estable_a_igual_prioridad():
    results = [_r("b", "topo1", 1), _r("a", "topo1", 1), _r("z", "topo2"), _r("y", "topo2")]
    assert [r.nom for r in _rank_placenames(results)] == ["b", "a", "z", "y"]


def test_sin_toponimos_no_cambia():
    results = [_r("c", "address"), _r("a", "pk"), _r("b", "address")]
    assert _rank_placenames(results) == results
    assert _rank_placenames([]) == []


async def test_search_nearby_usa_el_municipio():
    gf, transport = _gf("barcelona")
    data = json.loads((MUNICIPIS_DIR / "barcelona.json").read_text(encoding="utf-8"))
    mun = next(f for f in data["features"] if f["properties"]["layer"] == "topo1")
    lon, lat = mun["geometry"]["coordinates"]

    results = await gf.search_nearby("Barcelona", radius_km=1)

    reverse = [u for u in transport.urls if "/invers" in u]
    assert reverse
    params = params_of(reverse[0])
    assert float(params["lat"]) == pytest.approx(lat)
    assert float(params["lon"]) == pytest.approx(lon)
    assert (results[0].nom, results[0].idTipus) == ("Barcelona", 1)


async def test_autocomplete_aplica_el_mismo_orden():
    transport = RecordingTransport(
        lambda url: (MUNICIPIS_DIR.parent / "autocompletado.json").read_text(encoding="utf-8")
    )
    gf = GeoFinder(transport=transport, cache_size=0)
    layers = [r.layer for r in await gf.autocomplete("Barc")]
    assert layers == sorted(layers, key=["topo1", "topo2", "address"].index)
