# Contract: cambios en la API pública

Todos los cambios son aditivos (FR-020). `tests/unit/test_public_api.py` los verifica.

## Nuevos exports en `geofinder.__all__`

| Nombre | Módulo | Tipo |
|---|---|---|
| `HTTPTransport` | `geofinder.transport` | `Protocol` |
| `HttpxTransport` | `geofinder.transport` | clase |
| `TransportResponse` | `geofinder.transport` | dataclass |
| `parse_query` | `geofinder.query` | función |
| `ParsedQuery` | `geofinder.query` | alias de tipo (unión discriminada) |
| `RectangleQuery`, `CoordinateQuery`, `RoadQuery`, `AddressQuery`, `PlacenameQuery` | `geofinder.query` | modelos pydantic |

## Parámetros nuevos (solo con palabra clave, al final, con defecto)

| Firma | Parámetros |
|---|---|
| `PeliasClient.__init__` | `transport: HTTPTransport \| None = None`, `total_timeout: float \| None = None` |
| `GeoFinder.__init__` | `transport: HTTPTransport \| None = None`, `total_timeout: float \| None = None` |

## Métodos nuevos

```python
def parse_query(text: str, default_epsg: int = 25831) -> ParsedQuery: ...
class GeoFinder:
    def parse_query(self, text: str, default_epsg: int = 25831) -> ParsedQuery: ...
```

## Sin cambios (garantizado)

- Todas las firmas de la referencia `tests/fixtures/public_api_2.4.2.json`.
- `PeliasClient.client`, `last_sent()`, `close()` y `_owns_client` con o sin `http_client=`.
- `GeoFinder._parse_rectangle/_parse_point/_parse_road/_parse_address` (privados, mismo retorno).
- Resultados de `find()` para cualquier texto.

## Cambios observables menores (CHANGELOG)

- Anotación de `PeliasClient.client`: `httpx.AsyncClient | None` (vale `None` solo con `transport=`).
- `parse_search_query` del MCP: un texto con municipio pero calle vacía (`", 10, Barcelona"`) pasa
  de `address` a `placename`, como ya lo buscaba `find()`.
- Tras un fallo, `last_sent()` devuelve la URL enviada con su query (en 2.4.2, la URL base sin
  parámetros); tras un éxito no cambia.
- El `__cause__` de los errores finales de `PeliasClient` es la excepción de la librería que lanzó
  el transporte (cuya causa es la de httpx), en lugar de la de httpx directamente.
