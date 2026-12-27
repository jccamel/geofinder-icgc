"""
GeoFinder - Geocodificador para Cataluña
=========================================

Clase principal para geocodificación usando los servicios del ICGC.
"""

import asyncio
import functools
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Concatenate, ParamSpec, TypeVar

import httpx

from . import query as _query
from ._deadline import deadline_scope, expired, remaining
from ._street_types import starts_with_street_type
from .exceptions import (
    ConfigurationError,
    CoordinateError,
    ParsingError,
    ServiceError,
    ServiceTimeoutError,
)
from .models import GeoResponse, GeoResult
from .pelias import PeliasClient
from .query import (
    AddressQuery,
    CoordinateQuery,
    ParsedQuery,
    PlacenameQuery,
    RectangleQuery,
    RoadQuery,
    parse_query,
)
from .transformations import transform_point
from .transport import HTTPTransport
from .utils.cache import AsyncLRUCache

T = TypeVar("T")
P = ParamSpec("P")
R = TypeVar("R")


def _placename_priority(result: GeoResult) -> int:
    """0 = municipio (``topo1`` con ``idTipus == 1``), 1 = otro ``topo1``, 2 = ``topo2``, 3 = resto."""
    if result.layer == "topo1":
        return 0 if result.idTipus == 1 else 1
    if result.layer == "topo2":
        return 2
    return 3


def _rank_placenames(results: list[GeoResult]) -> list[GeoResult]:
    """Ordena los resultados de topónimo por prioridad conservando el orden del ICGC.

    El ICGC devuelve ``size`` resultados por capa y en bloques (``address``, ``topo1``,
    ``topo2``), así que sin ordenar el municipio buscado queda detrás de las direcciones.
    """
    return sorted(results, key=_placename_priority)


# Los topónimos se llaman topo1/topo2 en la búsqueda directa y tops en la inversa. Desde diciembre
# de 2026 `cerca` también admite tops; se sigue traduciendo porque topo1/topo2 valen en los dos casos
_LAYER_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "invers": {"topo1": ("tops",), "topo2": ("tops",)},
    "cerca": {"tops": ("topo1", "topo2")},
}


def _layers_for(endpoint: str, layers: str) -> str:
    """Traduce los nombres de capa de topónimo al endpoint, sin duplicados y en orden."""
    aliases = _LAYER_ALIASES.get(endpoint, {})
    result: list[str] = []
    for layer in (part.strip() for part in layers.split(",") if part.strip()):
        for name in aliases.get(layer, (layer,)):
            if name not in result:
                result.append(name)
    return ",".join(result)


async def _gather_or_cancel(coros: list[Coroutine[Any, Any, None]]) -> None:
    """Como ``asyncio.gather``, pero si una falla cancela las demás antes de propagar el error."""
    tasks = [asyncio.ensure_future(c) for c in coros]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


def _with_budget(
    *, outer_wait: bool = True
) -> Callable[
    [Callable[Concatenate["GeoFinder", P], Awaitable[R]]],
    Callable[Concatenate["GeoFinder", P], Coroutine[Any, Any, R]],
]:
    """Aplica ``total_timeout`` a la llamada pública entera (research R6, feature 002).

    Abre un ámbito de plazo (que nunca amplía el de una llamada exterior) y, si
    ``outer_wait``, corta el cuerpo con ``asyncio.wait_for``. Los lotes usan
    ``outer_wait=False``: cada consulta es una llamada anidada que se corta sola, y así el lote
    conserva los resultados obtenidos a tiempo.
    """

    def decorator(
        fn: Callable[Concatenate["GeoFinder", P], Awaitable[R]],
    ) -> Callable[Concatenate["GeoFinder", P], Coroutine[Any, Any, R]]:
        @functools.wraps(fn)
        async def wrapper(self: "GeoFinder", *args: P.args, **kwargs: P.kwargs) -> R:
            if self._total_timeout is None and remaining() is None:
                return await fn(self, *args, **kwargs)
            with deadline_scope(self._total_timeout):
                if not outer_wait:
                    return await fn(self, *args, **kwargs)
                left = remaining()
                assert left is not None
                if expired():
                    raise self._budget_error()
                try:
                    return await asyncio.wait_for(fn(self, *args, **kwargs), left)
                except asyncio.TimeoutError as e:
                    if not expired():
                        raise  # TimeoutError ajeno al presupuesto
                    raise self._budget_error() from e

        return wrapper

    return decorator


class GeoFinder:
    """Geocodificador para Cataluña usando el servicio del ICGC.

    Soporta búsqueda de:
        - Topónimos (municipios, comarcas, montañas, etc.)
        - Direcciones (calle + número + municipio)
        - Coordenadas (X Y EPSG:código)
        - Rectángulos (X1 Y1 X2 Y2)
        - Carreteras (C-32 km 10)

    Example:
        gf = GeoFinder()

        # Buscar un topónimo
        results = await gf.find("Barcelona", 25831)

        # Buscar coordenadas
        results = await gf.find("430000 4580000 EPSG:25831", 25831)

        # Buscar dirección
        results = await gf.find("Barcelona, Diagonal 100", 25831)

    Attributes:
        timeout: Timeout en segundos para peticiones
        geoencoder_epsg: EPSG del geocodificador (4326 WGS84)
    """

    # Configuración del servicio
    timeout: float = 5.0
    geoencoder_epsg: int = 4326

    def __init__(
        self,
        logger: logging.Logger | None = None,
        icgc_url: str = "https://eines.icgc.cat",
        timeout: float = 5.0,
        verify_ssl: bool = True,
        cache_size: int = 128,
        cache_ttl: int = 3600,
        max_retries: int = 3,
        retry_base_delay: float = 0.5,
        retry_max_delay: float = 10.0,
        retry_on_5xx: bool = True,
        default_size: int = 10,
        http_client: httpx.AsyncClient | None = None,
        *,
        transport: HTTPTransport | None = None,
        total_timeout: float | None = None,
    ) -> None:
        """Inicializa el geocodificador.

        Args:
            logger: Logger opcional para debug
            icgc_url: URL del geocodificador ICGC
            timeout: Timeout en segundos
            verify_ssl: Verificar certificados SSL (default: True).
            cache_size: Tamaño máximo de la caché (0 para desactivar).
            cache_ttl: Tiempo de vida en segundos de la caché.
            max_retries: Número máximo de reintentos en errores transitorios.
            retry_base_delay: Delay inicial del backoff exponencial (segundos).
            retry_max_delay: Delay máximo entre reintentos (segundos).
            retry_on_5xx: Reintentar automáticamente en errores 5xx.
            default_size: Número de resultados por defecto.
            http_client: Cliente httpx.AsyncClient externo opcional. Si se proporciona,
                        permite compartir el pool de conexiones entre múltiples instancias.
                        GeoFinder NO cerrará este cliente; el usuario es responsable.
            transport: Transporte HTTP propio (``HTTPTransport``), p. ej. un adaptador sobre
                        el cliente de red del consumidor. Todas las peticiones salen por él y
                        GeoFinder no lo cierra. Incompatible con ``http_client``.
            total_timeout: Presupuesto de tiempo en segundos para cada llamada a un método
                        público de búsqueda, con todas sus peticiones (en serie o en paralelo),
                        reintentos y esperas. Al agotarse se lanza ``ServiceTimeoutError``. En
                        los lotes cubre el lote entero y las consultas que no terminan a tiempo
                        fallan como cualquier otro error de consulta. ``None``: sin límite.

        Raises:
            ConfigurationError: si se pasan ``http_client`` y ``transport`` a la vez, o si
                ``total_timeout <= 0``.
        """
        if total_timeout is not None and total_timeout <= 0:
            raise ConfigurationError(
                "total_timeout debe ser mayor que 0", details={"total_timeout": total_timeout}
            )
        if http_client is not None and transport is not None:
            raise ConfigurationError(
                "Usa 'http_client' o 'transport', no ambos: 'http_client' es un atajo para "
                "HttpxTransport(http_client)"
            )
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self._icgc_url = icgc_url
        self._icgc_client: PeliasClient | None = None
        self._external_http_client = http_client  # Almacenar cliente externo
        self._transport = transport
        self._total_timeout = total_timeout

        # Configuración de reintentos
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._retry_max_delay = retry_max_delay
        self._retry_on_5xx = retry_on_5xx
        self._default_size = default_size

        # Inicializar caché
        self._cache = AsyncLRUCache(maxsize=cache_size, ttl=cache_ttl) if cache_size > 0 else None

        # Lock para inicialización segura del cliente
        self._client_lock = asyncio.Lock()

        # Configurar logger
        if logger:
            self.log = logger
        else:
            self.log = logging.getLogger("geofinder")
            self.log.addHandler(logging.NullHandler())

    def _size(self, size: int | None) -> int:
        """Tamaño efectivo: ``None`` o ``<= 0`` → ``default_size``."""
        return size if size is not None and size > 0 else self._default_size

    def _budget_error(self) -> ServiceTimeoutError:
        return ServiceTimeoutError(
            f"Presupuesto de tiempo agotado ({self._total_timeout}s)",
            details={"total_timeout": self._total_timeout},
        )

    async def get_icgc_client(self) -> PeliasClient:
        """Obtiene el cliente Pelias del ICGC de forma segura y perezosa."""
        if self._icgc_client is None:
            async with self._client_lock:
                # Doble chequeo dentro del lock
                if self._icgc_client is None:
                    self._icgc_client = PeliasClient(
                        self._icgc_url,
                        self.timeout,
                        max_retries=self._max_retries,
                        retry_base_delay=self._retry_base_delay,
                        retry_max_delay=self._retry_max_delay,
                        retry_on_5xx=self._retry_on_5xx,
                        verify_ssl=self.verify_ssl,
                        http_client=self._external_http_client,  # Pasar cliente externo
                        transport=self._transport,
                    )
        assert self._icgc_client is not None
        return self._icgc_client

    async def _reset_client(self) -> None:
        """Resetea el cliente cerrando el anterior de forma segura."""
        async with self._client_lock:
            if self._icgc_client:
                await self._icgc_client.close()
                self._icgc_client = None

    async def close(self) -> None:
        """Cierra el cliente; la siguiente búsqueda crea uno nuevo con la misma configuración.

        Idempotente. Un ``http_client`` o ``transport`` inyectado no se cierra.
        """
        await self._reset_client()

    async def __aenter__(self) -> "GeoFinder":
        """Soporte para async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any
    ) -> None:
        """Cierra el cliente al salir del async context manager."""
        await self.close()

    def clear_cache(self) -> None:
        """Limpia la caché de resultados."""
        if self._cache is not None:
            self._cache.clear()

    def _cache_get(self, key: str) -> list[GeoResult] | None:
        """Copia de los resultados guardados: lo que haga el usuario con ella no toca la caché."""
        cached = self._cache.get(key) if self._cache is not None else None
        return None if cached is None else [r.model_copy() for r in cached]

    def _cache_set(self, key: str, results: list[GeoResult]) -> None:
        """Guarda una copia de los resultados, que siguen siendo del usuario."""
        if self._cache is not None:
            self._cache.set(key, [r.model_copy() for r in results])

    def _get_cache_key(self, method: str, *args: Any, **kwargs: Any) -> str:
        """Genera una clave única (hash) para la caché de forma robusta."""
        # Usar JSON para serializar de forma estable y evitar inyecciones de separadores
        key_data = {
            "m": method,
            "a": args,
            "k": sorted(kwargs.items())
        }
        raw_key = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(raw_key.encode()).hexdigest()

    # =========================================================================
    # API Principal
    # =========================================================================

    @_with_budget()
    async def find(self, user_text: str, default_epsg: int = 25831, size: int | None = None, use_cache: bool = True) -> list[GeoResult]:
        """Busca ubicaciones a partir de un texto.

        Detecta automáticamente el tipo de búsqueda:
            - Coordenadas: "X Y" o "X Y EPSG:código"
            - Rectángulo: "X1 Y1 X2 Y2"
            - Carretera: "C-32 km 10"
            - Dirección: "Barcelona, Diagonal 100"
            - Topónimo: cualquier otro texto

        Args:
            user_text: Texto de búsqueda
            default_epsg: EPSG por defecto para coordenadas sin especificar
            use_cache: Si es True, utiliza la caché si está disponible

        Returns:
            list[GeoResult]: Lista de resultados validados
        """
        if not isinstance(user_text, str):
            raise ParsingError(
                "El texto de búsqueda debe ser string",
                details={"received_type": type(user_text).__name__, "value": str(user_text)[:100]}
            )

        if not user_text or not user_text.strip():
            return []

        # Consultar caché
        cache_key = self._get_cache_key("find", user_text, default_epsg, size=size)
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached is not None:
                self.log.info("[CACHE_HIT] find: %s", user_text)
                return cached

        self.log.debug("[CACHE_MISS] find: %s", user_text)
        start_time = time.time()
        results = await self._find_data(user_text, default_epsg, size=self._size(size))
        elapsed = (time.time() - start_time) * 1000

        self.log.info(
            "[NETWORK_REQ] find: %s | Results: %d | Time: %.2fms",
            user_text, len(results), elapsed
        )

        # Cada búsqueda ya recorta a size; las de coordenadas y rectángulo añaden su entrada
        # propia, que no cuenta para size y no se puede perder.
        if use_cache:
            self._cache_set(cache_key, results)

        return results

    @_with_budget()
    async def find_response(self, user_text: str, default_epsg: int = 25831, size: int | None = None, use_cache: bool = True) -> GeoResponse:
        """Busca ubicaciones y devuelve un objeto GeoResponse completo.

        Args:
            user_text: Texto de búsqueda
            default_epsg: EPSG por defecto
            size: Número máximo de resultados
            use_cache: Si es True, utiliza la caché

        Returns:
            GeoResponse: Objeto con la query y los resultados validados
        """
        start_time = time.time()
        results = await self.find(user_text, default_epsg, size=size, use_cache=use_cache)
        elapsed_ms = (time.time() - start_time) * 1000
        return GeoResponse(query=user_text, results=results, count=len(results), time_ms=elapsed_ms)

    @_with_budget()
    async def find_reverse(
        self, x: float, y: float, epsg: int = 25831, layers: str = "address,tops,pk", size: int | None = None, use_cache: bool = True
    ) -> list[GeoResult]:
        """Geocodificación inversa: encuentra lugares en unas coordenadas.

        Args:
            x: Coordenada X / Longitud
            y: Coordenada Y / Latitud
            epsg: Código EPSG de las coordenadas (default: 25831)
            layers: Capas a buscar (address, tops, pk)
            size: Número máximo de resultados (usa default_size si es None)
            use_cache: Si es True, utiliza la caché

        Returns:
            list[GeoResult]: Lista de resultados validados
        """
        response = await self.find_reverse_response(x, y, epsg, layers, size, use_cache)
        return response.results

    @_with_budget()
    async def find_reverse_response(
        self, x: float, y: float, epsg: int = 25831, layers: str = "address,tops,pk", size: int | None = None, use_cache: bool = True
    ) -> GeoResponse:
        """Geocodificación inversa y devuelve un objeto GeoResponse completo."""
        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
             raise ParsingError(
                 "Las coordenadas x, y deben ser numéricas",
                 details={"x_type": type(x).__name__, "y_type": type(y).__name__}
             )

        final_size = self._size(size)
        query_text = f"{x} {y} EPSG:{epsg}"
        cache_key = self._get_cache_key("find_reverse", x, y, epsg, layers, final_size)

        if use_cache:
            start_time = time.time()
            cached = self._cache_get(cache_key)
            if cached is not None:
                self.log.info("[CACHE_HIT] find_reverse: %s", query_text)
                elapsed_ms = (time.time() - start_time) * 1000
                return GeoResponse(
                    query=query_text, results=cached, count=len(cached), time_ms=elapsed_ms
                )

        self.log.debug("[CACHE_MISS] find_reverse: %s", query_text)
        start_time = time.time()
        try:
            results = await self.find_point_coordinate_icgc(x, y, epsg, layers, size=final_size)
            elapsed = (time.time() - start_time) * 1000

            self.log.info(
                "[NETWORK_REQ] find_reverse: %s | Results: %d | Time: %.2fms",
                query_text, len(results), elapsed
            )

            if use_cache:
                self._cache_set(cache_key, results)

            elapsed_ms = (time.time() - start_time) * 1000
            return GeoResponse(query=query_text, results=results, count=len(results), time_ms=elapsed_ms)
        except Exception as e:
            self.log.exception("Find reverse error for %s: %s", query_text, e)
            # Envolver excepciones genéricas en ServiceError si no son ya GeoFinderError
            if not isinstance(e, (ParsingError, CoordinateError, ServiceError)):
                raise ServiceError(
                    f"Error en geocodificación inversa: {e}",
                    details={"query": query_text, "error_type": type(e).__name__}
                ) from e
            raise

    @_with_budget()
    async def autocomplete(self, partial_text: str, size: int | None = None, use_cache: bool = True) -> list[GeoResult]:
        """Obtiene sugerencias de autocompletado."""
        final_size = self._size(size)
        cache_key = self._get_cache_key("autocomplete", partial_text, final_size)
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached is not None:
                self.log.info("[CACHE_HIT] autocomplete: %s", partial_text)
                return cached

        self.log.debug("[CACHE_MISS] autocomplete: %s", partial_text)
        start_time = time.time()
        try:
            client = await self.get_icgc_client()
            res_dict = await client.autocomplete(partial_text, size=final_size)
            results = _rank_placenames(self._parse_icgc_response(res_dict))[:final_size]
            elapsed = (time.time() - start_time) * 1000

            self.log.info(
                "[NETWORK_REQ] autocomplete: %s | Results: %d | Time: %.2fms",
                partial_text, len(results), elapsed
            )

            if use_cache:
                self._cache_set(cache_key, results)

            return results
        except Exception as e:
            self.log.exception("Autocomplete error: %s", e)
            # Envolver excepciones genéricas en ServiceError
            if not isinstance(e, ServiceError):
                raise ServiceError(
                    f"Error en autocompletado: {e}",
                    details={"query": partial_text, "error_type": type(e).__name__}
                ) from e
            raise

    # =========================================================================
    # Detección de tipo de búsqueda
    # =========================================================================

    def parse_query(self, text: str, default_epsg: int = 25831) -> ParsedQuery:
        """Clasifica un texto de búsqueda igual que ``find`` (ver ``geofinder.parse_query``)."""
        return parse_query(text, default_epsg)

    async def _find_data(self, text: str, default_epsg: int, size: int | None = None) -> list[GeoResult]:
        """Ejecuta la búsqueda que corresponde a la clasificación de ``parse_query``."""
        final_size = self._size(size)
        q = parse_query(text, default_epsg)

        match q:
            case RectangleQuery():
                return await self._find_rectangle(
                    q.west, q.north, q.east, q.south, q.epsg, size=final_size
                )
            case CoordinateQuery():
                return await self._find_point_coordinate(q.x, q.y, q.epsg, size=final_size)
            case RoadQuery():
                return await self.find_road(q.road, q.km, size=final_size)
            case AddressQuery():
                return await self.find_address(
                    q.municipality, q.street_type, q.street, q.number, size=final_size
                )
            case PlacenameQuery():
                return await self.find_placename(q.text, size=final_size)
        raise AssertionError(f"Tipo de consulta no contemplado: {q!r}")  # pragma: no cover

    # Los detectores viven en geofinder.query (fuente única con parse_query); se mantienen
    # aquí como métodos estáticos privados con el mismo retorno que en 2.4.2 (FR-017).
    _parse_rectangle = staticmethod(_query._parse_rectangle)
    _parse_point = staticmethod(_query._parse_point)
    _parse_road = staticmethod(_query._parse_road)
    _parse_address = staticmethod(_query._parse_address)

    # =========================================================================
    # Métodos de búsqueda
    # =========================================================================

    async def _find_rectangle(
        self, west: float, north: float, east: float, south: float, epsg: int, size: int = 5
    ) -> list[GeoResult]:
        """Busca en un rectángulo de coordenadas."""
        self.log.info("Search rectangle: %s %s %s %s EPSG:%s", west, north, east, south, epsg)

        # Buscar en el punto central
        central_x = west + (east - west) / 2.0
        central_y = south + (north - south) / 2.0

        results = []
        # No añadimos el punto central aún, obtenemos la lista cruda
        point_results = await self._find_point_coordinate(central_x, central_y, epsg, add_point=False, size=size)

        # Transformar punto central y bounds a WGS84 para consistencia
        wgs_x, wgs_y = transform_point(central_x, central_y, epsg, self.geoencoder_epsg)
        wgs_west, wgs_north = transform_point(west, north, epsg, self.geoencoder_epsg)
        wgs_east, wgs_south = transform_point(east, south, epsg, self.geoencoder_epsg)

        for point_obj in point_results:
            # Crear copia con coordenadas del rectángulo (en el EPSG que toque)
            results.append(point_obj.model_copy(update={
                "west": wgs_west if wgs_west is not None else west,
                "north": wgs_north if wgs_north is not None else north,
                "east": wgs_east if wgs_east is not None else east,
                "south": wgs_south if wgs_south is not None else south
            }))

        # Añadir entrada del rectángulo
        results.append(
            GeoResult(
                nom=f"Rectangle ({west} {north} {east} {south}) EPSG:{epsg}",
                idTipus=None,
                nomTipus="Rectangle",
                nomMunicipi="",
                nomComarca="",
                x=wgs_x if wgs_x is not None else central_x,
                y=wgs_y if wgs_y is not None else central_y,
                west=wgs_west if wgs_west is not None else west,
                north=wgs_north if wgs_north is not None else north,
                east=wgs_east if wgs_east is not None else east,
                south=wgs_south if wgs_south is not None else south,
                epsg=self.geoencoder_epsg if wgs_x is not None else epsg,
            )
        )

        return results

    async def _find_point_coordinate(
        self, x: float, y: float, epsg: int, add_point: bool = True, size: int | None = None
    ) -> list[GeoResult]:
        """Busca lugares en un punto de coordenadas."""
        self.log.info("Search coordinate: %s %s EPSG:%s", x, y, epsg)

        final_size = self._size(size)
        # Dividir el size entre los dos tipos de búsqueda (direcciones y topónimos)
        size_addr = max(1, final_size // 2)
        size_tops = max(1, final_size - size_addr)

        # Ejecutar búsquedas en paralelo
        tasks = [
            self.find_point_coordinate_icgc(
                x, y, epsg, layers="address,pk", search_radius_km=0.05, size=size_addr
            ),
            self.find_point_coordinate_icgc(
                x, y, epsg, layers="tops", search_radius_km=None, size=size_tops
            )
        ]

        results_groups = await asyncio.gather(*tasks)
        all_results = results_groups[0] + results_groups[1]

        # Deduplicar resultados del ICGC
        seen_keys = set()
        results = []
        for r in all_results:
            # El ICGC no envía id: misma capa, nombre, tipo, portal y coordenadas = mismo resultado.
            # El portal cuenta: los de un rango (28-32) comparten etiqueta y punto
            key = (r.layer, r.nom, r.nomTipus, r.portal, round(r.x, 6), round(r.y, 6))

            if key not in seen_keys:
                seen_keys.add(key)
                results.append(r)
        results = results[:final_size]

        # Añadir entrada del punto
        if add_point:
            municipality = results[0].nomMunicipi if results else ""
            county = results[0].nomComarca if results else ""

            # Coordenadas en WGS84 para consistencia con los resultados del ICGC
            wgs_x, wgs_y = transform_point(x, y, epsg, self.geoencoder_epsg)

            format_str = "Punt %.2f %.2f EPSG:%s" if x > 100 else "Punt %.8f %.8f EPSG:%s"
            results.append(
                GeoResult(
                    nom=format_str % (x, y, epsg),
                    idTipus=None,
                    nomTipus="Coordenada",
                    nomMunicipi=municipality,
                    nomComarca=county,
                    x=wgs_x if wgs_x is not None else x,
                    y=wgs_y if wgs_y is not None else y,
                    epsg=self.geoencoder_epsg if wgs_x is not None else epsg,
                )
            )

        return results

    @_with_budget()
    async def find_point_coordinate_icgc(
        self,
        x: float,
        y: float,
        epsg: int,
        layers: str = "address,tops,pk",
        search_radius_km: float | None = 0.05,
        size: int = 2
    ) -> list[GeoResult]:
        """Busca en el geocodificador ICGC por coordenadas."""
        size = self._size(size)
        # Transformar a WGS84 para la consulta
        query_x, query_y = transform_point(x, y, epsg, self.geoencoder_epsg)

        if query_x is None or query_y is None:
            self.log.error("Coordinate transform error: %s %s EPSG:%s", x, y, epsg)
            raise CoordinateError(
                "Error transformando coordenadas",
                details={"x": x, "y": y, "epsg": epsg}
            )

        try:
            extra_params: dict[str, Any] = {}
            if search_radius_km:
                extra_params["boundary.circle.radius"] = search_radius_km

            client = await self.get_icgc_client()
            res_dict = await client.reverse(
                query_y, query_x, layers=_layers_for("invers", layers), size=size, **extra_params
            )
        except Exception as e:
            self.log.exception("ICGC geocoder error: %s", e)
            # Envolver excepciones genéricas en ServiceError
            if not isinstance(e, (CoordinateError, ServiceError)):
                raise ServiceError(
                    f"Error en geocodificación por coordenadas: {e}",
                    details={"x": x, "y": y, "epsg": epsg, "error_type": type(e).__name__}
                ) from e
            raise

        return self._parse_icgc_response(res_dict)[:size]

    @_with_budget()
    async def find_road(self, road: str, km: str, size: int | None = None) -> list[GeoResult]:
        """Busca un punto kilométrico de carretera."""
        self.log.info("Search road: %s km %s", road, km)
        final_size = self._size(size)

        try:
            client = await self.get_icgc_client()
            res_dict = await client.geocode(f"{road} {km}", layers="pk", size=final_size)
        except Exception as e:
            self.log.exception("Road search error: %s", e)
            if not isinstance(e, ServiceError):
                raise ServiceError(
                    f"Error en búsqueda de carretera: {e}",
                    details={"road": road, "km": km, "error_type": type(e).__name__}
                ) from e
            raise

        return self._parse_icgc_response(res_dict, default_type="Punt quilomètric")[:final_size]

    @_with_budget()
    async def find_address(
        self,
        municipality: str | None,
        street_type: str | None,
        street: str,
        number: str,
        size: int | None = None
    ) -> list[GeoResult]:
        """Busca una dirección.

        ``street_type`` se respeta siempre. Si no se indica, se busca como «Carrer», salvo que
        ``street`` ya empiece por un tipo de vía («Rambla Nova»).
        """
        self.log.info("Search address: %s, %s %s %s", municipality, street_type, street, number)
        final_size = self._size(size)

        query = f"{street} {number}"
        if street_type:
            # Limpiar puntos finales si existen (ej: "Avda." -> "Avda")
            query = f"{street_type.strip().rstrip('.')} {query}"
        elif not starts_with_street_type(street):
            query = f"Carrer {query}"
        if municipality:
            query += f", {municipality}"

        try:
            client = await self.get_icgc_client()
            res_dict = await client.geocode(query, layers="address", size=final_size)
        except Exception as e:
            self.log.exception("Address search error: %s", e)
            if not isinstance(e, ServiceError):
                raise ServiceError(
                    f"Error en búsqueda de dirección: {e}",
                    details={"query": query, "error_type": type(e).__name__}
                ) from e
            raise

        return self._parse_icgc_response(res_dict, default_type="Adreça")[:final_size]

    @_with_budget()
    async def find_placename(self, text: str, size: int | None = None) -> list[GeoResult]:
        """Busca un topónimo."""
        self.log.info("Search placename: %s", text)
        final_size = self._size(size)

        try:
            client = await self.get_icgc_client()
            res_dict = await client.geocode(text, size=final_size)
        except Exception as e:
            self.log.exception("Placename search error: %s", e)
            if not isinstance(e, ServiceError):
                raise ServiceError(
                    f"Error en búsqueda de topónimo: {e}",
                    details={"query": text, "error_type": type(e).__name__}
                ) from e
            raise

        return _rank_placenames(self._parse_icgc_response(res_dict))[:final_size]

    # =========================================================================
    # Parsing de respuestas
    # =========================================================================

    def _parse_icgc_response(self, res_dict: dict[str, Any], default_type: str | None = None) -> list[GeoResult]:
        """Convierte respuesta ICGC a formato de modelos GeoResult."""
        return [
            GeoResult.from_icgc_feature(f, self.geoencoder_epsg, default_type)
            for f in res_dict.get("features", [])
        ]

    # =========================================================================
    # Utilidades
    # =========================================================================

    def is_rectangle(self, results: list[GeoResult]) -> bool:
        """Comprueba si los resultados son de una búsqueda por rectángulo.

        Busca la entrada «Rectangle» que añade la búsqueda por rectángulo al final.
        """
        return any(r.nomTipus == "Rectangle" and r.west is not None for r in results)

    def get_rectangle(self, results: list[GeoResult]) -> tuple[float | None, float | None, float | None, float | None, int | None]:
        """Extrae coordenadas de un resultado de tipo rectángulo.

        Returns:
            tuple: (west, north, east, south, epsg)
        """
        if not results:
            return None, None, None, None, None
        r = next(
            (r for r in results if r.nomTipus == "Rectangle" and r.west is not None), results[0]
        )
        return r.west, r.north, r.east, r.south, r.epsg

    def get_point(self, results: list[GeoResult], index: int = 0) -> tuple[float, float, int]:
        """Extrae coordenadas de un resultado.

        Returns:
            tuple: (x, y, epsg)
        """
        r = results[index]
        return r.x, r.y, r.epsg

    def get_name(self, results: list[GeoResult], index: int = 0) -> str:
        """Extrae el nombre de un resultado."""
        return results[index].nom

    # =========================================================================
    # Utilidades de Procesamiento por Lote (Batch)
    # =========================================================================

    @_with_budget()
    async def search_nearby(
        self,
        place_name: str,
        radius_km: float = 1.0,
        layers: str = "address,tops,pk",
        max_results: int = 10,
        use_cache: bool = True
    ) -> list[GeoResult]:
        """Busca lugares cerca de una ubicación nombrada.

        Primero encuentra el lugar especificado, luego busca otros lugares
        en un radio determinado.

        Args:
            place_name: Nombre del lugar de referencia (ej: "Barcelona", "Montserrat")
            radius_km: Radio de búsqueda en kilómetros (default: 1.0)
            layers: Capas a buscar (address, tops, pk)
            max_results: Número máximo de resultados (None o ≤ 0 → default_size)
            use_cache: Si es True, utiliza la caché

        Returns:
            List[GeoResult]: Lista de lugares encontrados cerca de la ubicación
        """
        max_results = self._size(max_results)
        cache_key = self._get_cache_key("search_nearby", place_name, radius_km, layers, max_results)
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached is not None:
                self.log.info("[CACHE_HIT] search_nearby: %s", place_name)
                return cached

        self.log.debug("[CACHE_MISS] search_nearby: %s", place_name)

        # Primero encontrar el lugar de referencia
        reference_results = await self.find(place_name, use_cache=use_cache)
        if not reference_results:
            self.log.warning("search_nearby: No se encontró el lugar '%s'", place_name)
            return []

        # Obtener coordenadas del primer resultado
        ref_place = reference_results[0]

        # Buscar cerca de esas coordenadas
        nearby_results = await self.find_point_coordinate_icgc(
            ref_place.x, ref_place.y, ref_place.epsg,
            layers=layers,
            search_radius_km=radius_km,
            size=max_results
        )

        # Incluir el lugar de referencia al inicio y eliminar duplicados
        all_results = [ref_place] + nearby_results
        seen = set()
        unique_results = []
        for r in all_results:
            # Clave de unicidad más fuerte incluyento coordenadas redondeadas
            key = (r.nom, r.nomTipus, r.portal, round(r.x, 6), round(r.y, 6))
            if key not in seen:
                seen.add(key)
                unique_results.append(r)
        unique_results = unique_results[:max_results]

        if use_cache:
            self._cache_set(cache_key, unique_results)

        return unique_results  # type: ignore[no-any-return]

    @_with_budget(outer_wait=False)
    async def find_batch(
        self,
        queries: list[str],
        default_epsg: int = 25831,
        max_concurrency: int = 5,
        use_cache: bool = True,
        ignore_errors: bool = False,
    ) -> list[GeoResponse]:
        """Procesa múltiples búsquedas en paralelo con control de concurrencia.

        Args:
            queries: Lista de textos de búsqueda
            default_epsg: EPSG por defecto si no se especifica en la query
            max_concurrency: Número máximo de peticiones simultáneas
            use_cache: Si es True, utiliza la caché
            ignore_errors: Si es True, ignora errores individuales y devuelve respuestas vacías

        Returns:
            List[GeoResponse]: Lista de respuestas en el mismo orden que las queries
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        # Deduplicar queries para ahorrar red
        unique_queries = list(set(queries))
        query_to_response = {}

        async def _bounded_find(query: str) -> None:
            async with semaphore:
                try:
                    resp = await self.find_response(query, default_epsg, use_cache=use_cache)
                    query_to_response[query] = resp
                except Exception as e:
                    self.log.error("Batch query failed for '%s': %s", query, e)
                    query_to_response[query] = GeoResponse(
                        query=query,
                        results=[],
                        count=0,
                        error=str(e)
                    )
                    if not ignore_errors:
                        raise

        await _gather_or_cancel([_bounded_find(q) for q in unique_queries])

        # Recomponer en el orden original
        return [query_to_response[q] for q in queries]

    @_with_budget(outer_wait=False)
    async def find_reverse_batch(
        self,
        coordinates: list[tuple[float, float]],
        epsg: int = 25831,
        layers: str = "address,tops,pk",
        size: int = 5,
        max_concurrency: int = 5,
        use_cache: bool = True,
        ignore_errors: bool = False,
    ) -> list[GeoResponse]:
        """Procesa múltiples geocodificaciones inversas en paralelo con control de concurrencia.

        Args:
            coordinates: Lista de tuplas (x, y)
            epsg: Código EPSG de las coordenadas
            layers: Capas a buscar (address, tops, pk)
            size: Número máximo de resultados por coordenada
            max_concurrency: Número máximo de peticiones simultáneas
            use_cache: Si es True, utiliza la caché
            ignore_errors: Si es True, ignora errores individuales

        Returns:
            List[GeoResponse]: Lista de respuestas en el mismo orden que las coordenadas
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        # Deduplicar coordenadas
        unique_coords = list(set(coordinates))
        coords_to_response = {}

        async def _bounded_find_reverse(coords: tuple[float, float]) -> None:
            x, y = coords
            async with semaphore:
                try:
                    resp = await self.find_reverse_response(x, y, epsg, layers, size, use_cache)
                    coords_to_response[coords] = resp
                except Exception as e:
                    query_text = f"{x} {y} EPSG:{epsg}"
                    self.log.error("Batch reverse query failed for '%s': %s", query_text, e)
                    coords_to_response[coords] = GeoResponse(
                        query=query_text,
                        results=[],
                        count=0,
                        error=str(e)
                    )
                    if not ignore_errors:
                        raise

        await _gather_or_cancel([_bounded_find_reverse(c) for c in unique_coords])

        # Recomponer en el orden original
        return [coords_to_response[c] for c in coordinates]

    # =========================================================================
    # Wrappers Síncronos (para scripts simples que no usan async)
    # =========================================================================

    def find_batch_sync(
        self,
        queries: list[str],
        default_epsg: int = 25831,
        max_concurrency: int = 5,
        use_cache: bool = True,
        *,
        ignore_errors: bool = False,
    ) -> list[GeoResponse]:
        """Versión síncrona de find_batch."""
        return self._sync(  # type: ignore[no-any-return]
            self.find_batch(
                queries, default_epsg, max_concurrency, use_cache, ignore_errors=ignore_errors
            )
        )

    def find_reverse_batch_sync(
        self,
        coordinates: list[tuple[float, float]],
        epsg: int = 25831,
        layers: str = "address,tops,pk",
        size: int = 5,
        max_concurrency: int = 5,
        use_cache: bool = True,
        *,
        ignore_errors: bool = False,
    ) -> list[GeoResponse]:
        """Versión síncrona de find_reverse_batch."""
        return self._sync(  # type: ignore[no-any-return]
            self.find_reverse_batch(
                coordinates, epsg, layers, size, max_concurrency, use_cache,
                ignore_errors=ignore_errors,
            )
        )

    def _sync(self, coro: Coroutine[Any, Any, T]) -> T:
        """Ejecuta una corrutina de forma síncrona en un loop propio.

        Raises:
            RuntimeError: si el hilo actual ya ejecuta un event loop; en ese caso hay que
                usar el método asíncrono con ``await``.
        """
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass  # Sin loop en este hilo: es el caso de uso de la API síncrona
        else:
            coro.close()  # Evita el aviso «coroutine was never awaited»
            raise RuntimeError(
                "No se pueden usar métodos '_sync' dentro de un entorno asíncrono. "
                "Usa 'await' con el método asíncrono correspondiente."
            )
        return asyncio.run(self._run_then_reset(coro))

    async def _run_then_reset(self, coro: Coroutine[Any, Any, T]) -> T:
        """Espera la corrutina y cierra el cliente en el mismo loop que lo creó.

        ``asyncio.run`` cierra su loop al terminar, así que el cliente httpx y el lock creados
        en él no sirven para la siguiente llamada síncrona: se descartan aquí.
        """
        try:
            return await coro
        finally:
            client = self._icgc_client
            self._icgc_client = None
            self._client_lock = asyncio.Lock()
            if client is not None:
                await client.close()

    def find_sync(
        self, user_text: str, default_epsg: int = 25831, use_cache: bool = True, *, size: int | None = None
    ) -> list[GeoResult]:
        """Busca ubicaciones a partir de un texto (versión síncrona)."""
        return self._sync(self.find(user_text, default_epsg, size=size, use_cache=use_cache)) # type: ignore[no-any-return]

    def find_response_sync(
        self, user_text: str, default_epsg: int = 25831, use_cache: bool = True, *, size: int | None = None
    ) -> GeoResponse:
        """Busca ubicaciones y devuelve un objeto GeoResponse (versión síncrona)."""
        return self._sync(self.find_response(user_text, default_epsg, size=size, use_cache=use_cache)) # type: ignore[no-any-return]

    def find_reverse_sync(
        self, x: float, y: float, epsg: int = 25831, layers: str = "address,tops,pk", size: int = 5, use_cache: bool = True
    ) -> list[GeoResult]:
        """Geocodificación inversa (versión síncrona)."""
        return self._sync(self.find_reverse(x, y, epsg, layers, size, use_cache=use_cache)) # type: ignore[no-any-return]

    def find_reverse_response_sync(
        self, x: float, y: float, epsg: int = 25831, layers: str = "address,tops,pk", size: int = 5, use_cache: bool = True
    ) -> GeoResponse:
        """Geocodificación inversa response (versión síncrona)."""
        return self._sync(self.find_reverse_response(x, y, epsg, layers, size, use_cache=use_cache)) # type: ignore[no-any-return]

    def autocomplete_sync(self, partial_text: str, size: int = 10, use_cache: bool = True) -> list[GeoResult]:
        """Obtiene sugerencias de autocompletado (versión síncrona)."""
        return self._sync(self.autocomplete(partial_text, size, use_cache=use_cache))  # type: ignore[no-any-return]
