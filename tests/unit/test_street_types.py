"""Tipos de vía y texto que se envía al ICGC (feature 005, US1: FR-001 a FR-003).

Fuente: specs/005-interpretar-direcciones/contracts/address-parser.md.
"""

import json
from pathlib import Path

import pytest

from geofinder import GeoFinder
from geofinder._street_types import STREET_TYPES, starts_with_street_type
from tests.fakes import RecordingTransport, params_of

ICGC_TYPES: list[str] = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "carrers.json").read_text(encoding="utf-8")
)["types"]

ABBREVIATIONS = [
    "av", "avda", "avgda", "pg", "pl", "pça", "pza", "ptge", "ctra", "rda", "rbla", "trav", "urb",
]


@pytest.mark.parametrize("street_type", ICGC_TYPES)
def test_every_icgc_type_is_recognized(street_type: str):
    assert starts_with_street_type(f"{street_type} Aragó")
    assert starts_with_street_type(f"{street_type.upper()} ARAGÓ")
    assert starts_with_street_type(street_type)


@pytest.mark.parametrize("abbreviation", ABBREVIATIONS)
def test_abbreviations_with_and_without_dot(abbreviation: str):
    assert starts_with_street_type(f"{abbreviation} Aragó")
    assert starts_with_street_type(f"{abbreviation}. Aragó")
    assert starts_with_street_type(f"{abbreviation.capitalize()}.Aragó")


@pytest.mark.parametrize(
    "street",
    [
        "Cami Ral",
        "Placa Major",
        "Circumval•lació Nord",
        "Gran  Via de les Corts",
        "  Rambla Nova",
        "Calle Mayor",
        "Avenida de Roma",
        "Plaza Mayor",
        "Paseo de Gracia",
        "C/ Balmes",
        "c/Balmes",
        "C. Balmes",
    ],
)
def test_streets_with_type(street: str):
    assert starts_with_street_type(street)


@pytest.mark.parametrize(
    "street",
    [
        "Viladomat",
        "Diagonal",
        "Aragó",
        "Plats",
        "Viaplana",
        "Pla-seca",
        "Avinyó",
        "de la Rambla",
        # Tipos en castellano que en Cataluña son sobre todo nombres: no están en la lista
        "Puerto Rico",
        "Isla Cristina",
        "Casas i Amigó",
        "Campo Florido",
        "C",
        "C Balmes",
        "",
        "   ",
    ],
)
def test_streets_without_type(street: str):
    assert not starts_with_street_type(street)


def test_types_are_stored_normalized():
    """En minúscula y sin acentos: es la forma con la que se comparan."""
    assert all(t == t.lower().strip() for t in STREET_TYPES)
    assert {"cami", "placa", "carrer", "calle"} <= STREET_TYPES
    assert not {"camí", "plaça", "c"} & STREET_TYPES


# =============================================================================
# Texto que se envía al ICGC
# =============================================================================


@pytest.fixture
def transport() -> RecordingTransport:
    return RecordingTransport()


@pytest.fixture
def gf(transport: RecordingTransport) -> GeoFinder:
    return GeoFinder(transport=transport, cache_size=0)


def sent_text(transport: RecordingTransport) -> str:
    """El ``text`` de la única petición, que debe ser una búsqueda de direcciones."""
    assert len(transport.urls) == 1
    params = params_of(transport.urls[0])
    assert params["layers"] == "address"
    return params["text"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # La calle ya trae su tipo de vía: no se antepone «Carrer»
        ("Carrer Aragó 50, Barcelona", "Carrer Aragó 50, Barcelona"),
        ("Rambla Llibertat 1, Girona", "Rambla Llibertat 1, Girona"),
        ("RAMBLA LLIBERTAT 1, GIRONA", "RAMBLA LLIBERTAT 1, GIRONA"),
        ("Rambla 10, Barcelona", "Rambla 10, Barcelona"),
        ("Avda Diagonal 100, Barcelona", "Avda Diagonal 100, Barcelona"),
        ("Cami Ral 5, Mataró", "Cami Ral 5, Mataró"),
        ("Gran Via 123", "Gran Via 123"),
        ("Rambla Llibertat 1B, Girona", "Rambla Llibertat 1 B, Girona"),
        ("Passeig de Gràcia 92, 08008 Barcelona", "Passeig de Gràcia 92, Barcelona"),
        # Como en la 3.1.0
        ("C/ Balmes 1, Barcelona", "C/ Balmes 1, Barcelona"),
        ("Barcelona, Diagonal 100", "Carrer Diagonal 100, Barcelona"),
        ("Viladomat 10, Barcelona", "Carrer Viladomat 10, Barcelona"),
    ],
)
async def test_text_sent_by_find(gf, transport, text: str, expected: str):
    await gf.find(text)
    assert sent_text(transport) == expected


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (("Barcelona", None, "Carrer Aragó", "50"), "Carrer Aragó 50, Barcelona"),
        # Un tipo indicado aparte se respeta siempre, como en la 3.1.0
        (("Barcelona", "Carrer", "Aragó", "50"), "Carrer Aragó 50, Barcelona"),
        (("Barcelona", "Carrer", "Plaça del Pi", "3"), "Carrer Plaça del Pi 3, Barcelona"),
        (("Barcelona", "Avda.", "Diagonal", "100"), "Avda Diagonal 100, Barcelona"),
        # Sin tipo en ningún sitio, «Carrer», como en la 3.1.0
        ((None, None, "Aragó", "50"), "Carrer Aragó 50"),
        (("Barcelona", "", "Aragó", "50"), "Carrer Aragó 50, Barcelona"),
    ],
)
async def test_text_sent_by_find_address(gf, transport, args: tuple, expected: str):
    await gf.find_address(*args)
    assert sent_text(transport) == expected
