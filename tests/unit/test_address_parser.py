"""Interpretación de direcciones catalanas (feature 005, US2: FR-004 a FR-006, FR-012 y FR-013).

Fuente: specs/005-interpretar-direcciones/contracts/address-parser.md.
"""

import pytest

from geofinder import AddressQuery, parse_query


def assert_address(text: str, street: str, number: str, municipality: str) -> AddressQuery:
    """``text`` es una dirección con esos datos (``""``: sin municipio)."""
    q = parse_query(text)
    assert isinstance(q, AddressQuery), q
    assert (q.street, q.number, q.municipality or "") == (street, number, municipality)
    return q


# --- Textos que pasan a ser direcciones (SC-001) ---------------------------------------------

NEW_ADDRESSES = [
    ("Carrer de l'Església 1, Durro", "Carrer de l'Església", "1", "Durro"),
    ("Carrer de l’Església 1, Durro", "Carrer de l’Església", "1", "Durro"),
    ("Durro, Carrer de l'Església 1", "Carrer de l'Església", "1", "Durro"),
    ("Avinguda Paral·lel 10, Barcelona", "Avinguda Paral·lel", "10", "Barcelona"),
    ("Avinguda Paral•lel 10, Barcelona", "Avinguda Paral•lel", "10", "Barcelona"),
    ("Carrer Vila-real 3, Reus", "Carrer Vila-real", "3", "Reus"),
    ("Carretera N-340 15, Vila-seca", "Carretera N-340", "15", "Vila-seca"),
    ("Carrer Major 10 L'Hospitalet de Llobregat", "Carrer Major", "10", "L'Hospitalet de Llobregat"),
    ("Carrer de l'Olivera 7", "Carrer de l'Olivera", "7", ""),
]


@pytest.mark.parametrize(
    ("text", "street", "number", "municipality"), NEW_ADDRESSES, ids=[r[0] for r in NEW_ADDRESSES]
)
def test_catalan_spelling_is_an_address(text, street, number, municipality):
    assert assert_address(text, street, number, municipality).street_type is None


@pytest.mark.parametrize("text", ["C/ de l'Església 5, Durro", "Durro, C/ de l'Església 5", "C/ de l'Església 5 Durro"])
def test_abbreviated_type_is_split_as_before(text):
    """Con apóstrofo, ``C/`` se separa igual que en ``C/ Aragó 50, Barcelona``."""
    assert assert_address(text, "de l'Església", "5", "Durro").street_type == "C/"
