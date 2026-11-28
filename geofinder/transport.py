"""
Transporte HTTP inyectable (constitución V).

``PeliasClient`` no habla con ``httpx`` directamente: pide cada GET a un objeto que cumpla
``HTTPTransport``. Por defecto es ``HttpxTransport``; un consumidor con su propia salida a red
(p. ej. ``SafeHTTP`` de mcp-secure-core) puede inyectar un adaptador propio.

La librería sigue construyendo la URL, interpretando el código de estado, parseando el JSON,
validando ``features`` y reintentando. El transporte solo hace el GET.
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx

from .exceptions import ServiceConnectionError, ServiceHTTPError, ServiceTimeoutError

__all__ = ["HTTPTransport", "HttpxTransport", "TransportResponse"]


@dataclass(frozen=True)
class TransportResponse:
    """Respuesta de un transporte.

    Attributes:
        status_code: Código HTTP. Fuera de 200–299 la librería lo trata como error HTTP.
        text: Cuerpo decodificado; la librería lo parsea como JSON.
        url: URL final (tras redirecciones, si las hubo).
    """

    status_code: int
    text: str
    url: str


@runtime_checkable
class HTTPTransport(Protocol):
    """Protocolo mínimo de transporte: un GET a una URL completa.

    ``url`` ya incluye la query codificada; el transporte no debe añadir parámetros.

    Para señalar fallos, el transporte puede lanzar:

    - ``ServiceTimeoutError``: timeout (la librería reintenta).
    - ``ServiceConnectionError``: fallo de red, DNS o conexión (la librería reintenta).
    - ``ServiceHTTPError`` con ``status_code``: respuesta no correcta cuyo cuerpo no puede
      devolver (5xx se reintenta si ``retry_on_5xx``; 4xx no).

    Cualquier otra excepción es un fallo definitivo: la librería la envuelve en ``ServiceError``
    y no reintenta. La librería nunca cierra un transporte inyectado.
    """

    async def get(self, url: str, *, timeout: float) -> TransportResponse:
        """Hace un GET a ``url`` con un timeout en segundos."""
        ...


class HttpxTransport:
    """Transporte por defecto sobre un ``httpx.AsyncClient``.

    No posee el cliente: cerrarlo es responsabilidad de quien lo creó.
    """

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def get(self, url: str, *, timeout: float) -> TransportResponse:
        try:
            # Se busca ``get`` en cada llamada para que sustituir ``client.get`` siga funcionando
            response = await self._client.get(url, timeout=timeout)
        except httpx.TimeoutException as e:
            raise ServiceTimeoutError(f"Timeout: {e}", url=url) from e
        except (httpx.ConnectError, httpx.NetworkError) as e:
            raise ServiceConnectionError(
                f"Error de conexión ({type(e).__name__}): {e}",
                url=url,
                details={"error_type": type(e).__name__},
            ) from e
        except httpx.HTTPStatusError as e:
            raise ServiceHTTPError(
                f"Error HTTP {e.response.status_code}",
                url=url,
                status_code=e.response.status_code,
                response_text=e.response.text,
            ) from e
        return TransportResponse(response.status_code, response.text, str(response.url))
