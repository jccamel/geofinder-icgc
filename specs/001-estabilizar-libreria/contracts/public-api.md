# Contrato: API pública tras la feature

La API pública (`geofinder.__all__` y los métodos públicos de sus clases) **no cambia de forma
incompatible** respecto a la 2.4.2. Cambios observables:

| Elemento | 2.4.2 | Tras la feature | Tipo |
|---|---|---|---|
| `PeliasClient(url, ..., timeout=None)` | `TypeError` | acepta `timeout` (prioridad sobre `default_timeout`), como en 2.4.0 | añadido compatible |
| `PeliasClient.call` con JSON sin `features` | devuelve el dict | lanza `ServiceError("Respuesta malformada…")`, como en 2.4.0 | corrección |
| `PeliasClient` (anotaciones) | sin tipos | tipado completo | compatible |
| `GeoFinder.find_batch(..., use_cache)` | ignora `use_cache` y devuelve 1 resultado por query | respeta `use_cache` y el tamaño por defecto | corrección |
| `GeoFinder.*_sync` dentro de un loop | error confuso | `RuntimeError` con «await» | corrección |
| `GeoFinder.*_sync` fuera de loop | `DeprecationWarning` posible | sin avisos | corrección |
| `geofinder.utils.logging` en Python 3.10 | `ImportError` | importa | corrección |

Sin cambios: firmas de `GeoFinder`, `GeoResult`, `GeoResponse`, excepciones y alias `Pelias*`;
`geofinder.mcp_server` sigue en el paquete (se elimina en otra feature).
