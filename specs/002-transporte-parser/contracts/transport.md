# Contract: transporte HTTP

Módulo `geofinder/transport.py`; exportado en `geofinder/__init__.py`:
`HTTPTransport`, `HttpxTransport`, `TransportResponse`.

## Interfaz

```python
@dataclass(frozen=True)
class TransportResponse:
    status_code: int
    text: str
    url: str

@runtime_checkable
class HTTPTransport(Protocol):
    async def get(self, url: str, *, timeout: float) -> TransportResponse: ...

class HttpxTransport:
    def __init__(self, client: httpx.AsyncClient) -> None: ...
    async def get(self, url: str, *, timeout: float) -> TransportResponse: ...
```

## Obligaciones del transporte

1. Hacer un GET a `url` tal cual (ya incluye la query codificada). No añadir parámetros.
2. Respetar `timeout` (segundos) como mejor pueda; la librería además corta con su presupuesto.
3. Devolver `TransportResponse` con el status y el cuerpo, o lanzar:
   - `ServiceTimeoutError` → timeout (reintentable),
   - `ServiceConnectionError` → fallo de red/DNS/conexión (reintentable),
   - `ServiceHTTPError(status_code=…)` → respuesta no correcta cuyo cuerpo no se puede devolver.
4. Cualquier otra excepción es un fallo definitivo: la librería la envuelve en `ServiceError`
   (con la original como `__cause__`) y no reintenta.

## Obligaciones de la librería (PeliasClient)

1. URL = `base + endpoint` con `params` (sin `None`) codificados como httpx (research R2).
2. Status 2xx → parsear `text` como JSON y exigir `features`; otro status → `ServiceHTTPError`.
3. Reintentos y mensajes según la tabla de research R5; presupuesto según R6.
4. `last_request` = `response.url` tras éxito; la URL enviada si falla.
5. No cerrar nunca un transporte recibido.

## Adaptador mínimo de referencia (ejemplo, cliente tipo SafeHTTP)

```python
class SafeHTTPTransport:
    def __init__(self, http): self._http = http

    async def get(self, url, *, timeout):
        try:
            result = await self._http.fetch_text(url)
        except SecureError as e:
            reason = e.reason
            if reason.startswith("status:"):
                raise ServiceHTTPError(str(e), status_code=int(reason[7:]), url=url) from e
            if reason == "timeout":
                raise ServiceTimeoutError(str(e), url=url) from e
            if reason == "network":
                raise ServiceConnectionError(str(e), url=url) from e
            raise
        return TransportResponse(200, result.text, result.final_url)
```

Este adaptador vive en el servidor MCP, no en la librería; los nombres `SecureError`/`reason` son
los del núcleo y aquí solo ilustran la forma. En los tests se usa un doble con la misma forma.
