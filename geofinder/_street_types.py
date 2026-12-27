"""
Tipos de vía: lista única y detección al principio de una calle.

La usan ``GeoFinder.find_address`` (para no anteponer «Carrer» a una calle que ya trae su tipo) y
el análisis de direcciones de ``query.py``.
"""

import re
import unicodedata

# Todos los del ICGC (campo ``tipvia`` de la API Territorial, incluidos los araneses).
# tests/unit/test_street_types.py comprueba que no falta ninguno de tests/fixtures/carrers.json.
_ICGC = """
acces, apartaments, autopista, autovia, avenguda, avinguda, baishada, baixada, barranc, barri,
blocs, calçada, cami, cami antic, cami vell, camin, camp, carrer, carrerada, carrero, carreron,
carretera, carretera antiga, cases, cinturo, circumval·lacio, colonia, complex, corralo, corredor,
corriol, costa, davallada, dic, disseminat, drecera, eix, era, escala, escales, escullera, espigo,
glorieta, gran via, grop, grup, illa, jardi, jardins, lloc, mirador, moll, muralla, nus, paratge,
parc, partida, pas, passadis, passatge, passeg, passeig, passera, pati, pista, pla, plaça, placeta,
platja, poligon, poligon industrial, pont, port, portal, prolongacio, pujada, raco, ramal, rambla,
rambleta, rasa, raval, rial, riera, ronda, rotonda, sector, torrent, trauessa, travessera,
travessia, tunel, urbanitzacio, urbanizacion, veinat, via, viaducte, vial, zona
"""

# Equivalentes en castellano. Faltan a propósito «campo», «casas», «isla» y «puerto»: en los datos
# del ICGC solo aparecen como nombre («Carrer Puerto Rico», «Carrer Isla Cristina»).
_SPANISH = """
acceso, apartamentos, avenida, bajada, barranco, barrio, bloque, bloques, calle, callejon, calzada,
camino, cinturon, circunvalacion, complejo, cuesta, dique, diseminado, eje, escalera, escaleras,
espigon, grupo, jardin, jardines, lugar, muelle, nudo, paraje, parque, pasadizo, pasaje, pasarela,
paseo, paso, patio, playa, plaza, plazoleta, plazuela, poligono, prolongacion, puente, rincon,
subida, torrente, travesia, viaducto
"""

# Se admiten con punto o sin él. La «C» suelta no está: hay calles llamadas «A», «B» o «C».
_ABBREVIATIONS = "av, avda, avgda, ctra, pça, pg, pl, ptge, pza, rbla, rda, trav, urb"


def _normalize(text: str) -> str:
    """Minúsculas, sin acentos y con el punto volado ``·`` en lugar de ``•``."""
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("•", "·"))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


STREET_TYPES: frozenset[str] = frozenset(
    " ".join(_normalize(name).split())
    for names in (_ICGC, _SPANISH, _ABBREVIATIONS)
    for name in names.split(",")
)
"""Tipos de vía y abreviaturas, en minúscula y sin acentos."""

# Palabra completa (o abreviatura con punto) al principio; además, ``c/`` y ``c.``
_STARTS_WITH_TYPE = re.compile(
    r"\s*(?:(?:"
    + "|".join(re.escape(t).replace(r"\ ", r"\s+") for t in sorted(STREET_TYPES))
    + r")(?:\.|\s|$)|c[/.])"
)


def starts_with_street_type(street: str) -> bool:
    """Indica si la calle ya empieza por un tipo de vía («Rambla Nova», «Avda. Diagonal»).

    No distingue mayúsculas ni acentos y solo cuenta la palabra completa: «Plats» no es «Pl».
    """
    return _STARTS_WITH_TYPE.match(_normalize(street)) is not None
