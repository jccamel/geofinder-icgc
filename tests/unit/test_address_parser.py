"""Interpretación de direcciones catalanas (feature 005: FR-004 a FR-013).

Fuente: specs/005-interpretar-direcciones/contracts/address-parser.md.
"""

import json
import time
from pathlib import Path

import pydantic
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
    # Fuera de la tabla del contrato: se parece a un código de carretera («N-II»), pero no lo es
    ("Vint-i-cinc de Setembre 5, Rubí", "Vint-i-cinc de Setembre", "5", "Rubí"),
    # «I» es un numeral; la conjunción «i» sí deja la calle a medias
    ("Carrer d'Alfons I 5, Girona", "Carrer d'Alfons I", "5", "Girona"),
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


LETTER_ADDRESSES = [
    ("Rambla Llibertat 1 B, Girona", "Rambla Llibertat", "1 B", "Girona"),
    ("Rambla Llibertat 1B, Girona", "Rambla Llibertat", "1 B", "Girona"),
    ("Rambla Llibertat 1b, Girona", "Rambla Llibertat", "1 B", "Girona"),
    ("Rambla Llibertat, 1 B, Girona", "Rambla Llibertat", "1 B", "Girona"),
    ("Carrer Aragó 50B Barcelona", "Carrer Aragó", "50 B", "Barcelona"),
    # Fuera de la tabla del contrato
    ("Rambla Llibertat, 1b, Girona", "Rambla Llibertat", "1 B", "Girona"),
    ("Girona, Rambla Llibertat 1 b", "Rambla Llibertat", "1 B", "Girona"),
    ("Aragó 48-50 B, Barcelona", "Aragó", "48-50 B", "Barcelona"),
    ("Carrer Aragó 48-50b Barcelona", "Carrer Aragó", "48-50 B", "Barcelona"),
    ("Carrer de l'Olivera 7 B", "Carrer de l'Olivera", "7 B", ""),
    # Sin coma detrás, la letra separada es una preposición (FR-008)
    ("Carrer de l'Olivera 7 a Durro", "Carrer de l'Olivera", "7", "a Durro"),
]


@pytest.mark.parametrize(
    ("text", "street", "number", "municipality"),
    LETTER_ADDRESSES,
    ids=[r[0] for r in LETTER_ADDRESSES],
)
def test_number_with_letter(text, street, number, municipality):
    """Todas las formas de escribir el portal dan la del ICGC: «1 B» (FR-007)."""
    assert assert_address(text, street, number, municipality).street_type is None


# --- Código postal aparte (US4, FR-009 y FR-010) ---------------------------------------------

POSTAL_CODES = [
    ("Passeig de Gràcia 92, 08008 Barcelona", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Passeig de Gràcia 92, 08008, Barcelona", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Passeig de Gràcia 92, Barcelona 08008", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("08008 Barcelona, Passeig de Gràcia 92", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Passeig de Gràcia 92 08008 Barcelona", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Carrer Aragó 50, 08015", "Carrer Aragó", "50", "", "08015"),
    ("Rambla Llibertat 1 B, 17004 Girona", "Rambla Llibertat", "1 B", "Girona", "17004"),
    # Fuera de la tabla del contrato
    ("Passeig de Gràcia, 92, 08008 Barcelona", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Passeig de Gràcia, 92, 08008", "Passeig de Gràcia", "92", "", "08008"),
    ("Passeig de Gràcia 92, Barcelona, 08008", "Passeig de Gràcia", "92", "Barcelona", "08008"),
    ("Carrer de l'Església 1, 25528 Durro", "Carrer de l'Església", "1", "Durro", "25528"),
    ("Carrer Vila-real 3 43201 Reus", "Carrer Vila-real", "3", "Reus", "43201"),
]


@pytest.mark.parametrize(
    ("text", "street", "number", "municipality", "postal_code"),
    POSTAL_CODES,
    ids=[r[0] for r in POSTAL_CODES],
)
def test_postal_code_is_split(text, street, number, municipality, postal_code):
    q = assert_address(text, street, number, municipality)
    assert (q.street_type, q.postal_code) == (None, postal_code)


NO_POSTAL_CODE = [
    ("Carrer Aragó 50, Barcelona", "Carrer Aragó", "50", "Barcelona"),
    # Al quitarlo no queda portal: el número es ese
    ("Carrer Major 08015", "Carrer Major", "08015", ""),
    ("Carrer Major 08015, Reus", "Carrer Major", "08015", "Reus"),
    ("Carrer 11 de Setembre 08015", "Carrer 11 de Setembre", "08015", ""),
    # No es de Cataluña
    ("Calle Mayor 5, 28013 Madrid", "Calle Mayor", "5", "28013 Madrid"),
    # Dos códigos: no se sabe cuál es
    ("Carrer Major 17001, 08008 Barcelona", "Carrer Major", "17001", "08008 Barcelona"),
]


@pytest.mark.parametrize(
    ("text", "street", "number", "municipality"),
    NO_POSTAL_CODE,
    ids=[r[0] for r in NO_POSTAL_CODE],
)
def test_no_postal_code(text, street, number, municipality):
    assert assert_address(text, street, number, municipality).postal_code is None


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("430000 4580000", "coordinate"),
        ("43000 17000", "coordinate"),
        ("430000 4580000 EPSG:25831", "coordinate"),
        ("AP-7, 17001", "road"),
        ("08008 Barcelona", "placename"),
        ("Carrer Aragó, 08015 Barcelona", "placename"),
        ("Carrer Aragó 50 2n 1a, 08015 Barcelona", "placename"),
    ],
)
def test_five_digits_do_not_change_the_kind(text, kind):
    assert parse_query(text).kind == kind


def test_postal_code_is_optional_and_frozen():
    """El código que construye ``AddressQuery`` sin ``postal_code`` sigue funcionando (FR-014)."""
    q = AddressQuery(municipality="Reus", street_type=None, street="Carrer Major", number="1")
    assert q.postal_code is None
    with pytest.raises(pydantic.ValidationError):
        q.postal_code = "43201"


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
    # Una cifra con letra que no es un portal: ordinales, plantas y carreteras
    ("Carrer Aragó 50 2n, Barcelona", "placename"),
    ("Plaça 1r de Maig", "placename"),
    ("N-II 5 B, Girona", "placename"),
    ("Turó de l'Home 1706 B", "placename"),
    ("41 23 45 N, 2 10 5 E", "placename"),
]


@pytest.mark.parametrize(("text", "kind"), NOT_ADDRESSES, ids=[r[0] for r in NOT_ADDRESSES])
def test_texts_that_are_not_addresses(text, kind):
    assert parse_query(text).kind == kind


# --- Muestra de calles reales del ICGC -------------------------------------------------------


def _full_name(street: dict[str, str]) -> str:
    """«Carrer» + «de l'» + «Acàcia» → «Carrer de l'Acàcia»."""
    link = street["link"]
    separator = "" if not link or link.endswith("'") else " "
    return f"{street['type']} {link}{separator}{street['name']}"


STREETS = [
    _full_name(s)
    for s in json.loads(
        (Path(__file__).parents[1] / "fixtures" / "carrers.json").read_text(encoding="utf-8")
    )["streets"]
]


@pytest.mark.parametrize("street", STREETS)
def test_real_streets(street):
    assert_address(f"{street} 5, Girona", street, "5", "Girona")
    assert_address(f"Girona, {street} 5", street, "5", "Girona")


@pytest.mark.parametrize("street", STREETS)
def test_real_streets_with_letter(street):
    assert_address(f"{street} 5 B, Girona", street, "5 B", "Girona")


@pytest.mark.parametrize(
    "text",
    [
        "Carrer de l'Església" + " " * 5000 + "x",
        "Carrer de l'Església " + "1 " * 2500 + "'",
        "Carrer " + "l'" * 2500 + " 5 '",
        "Carrer " + "a-" * 2500,
    ],
    ids=["espacios", "números", "apóstrofos", "guiones"],
)
def test_long_texts_are_parsed_quickly(text):
    start = time.perf_counter()
    parse_query(text)
    assert time.perf_counter() - start < 1
