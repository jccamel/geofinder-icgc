"""Desglose de la dirección en GeoResult, con respuestas reales del ICGC."""

import json
from pathlib import Path

import pytest

from geofinder import GeoFinder, GeoResult
from geofinder.models import GeoResponse
from tests.fakes import RecordingTransport, icgc_fixture_handler

FIXTURES = Path(__file__).parents[1] / "fixtures" / "icgc"
ADDRESS_FIELDS = (
    "tipusVia", "nexeVia", "nomVia", "portal", "codiPostal", "codiViaIne", "llogaret",
)


def _first_feature(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))["features"][0]


def test_reverse_address_keeps_every_part():
    r = GeoResult.from_icgc_feature(_first_feature("inversa_direccion.json"), 4326)

    assert r.tipusVia == "Carrer"
    assert r.nexeVia == "de la"
    assert r.nomVia == "Canuda"
    assert r.portal == "32"
    assert r.codiPostal == "08002"
    assert r.codiViaIne == "00684"
    assert r.llogaret == "Barcelona"
    assert r.distanciaKm == pytest.approx(0.011)


def test_direct_address_has_no_distance():
    r = GeoResult.from_icgc_feature(_first_feature("direccion.json"), 4326)

    assert (r.nomVia, r.portal, r.codiPostal) == ("Aragó", "50", "08015")
    assert r.distanciaKm is None


def test_portal_with_letter_is_kept_as_text():
    feature = _first_feature("inversa_direccion.json")
    feature["properties"]["portal"] = "1 B"

    assert GeoResult.from_icgc_feature(feature, 4326).portal == "1 B"


@pytest.mark.parametrize(
    ("prop", "placeholder", "field"),
    [
        ("portal", "", "portal"),
        ("nom_via", "", "nomVia"),
        ("nexe_via", "", "nexeVia"),
        ("codi_postal", "0", "codiPostal"),
        ("codi_postal", "00000", "codiPostal"),
        ("codi_via_ine", "00000", "codiViaIne"),
        ("codi_via_ine", "0", "codiViaIne"),
        ("llogaret", "", "llogaret"),
    ],
)
def test_icgc_placeholders_become_none(prop, placeholder, field):
    feature = _first_feature("inversa_direccion.json")
    feature["properties"][prop] = placeholder

    assert getattr(GeoResult.from_icgc_feature(feature, 4326), field) is None


def test_distance_zero_is_not_missing():
    feature = _first_feature("inversa_direccion.json")
    feature["properties"]["distancia"] = 0

    assert GeoResult.from_icgc_feature(feature, 4326).distanciaKm == 0.0


def test_reverse_toponym_has_distance_but_no_address_parts():
    r = GeoResult.from_icgc_feature(_first_feature("inversa_toponimo.json"), 4326)

    assert [getattr(r, f) for f in ADDRESS_FIELDS] == [None] * len(ADDRESS_FIELDS)
    assert r.distanciaKm == pytest.approx(0.14)


def test_road_point_has_no_address_parts():
    r = GeoResult.from_icgc_feature(_first_feature("punto_km.json"), 4326)

    assert [getattr(r, f) for f in ADDRESS_FIELDS] == [None] * len(ADDRESS_FIELDS)
    assert r.distanciaKm is None


def test_isolated_building_is_an_address_without_street():
    r = GeoResult.from_icgc_feature(_first_feature("municipis/mataro.json"), 4326)

    assert r.layer == "address"
    assert (r.tipusVia, r.nexeVia, r.nomVia, r.codiViaIne) == (None, None, None, None)
    assert (r.portal, r.codiPostal) == ("8", "17456")
    assert r.llogaret == "Veïnat de Franciac (disseminat)"


async def test_find_reverse_batch_exposes_address_parts(monkeypatch):
    payload = json.loads((FIXTURES / "inversa_direccion.json").read_text(encoding="utf-8"))

    class FakeClient:
        async def reverse(self, *args, **kwargs):
            return payload

    async with GeoFinder() as gf:
        async def fake_client():
            return FakeClient()

        monkeypatch.setattr(gf, "get_icgc_client", fake_client)
        monkeypatch.setattr(gf, "close", _noop)
        responses = await gf.find_reverse_batch([(2.1734, 41.3851)], epsg=4326, size=1)

    assert isinstance(responses[0], GeoResponse)
    assert responses[0].results[0].nomVia == "Canuda"


async def _noop() -> None:
    return None


@pytest.mark.parametrize(
    "search",
    [
        lambda gf: gf.find("2.1734 41.3851 EPSG:4326"),
        lambda gf: gf.find("2.1 41.4 2.2 41.3 EPSG:4326"),
        lambda gf: gf.search_nearby("Barcelona", layers="address"),
    ],
    ids=["coordenada", "rectangulo", "search_nearby"],
)
async def test_portals_sharing_label_and_point_are_not_duplicates(search):
    """«Carrer de la Canuda 28-32» llega como portales 32 y 30, con la misma etiqueta y punto."""
    gf = GeoFinder(transport=RecordingTransport(icgc_fixture_handler), cache_size=0)

    results = await search(gf)

    assert [r.portal for r in results if r.nomVia == "Canuda"] == ["32", "30"]


async def test_identical_addresses_are_still_deduplicated():
    def handler(url: str) -> str:
        data = json.loads(icgc_fixture_handler(url))
        data["features"] += data["features"]
        return json.dumps(data)

    gf = GeoFinder(transport=RecordingTransport(handler), cache_size=0)

    for results in (await gf.find("2.1734 41.3851 EPSG:4326"), await gf.search_nearby("Barcelona", layers="address")):
        assert [r.portal for r in results if r.nomVia == "Canuda"] == ["32", "30"]
