"""
Parser público de consultas.

``parse_query`` clasifica un texto de búsqueda en uno de cinco tipos (rectángulo, coordenada,
carretera, dirección o topónimo) y extrae sus datos. ``GeoFinder.find`` decide qué búsqueda
ejecutar a partir de este mismo resultado, así que la clasificación y la búsqueda nunca
discrepan.

Example:
    >>> from geofinder import parse_query
    >>> q = parse_query("C-32 km 10")
    >>> q.kind, q.road, q.km
    ('road', 'C-32', '10')
"""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ._street_types import starts_with_street_type
from .exceptions import ParsingError

__all__ = [
    "AddressQuery",
    "CoordinateQuery",
    "ParsedQuery",
    "PlacenameQuery",
    "RectangleQuery",
    "RoadQuery",
    "parse_query",
]


class _Query(BaseModel):
    model_config = ConfigDict(frozen=True)


class RectangleQuery(_Query):
    """Rectángulo de coordenadas: ``X1 Y1 X2 Y2 [EPSG:código]``."""

    kind: Literal["rectangle"] = "rectangle"
    west: float
    north: float
    east: float
    south: float
    epsg: int
    epsg_explicit: bool = Field(description="True si el EPSG venía en el texto")


class CoordinateQuery(_Query):
    """Punto de coordenadas: ``X Y [EPSG:código]``."""

    kind: Literal["coordinate"] = "coordinate"
    x: float
    y: float
    epsg: int
    epsg_explicit: bool = Field(description="True si el EPSG venía en el texto")


class RoadQuery(_Query):
    """Punto kilométrico de carretera: ``C-32 km 10``."""

    kind: Literal["road"] = "road"
    road: str = Field(description="Carretera normalizada, p. ej. 'C-32'")
    km: str = Field(description="Punto kilométrico como texto, p. ej. '10.5'")


class AddressQuery(_Query):
    """Dirección postal: ``Barcelona, Diagonal 100``."""

    kind: Literal["address"] = "address"
    municipality: str | None = Field(description="Municipio; '' o None si no se detectó")
    street_type: str | None = Field(description="Tipo de vía tal como aparece (p. ej. 'C/')")
    street: str
    number: str = Field(description="Número, con letra si la hay ('1 B'), o 's/n'")
    postal_code: str | None = Field(
        default=None, description="Cinco cifras; empieza por 08, 17, 25 o 43"
    )


class PlacenameQuery(_Query):
    """Topónimo o cualquier texto sin formato reconocido."""

    kind: Literal["placename"] = "placename"
    text: str


ParsedQuery = Annotated[
    RectangleQuery | CoordinateQuery | RoadQuery | AddressQuery | PlacenameQuery,
    Field(discriminator="kind"),
]
"""Resultado de ``parse_query``: uno de los cinco modelos, discriminado por ``kind``."""


def parse_query(text: str, default_epsg: int = 25831) -> ParsedQuery:
    """Clasifica un texto de búsqueda igual que ``GeoFinder.find``.

    Orden de prioridad: rectángulo, coordenada, carretera, dirección y, si nada encaja,
    topónimo.

    Args:
        text: Texto de búsqueda.
        default_epsg: EPSG para coordenadas o rectángulos sin ``EPSG:`` en el texto.

    Returns:
        ParsedQuery: el modelo del tipo detectado.

    Raises:
        ParsingError: si ``text`` no es ``str``.
    """
    if not isinstance(text, str):
        raise ParsingError(
            "El texto de búsqueda debe ser string",
            details={"received_type": type(text).__name__, "value": str(text)[:100]},
        )

    numeric = _decimal_commas(text)
    west, north, east, south, epsg = _parse_rectangle(numeric)
    if west is not None and north is not None and east is not None and south is not None:
        return RectangleQuery(
            west=west, north=north, east=east, south=south,
            epsg=epsg or default_epsg, epsg_explicit=bool(epsg),
        )

    x, y, epsg = _parse_point(numeric)
    if x is not None and y is not None:
        return CoordinateQuery(x=x, y=y, epsg=epsg or default_epsg, epsg_explicit=bool(epsg))

    road, km = _parse_road(text)
    if road is not None and km is not None:
        return RoadQuery(road=road, km=km)

    return _address_with_postal_code(text) or _address(text) or PlacenameQuery(text=text)


_EPSG = re.compile(r"EPSG:\d+", re.IGNORECASE)
_SPACE_BETWEEN_NUMBERS = re.compile(r"\d\s+[+-]?\d")
_COMMA_BETWEEN_DIGITS = re.compile(r"(?<=\d),(?=\d)")
_COMMA_NUMBER = re.compile(r"(\d+),(\d+)")


def _decimal_commas(text: str) -> str:
    """Convierte en punto la coma decimal cuando los números van separados por espacios.

    ``"430000,5 4580000,5"`` → ``"430000.5 4580000.5"``. El texto no cambia (las comas separan
    números, como en 2.4.2) si:

    - ya usa punto decimal (``"2.1,41.3 2.2,41.4"``);
    - no hay espacios entre números (``"430000,4580000"``, ``"1,2,3,4"``);
    - alguna coma deja detrás más cifras que delante (``"430000,4580000 431000,4581000"``):
      eso no es una parte decimal, son dos números.

    El ``EPSG:nnnn`` no cuenta para decidirlo. Solo se aplica antes de los detectores de
    rectángulo y punto.
    """
    numbers = _EPSG.sub("", text)
    if "." in numbers or not _SPACE_BETWEEN_NUMBERS.search(numbers):
        return text
    for integer, fraction in _COMMA_NUMBER.findall(numbers):
        if len(fraction) > len(integer):
            return text
    return _COMMA_BETWEEN_DIGITS.sub(".", text)


# =============================================================================
# Detectores (los mismos de GeoFinder._parse_* en 2.4.2)
# =============================================================================


def _parse_rectangle(text: str) -> tuple[float | None, float | None, float | None, float | None, int | None]:
    """Detecta un rectángulo de coordenadas en el texto.

    Formatos aceptados:
        - X1 Y1 X2 Y2
        - EPSG:código X1 Y1 X2 Y2
        - X1 Y1 X2 Y2 EPSG:código
    """
    # Expresión regular mejorada para permitir comas o múltiples espacios
    expression = r"^\s*(?:EPSG:(\d+)\s+)?([+-]?[0-9]*[.,]?[0-9]+)[\s,]+([+-]?[0-9]*[.,]?[0-9]+)[\s,]+([+-]?[0-9]*[.,]?[0-9]+)[\s,]+([+-]?[0-9]*[.,]?[0-9]+)\s*(?:\s+EPSG:(\d+))?\s*$"
    found = re.search(expression, text, re.IGNORECASE)

    if found:
        epsg1, west, north, east, south, epsg2 = found.groups()
        w = float(west.replace(",", "."))
        n = float(north.replace(",", "."))
        e = float(east.replace(",", "."))
        s = float(south.replace(",", "."))
        epsg = int(epsg1 or epsg2) if (epsg1 or epsg2) else None

        # Validación básica de plausibilidad si es WGS84
        if epsg == 4326:
            if not (-180 <= w <= 180 and -180 <= e <= 180 and -90 <= n <= 90 and -90 <= s <= 90):
                return None, None, None, None, None

        return w, n, e, s, epsg
    return None, None, None, None, None

def _parse_point(text: str) -> tuple[float | None, float | None, int | None]:
    """Detecta coordenadas de un punto en el texto.

    Formatos aceptados:
        - X Y
        - EPSG:código X Y
        - X Y EPSG:código
    """
    # Expresión regular mejorada para permitir comas o múltiples espacios
    expression = r"^\s*(?:EPSG:(\d+)\s+)?([+-]?[0-9]*[.,]?[0-9]+)[\s,]+([+-]?[0-9]*[.,]?[0-9]+)(?:\s+EPSG:(\d+))?\s*$"
    found = re.search(expression, text, re.IGNORECASE)

    if found:
        epsg1, x, y, epsg2 = found.groups()
        fx = float(x.replace(",", "."))
        fy = float(y.replace(",", "."))
        epsg = int(epsg1 or epsg2) if (epsg1 or epsg2) else None

        # Validación básica de plausibilidad si es WGS84
        if epsg == 4326:
            if not (-180 <= fx <= 180 and -90 <= fy <= 90):
                return None, None, None

        return fx, fy, epsg
    return None, None, None

def _parse_road(text: str) -> tuple[str | None, str | None]:
    """Detecta una carretera y kilómetro.

    Formatos aceptados:
        - C-32 km 10
        - C32, 10.5
        - AP7 km 150
    """
    # Soporte para kilómetros decimales
    expression = r"^\s*([A-Za-z]+)-*(\d+)\s*(?:(?:km)|,|\s)\s*(\d*[.,]?\d+)\s*$"
    found = re.search(expression, text, re.IGNORECASE)

    if found:
        road, road_number, km = found.groups()
        return f"{road}-{road_number}", km.replace(",", ".")
    return None, None

def _parse_address(text: str) -> tuple[str | None, str | None, str | None, str | None]:
    """Detecta una dirección de forma robusta.

    Formatos aceptados:
        - Barcelona, Diagonal 100
        - C/ Aragó 50, Barcelona
        - Gran Via 123
        - Passeig de Gràcia s/n, Barcelona
    """
    # Limpieza previa
    text = text.strip()

    # 1. Intentar formato con comas (más fiable)
    # Formato: [Municipio], [Tipo] Calle [Num], [Municipio]
    # O: [Calle], [Num], [Municipio]
    parts = [p.strip() for p in text.split(",")]

    # Regex comunes
    addr_regex = r"^([\w\s./]+)\s+(\d+[\d-]*|[Ss]/[Nn])$"
    type_regex = r"^([\w]{1,4}[./])\s*(.*)$"
    num_only_regex = r"^(\d+[\d-]*|[Ss]/[Nn])$"

    if len(parts) >= 3:
        # Caso: Calle, Num, Municipio
        if re.match(num_only_regex, parts[1], re.IGNORECASE):
            street_full = parts[0]
            type_match = re.search(type_regex, street_full)
            if type_match:
                return parts[2], type_match.group(1), type_match.group(2).strip(), parts[1]
            return parts[2], None, street_full.strip(), parts[1]

    if len(parts) >= 2:
        # Caso: Calle Num, Municipio
        found = re.search(addr_regex, parts[0], re.IGNORECASE)
        if found:
            street_full, number = found.groups()
            type_match = re.search(type_regex, street_full)
            if type_match:
                return parts[1], type_match.group(1), type_match.group(2).strip(), number
            return parts[1], None, street_full.strip(), number

        # Caso: Municipio, Calle Num
        found = re.search(addr_regex, parts[1], re.IGNORECASE)
        if found:
            street_full, number = found.groups()
            type_match = re.search(type_regex, street_full)
            if type_match:
                return parts[0], type_match.group(1), type_match.group(2).strip(), number
            return parts[0], None, street_full.strip(), number

    # 2. Formato sin comas (heuristic)
    # Regex: [Tipo] [Calle...] [Num/S/N] [Municipio...]
    # Asumimos que el número o s/n es el separador entre calle y municipio
    heuristic_regex = r"^(?:([\w]{1,4}[./])\s+)?([\w\s]{3,})\s+(\d+[\d-]*|[Ss]/[Nn])(?:\s+([\w\s]{3,}))?$"
    found = re.search(heuristic_regex, text, re.IGNORECASE)
    if found:
        stype, street, number, municipality = found.groups()
        return (municipality or "").strip(), stype, street.strip(), number

    return None, None, None, None


# =============================================================================
# Direcciones con ortografía catalana (feature 005)
# =============================================================================

_NUMBER = r"\d+[\d-]*|[Ss]/[Nn]"
_LETTERED_NUMBER = re.compile(r"(\d+(?:-\d+)*)\s?([A-Za-z])")  # «1B», «1 b», «48-50 B»
_SIGNS = "'’·•-"

# Los patrones de _parse_address, con más signos en la calle y el municipio y el portal con letra.
# Sin coma, una letra separada solo cuenta al final: en «50 a Durro» es una preposición (FR-008).
_STREET = rf"[\w\s./{_SIGNS}]+"
_STREET_AND_NUMBER = re.compile(rf"({_STREET})\s+({_NUMBER}|{_LETTERED_NUMBER.pattern})")
_ADDRESS_WITHOUT_COMMA = re.compile(
    rf"((?:\w{{1,4}}[./]\s+)?[\w\s{_SIGNS}]{{3,}})"
    rf"\s+({_NUMBER}|\d+(?:-\d+)*(?:[A-Za-z]|\s[A-Za-z]$))"
    rf"(?:\s+([\w\s{_SIGNS}]{{3,}}))?"
)
_ABBREVIATED_TYPE = re.compile(r"(\w{1,4}[./])\s*(.*)")

# Guardas (research R4): sin ellas, «N-II 5, Girona» o «Carrer 1 d'Octubre» serían direcciones
_ROAD_CODE = re.compile(r"[a-z]{1,4}(?:\s?-\s?(?:\d|[ivx]+(?![\w-]))|\d)", re.IGNORECASE)
_UNFINISHED_STREET = re.compile(
    # «i» solo en minúscula: «Alfons I» es un nombre completo
    r"(?:^|\s)(?:(?i:de|dels?|la|les|els?|en|km|pk|n[úu]m|n[úu]mero|nº)\.?|i|y)$|['’]$"
)
_STARTS_WITH_LINK = re.compile(r"(?:de|dels?|i|y)\s|d['’]", re.IGNORECASE)


def _is_plausible_street(street: str) -> bool:
    """Descarta carreteras y calles cuyo número no es el portal."""
    last_word = street.split()[-1]
    return not (
        _ROAD_CODE.match(street)
        or _UNFINISHED_STREET.search(street)
        or last_word[0].isdigit()
        or not any(c.isalpha() for c in last_word)
    )


def _is_plausible_municipality(municipality: str) -> bool:
    """Vacío, o un nombre que empieza por letra y no por un nexo («d'Octubre»)."""
    return not municipality or (
        municipality[0].isalpha() and not _STARTS_WITH_LINK.match(municipality)
    )


def _normalize_number(number: str) -> str:
    """Portal con letra como lo escribe el ICGC: «1B» y «1 b» → «1 B». El resto no cambia."""
    found = _LETTERED_NUMBER.fullmatch(number)
    return f"{found[1]} {found[2].upper()}" if found else number


def _parse_address_extended(text: str) -> tuple[str | None, str | None, str | None, str | None]:
    """Detecta direcciones con signos en la calle o el municipio, o con letra en el portal.

    Se usa solo si ``_parse_address`` no reconoce el texto, y devuelve lo mismo: municipio, tipo
    de vía abreviado, calle y número. Admite apóstrofo, punto volado y guion.

    Formatos aceptados:
        - Carrer de l'Església 1, Durro
        - Durro, Carrer de l'Església 1
        - Rambla Llibertat 1 B, Girona (también 1B, 1b)
        - Rambla Llibertat, 1 B, Girona
        - Carrer Major 10 L'Hospitalet de Llobregat (sin coma, solo si empieza por un tipo de vía)
    """
    # Juntar los espacios evita un coste cuadrático con textos largos
    parts = [" ".join(part.split()) for part in text.split(",")]

    if len(parts) == 1:
        found = _ADDRESS_WITHOUT_COMMA.fullmatch(parts[0])
        if not found or not starts_with_street_type(parts[0]):
            return None, None, None, None
        street, number, municipality = found[1], found[2], found[3] or ""
    elif (
        len(parts) >= 3
        and _LETTERED_NUMBER.fullmatch(parts[1])
        and re.fullmatch(_STREET, parts[0])
    ):
        street, number, municipality = parts[:3]
    elif found := _STREET_AND_NUMBER.fullmatch(parts[0]):
        street, number, municipality = found[1], found[2], parts[1]
    elif found := _STREET_AND_NUMBER.fullmatch(parts[1]):
        street, number, municipality = found[1], found[2], parts[0]
    else:
        return None, None, None, None

    street = street.strip()
    if not street or not _is_plausible_street(street) or not _is_plausible_municipality(municipality):
        return None, None, None, None

    number = _normalize_number(number)
    if abbreviated := _ABBREVIATED_TYPE.fullmatch(street):
        return municipality, abbreviated[1], abbreviated[2], number
    return municipality, None, street, number


def _address(text: str) -> AddressQuery | None:
    """Dirección según el patrón de 2.4.2 o, si no encaja, el ampliado."""
    for parse in (_parse_address, _parse_address_extended):
        municipality, street_type, street, number = parse(text)
        if street and number:
            return AddressQuery(
                municipality=municipality, street_type=street_type, street=street, number=number
            )
    return None


# Código postal de Cataluña suelto: ni parte de otro número o palabra, ni un «EPSG:25831»
_POSTAL_CODE = re.compile(r"(?<![\w.:-])(?:08|17|25|43)\d{3}(?![\w-]|\.\d)")


def _address_with_postal_code(text: str) -> AddressQuery | None:
    """Dirección con un código postal, que se separa del resto (research R6).

    ``None`` si no hay exactamente uno o si, al quitarlo, no queda una dirección con portal
    («Carrer Major 08015», «Carrer 11 de Setembre 08015»).
    """
    codes = _POSTAL_CODE.findall(text)
    if len(codes) != 1:
        return None

    parts = [" ".join(_POSTAL_CODE.sub(" ", part).split()) for part in text.split(",")]
    # «92, 08008, Barcelona» → «92, Barcelona»; al final, la parte vacía es el municipio que falta
    parts = [part for part in parts[:-1] if part] + parts[-1:]

    address = _address(", ".join(parts))
    if address is None or _STARTS_WITH_LINK.match(address.municipality or ""):
        return None
    return address.model_copy(update={"postal_code": codes[0]})
