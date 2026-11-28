"""
GeoFinder - Geocodificador para Cataluña
=========================================

Paquete Python standalone para geocodificación usando el servicio del ICGC
(Institut Cartogràfic i Geològic de Catalunya).

API Dual (Async/Sync):
    # API Async (para batch processing con asyncio.gather)
    import asyncio
    from geofinder import GeoFinder

    async def main():
        gf = GeoFinder()
        results = await gf.find("Barcelona")
        await gf.close()

    asyncio.run(main())

    # API Sync (para scripts simples)
    from geofinder import GeoFinder

    gf = GeoFinder()
    results = gf.find_sync("Barcelona")

Tipos de búsqueda soportados:
    - Topónimos: "Montserrat", "Barcelona"
    - Coordenadas: "430000 4580000 EPSG:25831"
    - Direcciones: "Barcelona, Diagonal 100"
    - Carreteras: "C-32 km 10"

Modelos de Datos (Pydantic):
    Los resultados son objetos GeoResult validados, permitiendo acceso
    tanto por atributo (r.nom) como por clave (r['nom']).

Clasificación de consultas:
    parse_query("C-32 km 10") devuelve un RoadQuery (kind="road"). find() decide
    la búsqueda con este mismo parser.

Transporte HTTP inyectable:
    Las peticiones salen por un HTTPTransport (por defecto HttpxTransport). Para usar
    un cliente de red propio: GeoFinder(transport=mi_transporte). total_timeout limita
    cada llamada pública entera, reintentos incluidos.
"""

from .exceptions import (
    ConfigurationError,
    CoordinateError,
    GeoFinderError,
    ParsingError,
    ServiceConnectionError,
    ServiceError,
    ServiceHTTPError,
    ServiceTimeoutError,
)
from .geofinder import GeoFinder
from .models import GeoResponse, GeoResult
from .pelias import PeliasClient, PeliasConnectionError, PeliasError, PeliasTimeoutError
from .query import (
    AddressQuery,
    CoordinateQuery,
    ParsedQuery,
    PlacenameQuery,
    RectangleQuery,
    RoadQuery,
    parse_query,
)
from .transport import HTTPTransport, HttpxTransport, TransportResponse

__version__ = "3.0.0"
__author__ = "ICGC / Adapted for standalone use by Goalnefesh"
__all__ = [
    "GeoFinder",
    "PeliasClient",
    "GeoResult",
    "GeoResponse",
    # Transporte HTTP inyectable
    "HTTPTransport",
    "HttpxTransport",
    "TransportResponse",
    # Parser público de consultas
    "parse_query",
    "ParsedQuery",
    "RectangleQuery",
    "CoordinateQuery",
    "RoadQuery",
    "AddressQuery",
    "PlacenameQuery",
    # New exception hierarchy
    "GeoFinderError",
    "ConfigurationError",
    "ParsingError",
    "CoordinateError",
    "ServiceError",
    "ServiceConnectionError",
    "ServiceTimeoutError",
    "ServiceHTTPError",
    # Legacy aliases (deprecated, use new names above)
    "PeliasError",
    "PeliasTimeoutError",
    "PeliasConnectionError",
]
