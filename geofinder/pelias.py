"""
Cliente para servidores Pelias (API de geocodificación)
"""

import asyncio
import json
import logging
import random
from typing import Any

import httpx

from ._deadline import deadline_scope, expired, remaining
from .exceptions import (
    ConfigurationError,
    ServiceConnectionError,
    ServiceError,
    ServiceHTTPError,
    ServiceTimeoutError,
)
from .transport import HTTPTransport, HttpxTransport, TransportResponse

# Aliases para compatibilidad hacia atrás (deprecated)
PeliasError = ServiceError
PeliasConnectionError = ServiceConnectionError
PeliasTimeoutError = ServiceTimeoutError


class _BudgetExhausted(Exception):
    """Señal interna: se agotó el presupuesto de tiempo (``total_timeout``)."""


class PeliasClient:
    """Cliente genérico para servidores Pelias de geocodificación.

    Las peticiones salen por un transporte (``HTTPTransport``); por defecto, ``HttpxTransport``
    sobre un ``httpx.AsyncClient`` propio. El cliente construye la URL, interpreta el código de
    estado, parsea el JSON, valida ``features`` y reintenta con backoff exponencial.

    Attributes:
        url: URL base del servidor Pelias
        timeout: Timeout en segundos para las peticiones
        client: Cliente httpx.AsyncClient en uso (propio o ``http_client``); ``None`` si se
            inyectó un ``transport``
        max_retries: Número máximo de reintentos en errores 5xx o conexión
        retry_base_delay: Delay inicial en segundos para backoff exponencial
        retry_max_delay: Delay máximo en segundos para reintentos

    Note:
        Si se proporciona un `http_client` externo o un `transport`, PeliasClient NO lo
        cerrará al llamar a `close()`. El usuario es responsable de cerrarlo.

    Example:
        async with PeliasClient("https://eines.icgc.cat") as client:
            results = await client.geocode("Barcelona")
    """

    def __init__(
        self,
        url: str,
        default_timeout: float = 5,
        default_search_call: str = "/geocodificador/cerca",
        default_reverse_call: str = "/geocodificador/invers",
        default_autocomplete_call: str = "/geocodificador/autocompletar",
        max_retries: int = 3,
        retry_base_delay: float = 0.5,
        retry_max_delay: float = 10.0,
        retry_on_5xx: bool = True,
        verify_ssl: bool = True,
        http_client: httpx.AsyncClient | None = None,
        timeout: float | None = None, # Add timeout for compatibility
        *,
        transport: HTTPTransport | None = None,
        total_timeout: float | None = None,
    ) -> None:
        """Configura la conexión al servidor.

        Args:
            url: URL base del servidor Pelias
            default_timeout: Timeout en segundos (default: 5)
            default_search_call: Endpoint de búsqueda
            default_reverse_call: Endpoint de geocodificación inversa
            default_autocomplete_call: Endpoint de autocompletado
            max_retries: Número máximo de reintentos (default: 3)
            retry_base_delay: Delay inicial del backoff exponencial (default: 0.5s)
            retry_max_delay: Delay máximo entre reintentos (default: 10s)
            retry_on_5xx: Reintentar automáticamente en errores 5xx (default: True)
            verify_ssl: Verificar certificados SSL (default: True).
            http_client: Cliente httpx.AsyncClient externo opcional. Si se proporciona,
                        PeliasClient NO lo cerrará al llamar a close().
            timeout: Alias de ``default_timeout`` (tiene prioridad si se da).
            transport: Transporte propio (``HTTPTransport``). Todas las peticiones salen por
                él y PeliasClient no lo cierra. Incompatible con ``http_client``.
            total_timeout: Presupuesto de tiempo en segundos para cada llamada (peticiones,
                reintentos y esperas incluidos). Al agotarse se lanza ``ServiceTimeoutError``.
                ``None`` (defecto): sin límite total. Si la llamada ya corre dentro de un
                presupuesto (p. ej. el de ``GeoFinder``), se usa el más restrictivo.

        Raises:
            ConfigurationError: URL inválida, ``http_client`` y ``transport`` a la vez, o
                ``total_timeout <= 0``.
        """
        if http_client is not None and transport is not None:
            raise ConfigurationError(
                "Usa 'http_client' o 'transport', no ambos: 'http_client' es un atajo para "
                "HttpxTransport(http_client)"
            )
        if total_timeout is not None and total_timeout <= 0:
            raise ConfigurationError(
                "total_timeout debe ser mayor que 0", details={"total_timeout": total_timeout}
            )
        if not url:
            raise ConfigurationError("La URL del servidor Pelias no puede estar vacía")

        # Asegurar que la URL tiene protocolo
        if not url.startswith(("http://", "https://")):
            # Si parece un dominio pero no tiene protocolo, añadir https
            if "." in url:
                url = "https://" + url
            else:
                raise ConfigurationError(
                    f"URL inválida: '{url}'. Debe incluir el protocolo (http/https)",
                    details={"url": url}
                )

        self.url = url + ("" if url.endswith("/") else "/")
        self.timeout = timeout if timeout is not None else default_timeout
        self.search_call = default_search_call
        self.reverse_call = default_reverse_call
        self.autocomplete_call = default_autocomplete_call
        self.verify_ssl = verify_ssl
        self.last_request: str | None = None
        self.max_retries = max_retries
        self.retry_base_delay = retry_base_delay
        self.retry_max_delay = retry_max_delay
        self.retry_on_5xx = retry_on_5xx
        self.total_timeout = total_timeout

        # Configurar logger PRIMERO
        self.log = logging.getLogger("geofinder.pelias")

        if not verify_ssl:
            self.log.warning("SSL verification is disabled for PeliasClient.")

        # Determinar ownership del cliente
        self._owns_client = http_client is None and transport is None
        self.client: httpx.AsyncClient | None

        # Configurar transporte y cliente httpx
        if transport is not None:
            self.client = None
            if not verify_ssl:
                self.log.warning(
                    "verify_ssl=False ignorado: usando el transporte proporcionado"
                )
        elif http_client is not None:
            # Usar cliente externo proporcionado
            self.client = http_client
            # Advertir si hay conflicto de configuración
            if not verify_ssl:
                self.log.warning(
                    "verify_ssl=False ignorado: usando cliente httpx externo proporcionado"
                )
        else:
            # Crear cliente propio
            # Los reintentos se manejan a nivel de aplicación en call() con backoff exponencial
            self.client = httpx.AsyncClient(
                verify=self.verify_ssl,
                follow_redirects=True
            )

        self._transport: HTTPTransport = (
            transport if transport is not None else HttpxTransport(self.client)  # type: ignore[arg-type]
        )
        self._closed = False

    async def geocode(self, query_string: str, **extra_params_dict: Any) -> dict[str, Any]:
        """Geocodifica un texto de búsqueda.

        Args:
            query_string: Texto a buscar (topónimo, dirección, etc.)
            **extra_params_dict: Parámetros adicionales (layers, size, etc.)

        Returns:
            dict: Respuesta GeoJSON con features encontradas

        Raises:
            PeliasError: Si hay error en la geocodificación
        """
        params_dict = {"text": query_string}
        params_dict.update(extra_params_dict)
        return await self.call(self.search_call, **params_dict)

    async def autocomplete(self, query_string: str, **extra_params_dict: Any) -> dict[str, Any]:
        """Obtiene sugerencias de autocompletado.

        Args:
            query_string: Texto parcial para autocompletar
            **extra_params_dict: Parámetros adicionales

        Returns:
            dict: Respuesta GeoJSON con sugerencias

        Raises:
            PeliasError: Si hay error en el autocompletado
        """
        params_dict = {"text": query_string}
        params_dict.update(extra_params_dict)
        return await self.call(self.autocomplete_call, **params_dict)

    async def reverse(self, lat: float, lon: float, **extra_params_dict: Any) -> dict[str, Any]:
        """Geocodificación inversa: obtiene lugares en unas coordenadas.

        Args:
            lat: Latitud (WGS84)
            lon: Longitud (WGS84)
            **extra_params_dict: Parámetros adicionales (layers, size, etc.)

        Returns:
            dict: Respuesta GeoJSON con lugares encontrados

        Raises:
            PeliasError: Si hay error en la geocodificación inversa
        """
        params_dict = {"lon": lon, "lat": lat}
        params_dict.update(extra_params_dict)
        return await self.call(self.reverse_call, **params_dict)

    async def call(self, call_name: str, **params_dict: Any) -> dict[str, Any]:
        """Ejecuta una llamada al servidor Pelias con reintentos exponenciales.

        Implementa exponential backoff para errores transitorios:
        - Errores 5xx: reintenta si retry_on_5xx está habilitado
        - Timeout/Conexión: siempre reintenta
        - Errores 4xx: NO reintenta (errores del cliente)

        Args:
            call_name: Nombre del endpoint
            **params_dict: Parámetros de la petición

        Returns:
            dict: Respuesta JSON parseada

        Raises:
            PeliasTimeoutError: Si la petición excede el timeout tras reintentos
            PeliasConnectionError: Si hay error de conexión tras reintentos
            PeliasError: Si hay otro error en la petición
        """
        # Filtrar parámetros None y construir la URL completa (misma codificación que httpx)
        params = {k: v for k, v in params_dict.items() if v is not None}
        url = str(httpx.URL(self.url + call_name.lstrip("/"), params=params))
        self.last_request = url

        with deadline_scope(self.total_timeout):
            return await self._call_with_retries(url)

    async def _send(self, url: str) -> TransportResponse:
        """Un intento, limitado por lo que quede del presupuesto si lo hay."""
        left = remaining()
        if left is None:
            return await self._transport.get(url, timeout=self.timeout)
        if expired():
            raise _BudgetExhausted
        try:
            return await asyncio.wait_for(
                self._transport.get(url, timeout=min(self.timeout, left)), left
            )
        except asyncio.TimeoutError as e:
            if not expired():
                raise  # TimeoutError propio del transporte, no del presupuesto
            raise _BudgetExhausted from e

    async def _call_with_retries(self, url: str) -> dict[str, Any]:
        attempts = self.max_retries + 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            cause: ServiceHTTPError | None = None
            try:
                response = await self._send(url)

            except (ServiceTimeoutError, ServiceConnectionError) as e:
                # Errores de red y timeout siempre se reintentan
                error_type = str(e.details.get("error_type", type(e).__name__))
                if attempt < self.max_retries:
                    last_error = e
                    delay = self._backoff_or_budget(attempt, e, url)
                    self.log.warning(
                        "[RETRY] %s en %s (intento %d/%d). Reintentando en %.2fs...",
                        error_type, url, attempt + 1, attempts, delay
                    )
                    await asyncio.sleep(delay)
                    continue

                if isinstance(e, ServiceTimeoutError):
                    raise ServiceTimeoutError(
                        f"Timeout después de {self.timeout}s ({attempts} intentos)",
                        url=url,
                        details={"timeout": self.timeout, "attempts": attempts}
                    ) from e
                raise ServiceConnectionError(
                    f"Error de conexión ({error_type}) tras {attempts} intentos",
                    url=url,
                    details={"error_type": error_type, "attempts": attempts}
                ) from e

            except _BudgetExhausted as e:
                raise self._budget_error(url, attempt + 1) from (e.__cause__ or last_error)

            except ServiceHTTPError as e:
                # El transporte no pudo devolver la respuesta, pero sí su código
                if e.status_code is None:
                    raise  # sin código no hay nada que clasificar ni reintentar
                cause = e
                status_code, response_text = e.status_code, e.response_text

            except ServiceError:
                # Error definitivo señalado por el transporte
                raise

            except Exception as e:
                # Cualquier otra excepción del transporte: fallo definitivo, sin reintentos
                raise ServiceError(
                    f"Error en la petición: {e}",
                    url=url,
                    details={"error_type": type(e).__name__}
                ) from e

            else:
                if 200 <= response.status_code < 300:
                    self.last_request = response.url
                    return self._parse_body(response)
                status_code, response_text = response.status_code, response.text

            # Errores HTTP (4xx, 5xx). Errores 5xx: reintenta si está habilitado
            if status_code >= 500 and self.retry_on_5xx:
                if attempt < self.max_retries:
                    last_error = cause
                    delay = self._backoff_or_budget(attempt, cause, url)
                    self.log.error(
                        "[RETRY] Servidor Pelias Error %d en %s (intento %d/%d). Reintentando en %.2fs...",
                        status_code, url, attempt + 1, attempts, delay
                    )
                    await asyncio.sleep(delay)
                    continue
                raise ServiceHTTPError(
                    f"Error HTTP {status_code} tras {attempts} intentos",
                    url=url,
                    details={"attempts": attempts},
                    status_code=status_code,
                    response_text=response_text,
                ) from cause

            # Errores 4xx o 5xx sin reintentos: NO reintenta
            self.log.error("Error HTTP %d en %s: %s", status_code, url, response_text)
            raise ServiceHTTPError(
                f"Error HTTP {status_code}",
                url=url,
                details=None,
                status_code=status_code,
                response_text=response_text
            ) from cause

        raise ServiceError("Error inesperado en PeliasClient.call")  # pragma: no cover

    def _backoff_or_budget(self, attempt: int, error: Exception | None, url: str) -> float:
        """Delay del siguiente reintento; si no cabe en el presupuesto, lo agota sin esperar."""
        delay = self._calculate_backoff_delay(attempt)
        left = remaining()
        if left is not None and delay >= left:
            raise self._budget_error(url, attempt + 1) from error
        return delay

    def _budget_error(self, url: str, attempts: int) -> ServiceTimeoutError:
        return ServiceTimeoutError(
            f"Presupuesto de tiempo agotado tras {attempts} intentos",
            url=url,
            details={"attempts": attempts},
        )

    @staticmethod
    def _parse_body(response: TransportResponse) -> dict[str, Any]:
        """Parsea el cuerpo JSON y valida la clave ``features``."""
        try:
            data = json.loads(response.text)
        except ValueError as e:
            raise ServiceError(
                f"Error parseando JSON de la respuesta: {e}",
                url=response.url,
                details={"error": str(e)}
            ) from e

        # Validar que tiene la estructura mínima esperada (features)
        # Esto evita KeyErrors en el llamador y nos permite lanzar ServiceError
        if not isinstance(data, dict) or "features" not in data:
            raise ServiceError(
                "Respuesta malformada: falta la clave 'features'",
                url=response.url,
                details={"response": data}
            )
        return data

    def _calculate_backoff_delay(self, attempt: int) -> float:
        """Calcula el delay de backoff exponencial con jitter.

        Args:
            attempt: Número de intento (0-indexed)

        Returns:
            float: Delay en segundos (limitado por retry_max_delay)
        """
        base_delay: float = self.retry_base_delay * (2 ** attempt)
        # Añadir jitter aleatorio (+/- 10%) para evitar thundering herd
        jitter: float = base_delay * 0.1 * (2 * random.random() - 1)
        delay: float = base_delay + jitter
        result: float = max(0.0, min(delay, self.retry_max_delay))
        return result

    def last_sent(self) -> str | None:
        """Retorna la última petición ejecutada (útil para debug).

        Returns:
            str: URL de la última petición con parámetros
        """
        return self.last_request

    async def close(self) -> None:
        """Cierra el cliente httpx de forma idempotente.

        Solo cierra el cliente si fue creado internamente (owned).
        Si el cliente fue proporcionado externamente, NO lo cierra.
        """
        if self._owns_client and not self._closed and self.client is not None:
            await self.client.aclose()
            self._closed = True

    async def get_response_time(self, response: httpx.Response) -> float:
        """Retorna el tiempo de respuesta en segundos a partir de los metadatos de httpx."""
        return response.elapsed.total_seconds()

    async def __aenter__(self) -> "PeliasClient":
        """Soporte para async context manager."""
        return self

    async def __aexit__(self, exc_type: type[BaseException] | None, exc_val: BaseException | None, exc_tb: Any) -> None:
        """Cierra el cliente al salir del async context manager."""
        await self.close()
