# Data Model: Transporte HTTP inyectable y parser público de consultas

## TransportResponse (`geofinder/transport.py`)

`dataclass(frozen=True)`.

| Campo | Tipo | Regla |
|---|---|---|
| `status_code` | `int` | Código HTTP. Fuera de 200–299 la librería lo trata como error HTTP (research R5). |
| `text` | `str` | Cuerpo decodificado. La librería lo parsea como JSON. |
| `url` | `str` | URL final (tras redirecciones si las hubo). Se guarda en `last_request`. |

## HTTPTransport (protocolo)

| Miembro | Firma | Contrato |
|---|---|---|
| `get` | `async (url: str, *, timeout: float) -> TransportResponse` | GET a `url` (completa, ya codificada). Puede lanzar `ServiceTimeoutError`, `ServiceConnectionError` o `ServiceHTTPError`; cualquier otra excepción la envuelve la librería en `ServiceError` sin reintentar. |

Sin `close` en el protocolo: la librería nunca cierra un transporte inyectado (FR-008).

## HttpxTransport

Implementa `HTTPTransport` sobre un `httpx.AsyncClient` recibido en el constructor. No posee el
cliente. Traducción de excepciones en research R3.

## Configuración nueva en PeliasClient / GeoFinder

| Parámetro | Tipo | Defecto | Validación |
|---|---|---|---|
| `transport` | `HTTPTransport \| None` | `None` | Con `http_client` a la vez → `ConfigurationError`. |
| `total_timeout` | `float \| None` | `None` | `<= 0` → `ConfigurationError`. `None` = sin límite total. Alcance: método público de `GeoFinder` / llamada de `PeliasClient` (research R6). |

## Plazo (`geofinder/_deadline.py`, privado)

`ContextVar[float | None]` con el instante límite (`loop.time()`). `deadline_scope(seconds)` fija
`min(actual, ahora + seconds)` y lo restaura al salir; `remaining()` devuelve los segundos que quedan
o `None`. Se propaga a las tareas de `asyncio.gather` por copia de contexto.

Estado de `PeliasClient` según configuración:

| Configuración | `client` | `_owns_client` | `close()` cierra |
|---|---|---|---|
| nada | `httpx.AsyncClient` propio | `True` | el cliente httpx |
| `http_client=c` | `c` | `False` | nada |
| `transport=t` | `None` | `False` | nada |

## ParsedQuery (`geofinder/query.py`)

Unión discriminada por `kind` de modelos pydantic congelados (`frozen=True`).

| Modelo | `kind` | Campos |
|---|---|---|
| `RectangleQuery` | `"rectangle"` | `west, north, east, south: float`, `epsg: int`, `epsg_explicit: bool` |
| `CoordinateQuery` | `"coordinate"` | `x, y: float`, `epsg: int`, `epsg_explicit: bool` |
| `RoadQuery` | `"road"` | `road: str` (`"C-32"`), `km: str` (`"10.5"`) |
| `AddressQuery` | `"address"` | `municipality: str \| None`, `street_type: str \| None`, `street: str`, `number: str` |
| `PlacenameQuery` | `"placename"` | `text: str` (texto original) |

Reglas (research R9):

- Orden de prioridad: rectángulo → coordenada → carretera → dirección → topónimo.
- `epsg = epsg_del_texto or default_epsg`; `epsg_explicit = bool(epsg_del_texto)`.
- WGS84 fuera de rango no es rectángulo ni coordenada (lo decide `_parse_*`).
- Dirección solo si `street` y `number` son no vacíos; `municipality` se conserva (`""`/`None`).
- `km` y `number` se conservan como texto (`"s/n"` es un número válido).
- Entrada no `str` → `ParsingError`.

Relación con `find()`: `ParsedQuery` es la única entrada del despacho de `_find_data`:

| `kind` | método invocado |
|---|---|
| `rectangle` | `_find_rectangle(west, north, east, south, epsg, size)` |
| `coordinate` | `_find_point_coordinate(x, y, epsg, size)` |
| `road` | `find_road(road, km, size)` |
| `address` | `find_address(municipality, street_type, street, number, size)` |
| `placename` | `find_placename(text, size)` |
