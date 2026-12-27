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


# --- Red de seguridad: ya pasaban antes de la 005 (SC-002) -----------------------------------

UNCHANGED_ADDRESSES = [
    ("Carrer Aragó 50, Barcelona", "Carrer Aragó", "50", "Barcelona"),
    ("Carrer Aragó 50 a Barcelona", "Carrer Aragó", "50", "a Barcelona"),
    ("Carrer 11 de Setembre 5, Reus", "Carrer 11 de Setembre", "5", "Reus"),
    ("Aragó 48-50, Barcelona", "Aragó", "48-50", "Barcelona"),
    ("Carrer Major s/n, Reus", "Carrer Major", "s/n", "Reus"),
    ("L'Hospitalet de Llobregat, Carrer Major 10", "Carrer Major", "10", "L'Hospitalet de Llobregat"),
    ("Carrer Major 08015", "Carrer Major", "08015", ""),
]


@pytest.mark.parametrize(
    ("text", "street", "number", "municipality"),
    UNCHANGED_ADDRESSES,
    ids=[r[0] for r in UNCHANGED_ADDRESSES],
)
def test_addresses_that_do_not_change(text, street, number, municipality):
    assert_address(text, street, number, municipality)


NOT_ADDRESSES = [
    ("Turó de l'Home 1706", "placename"),
    ("Vila-real 3", "placename"),
    ("N-II 5", "placename"),
    ("N-II 5, Girona", "placename"),
    ("C-17 23, Vic", "placename"),
    ("C-32 km 10", "road"),
    ("C-17, 23", "road"),
    ("Pic de l'Infern, Setcases", "placename"),
    ("Carrer Major, Reus", "placename"),
    ("Carrer 1 d'Octubre", "placename"),
    ("Plaça de l'U d'Octubre de 2017, Girona", "placename"),
    ("Carrer del Projecte Núm. 9", "placename"),
    ("Carrer Aragó 50 2n 1a, Barcelona", "placename"),
    # Fuera de la tabla del contrato: el número no es el portal o el municipio no lo es
    ("Girona, N-II 5", "placename"),
    ("Carretera N-340 km 1150, Vila-seca", "placename"),
    ("Carrer Aragó 48 - 50, Barcelona", "placename"),
    ("Carrer de l'Església 1, 2n 1a, Durro", "placename"),
]


@pytest.mark.parametrize(("text", "kind"), NOT_ADDRESSES, ids=[r[0] for r in NOT_ADDRESSES])
def test_texts_that_are_not_addresses(text, kind):
    assert parse_query(text).kind == kind
