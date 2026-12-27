"""Tipos de vía y texto que se envía al ICGC (feature 005, US1: FR-001 a FR-003).

Fuente: specs/005-interpretar-direcciones/contracts/address-parser.md.
"""

import json
from pathlib import Path

import pytest

from geofinder._street_types import STREET_TYPES, starts_with_street_type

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
