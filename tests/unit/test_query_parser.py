"""Parser público de consultas: única fuente de clasificación para find() (US3, SC-004).

La tabla fija lo que hacían los ``_parse_*`` de 2.4.2 (FR-016), salvo los cambios
intencionados de la feature 003 (``CHANGED_IN_003``): con números separados por espacios, la
coma entre dígitos es decimal (B13), así que ``"430000,5 4580000,5"`` pasa a ser coordenada.
"""

from unittest.mock import AsyncMock, patch

import pydantic
import pytest

from geofinder import (
    AddressQuery,
    CoordinateQuery,
    GeoFinder,
    ParsingError,
    PlacenameQuery,
    RectangleQuery,
    RoadQuery,
    parse_query,
)

# (texto, kind, campos esperados)
TABLE = [
    ("430000 4580000 EPSG:25831", "coordinate", {"x": 430000, "y": 4580000, "epsg": 25831, "epsg_explicit": True}),
    ("2.1734 41.3851 EPSG:4326", "coordinate", {"x": 2.1734, "y": 41.3851, "epsg": 4326}),
    ("EPSG:4326 2.1 41.3", "coordinate", {"x": 2.1, "y": 41.3, "epsg": 4326}),
    ("430000 4580000", "coordinate", {"epsg": 25831, "epsg_explicit": False}),
    ("430000,5 4580000,5", "coordinate", {"x": 430000.5, "y": 4580000.5, "epsg": 25831}),
    ("2,1734 41,3851 EPSG:4326", "coordinate", {"x": 2.1734, "y": 41.3851, "epsg": 4326}),
    ("EPSG:4326 2,1734 41,3851", "coordinate", {"x": 2.1734, "y": 41.3851, "epsg": 4326}),
    ("430000,5 4580000", "coordinate", {"x": 430000.5, "y": 4580000}),
    ("1.0, 42.0, 2.0, 41.0", "rectangle", {"west": 1, "north": 42, "east": 2, "south": 41}),
    ("430000,4580000", "coordinate", {"x": 430000, "y": 4580000}),
    ("2.17,41.38", "coordinate", {"x": 2.17, "y": 41.38}),
    ("430000,4580000 431000,4581000", "rectangle", {"west": 430000, "north": 4580000, "east": 431000, "south": 4581000}),
    ("2.1,41.3 2.2,41.4", "rectangle", {"west": 2.1, "north": 41.3, "east": 2.2, "south": 41.4}),
    ("2,5 41,5 EPSG:4326", "coordinate", {"x": 2.5, "y": 41.5, "epsg": 4326}),
    ("1,2,3,4", "rectangle", {"west": 1, "north": 2, "east": 3, "south": 4}),
    ("2,17,41,38 EPSG:4326", "rectangle", {"west": 2, "north": 17, "east": 41, "south": 38, "epsg": 4326}),
    ("200 100 EPSG:4326", "placename", {"text": "200 100 EPSG:4326"}),
    ("1.0 42.0 2.0 41.0", "rectangle", {"west": 1, "north": 42, "east": 2, "south": 41, "epsg": 25831, "epsg_explicit": False}),
    ("1.0 42.0 2.0 41.0 EPSG:4326", "rectangle", {"epsg": 4326, "epsg_explicit": True}),
    ("C-32 km 10", "road", {"road": "C-32", "km": "10"}),
    ("C32, 10.5", "road", {"road": "C-32", "km": "10.5"}),
    ("AP7 km 150", "road", {"road": "AP-7", "km": "150"}),
    ("Barcelona, Diagonal 100", "address", {"municipality": "Barcelona", "street_type": None, "street": "Diagonal", "number": "100"}),
    ("C/ Aragó 50, Barcelona", "address", {"municipality": "Barcelona", "street_type": "C/", "street": "Aragó", "number": "50"}),
    ("Gran Via 123", "address", {"municipality": "", "street": "Gran Via", "number": "123"}),
    ("Passeig de Gràcia s/n, Barcelona", "address", {"street": "Passeig de Gràcia", "number": "s/n"}),
    ("Balmes, 123, Barcelona", "address", {"municipality": "Barcelona", "street": "Balmes", "number": "123"}),
    ("Avda. Diagonal 100 Barcelona", "address", {"municipality": "Barcelona", "street_type": "Avda.", "street": "Diagonal"}),
    (", 10, Barcelona", "placename", {"text": ", 10, Barcelona"}),
    ("Montserrat", "placename", {"text": "Montserrat"}),
    ("Sant Cugat del Vallès", "placename", {"text": "Sant Cugat del Vallès"}),
    ("   ", "placename", {"text": "   "}),
]

KIND_TO_MODEL = {
    "rectangle": RectangleQuery,
    "coordinate": CoordinateQuery,
    "road": RoadQuery,
    "address": AddressQuery,
    "placename": PlacenameQuery,
}


@pytest.mark.parametrize(("text", "kind", "fields"), TABLE, ids=[t for t, _, _ in TABLE])
def test_parse_query_table(text, kind, fields):
    q = parse_query(text)
    assert q.kind == kind
    assert isinstance(q, KIND_TO_MODEL[kind])
    for name, value in fields.items():
        assert getattr(q, name) == value, name


def test_default_epsg_is_used_when_missing():
    q = parse_query("430000 4580000", default_epsg=23031)
    assert isinstance(q, CoordinateQuery)
    assert (q.epsg, q.epsg_explicit) == (23031, False)


def test_models_are_frozen():
    q = parse_query("Montserrat")
    with pytest.raises(pydantic.ValidationError):
        q.text = "otro"  # type: ignore[misc]


def test_non_str_is_parsing_error():
    with pytest.raises(ParsingError):
        parse_query(123)  # type: ignore[arg-type]


def test_geofinder_method_matches_function():
    gf = GeoFinder()
    for text, _, _ in TABLE:
        assert gf.parse_query(text, default_epsg=23031) == parse_query(text, default_epsg=23031)


# --- Clasificación de 2.4.2 (referencia independiente, FR-016) -------------------------------


def _kind_2_4_2(text: str) -> str:
    """Orden y condiciones de ``GeoFinder._find_data`` en 2.4.2, sobre los ``_parse_*``."""
    if all(c is not None for c in GeoFinder._parse_rectangle(text)[:4]):
        return "rectangle"
    x, y, _ = GeoFinder._parse_point(text)
    if x is not None and y is not None:
        return "coordinate"
    road, km = GeoFinder._parse_road(text)
    if road is not None and km is not None:
        return "road"
    municipality, _, street, number = GeoFinder._parse_address(text)
    if (municipality and street and number) or (street and number):
        return "address"
    return "placename"


# Cambios de clasificación intencionados (feature 003, contracts/behaviour-changes.md)
CHANGED_IN_003 = {"430000,5 4580000,5", "2,5 41,5 EPSG:4326"}


@pytest.mark.parametrize("text", [t for t, _, _ in TABLE if t not in CHANGED_IN_003])
def test_same_kind_as_2_4_2(text):
    assert parse_query(text).kind == _kind_2_4_2(text)


@pytest.mark.parametrize("text", sorted(CHANGED_IN_003))
def test_changed_in_003_differs_from_2_4_2(text):
    assert parse_query(text).kind != _kind_2_4_2(text)


# --- find() ejecuta lo que dice el parser (SC-004) -------------------------------------------

DISPATCH = {
    "rectangle": "_find_rectangle",
    "coordinate": "_find_point_coordinate",
    "road": "find_road",
    "address": "find_address",
    "placename": "find_placename",
}


@pytest.mark.parametrize("text", [t for t, _, _ in TABLE if t.strip()])
async def test_find_dispatches_on_parsed_kind(text):
    gf = GeoFinder(cache_size=0)
    q = parse_query(text)
    mocks = {name: AsyncMock(return_value=[]) for name in DISPATCH.values()}
    with patch.multiple(gf, **mocks):
        await gf.find(text, size=7)
    called = [name for name, m in mocks.items() if m.await_count]
    assert called == [DISPATCH[q.kind]]
    args = mocks[DISPATCH[q.kind]].await_args
    if isinstance(q, RectangleQuery):
        assert args.args == (q.west, q.north, q.east, q.south, q.epsg)
    elif isinstance(q, CoordinateQuery):
        assert args.args == (q.x, q.y, q.epsg)
    elif isinstance(q, RoadQuery):
        assert args.args == (q.road, q.km)
    elif isinstance(q, AddressQuery):
        assert args.args == (q.municipality, q.street_type, q.street, q.number)
    else:
        assert args.args == (q.text,)
    assert args.kwargs == {"size": 7}
