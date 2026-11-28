# Contract: cambios de comportamiento (sección «Migración» de la 3.0.0)

Cada fila es un cambio visible que irá al CHANGELOG (FR-014) y tiene al menos un test.

| ID | Antes (2.4.2) | Después (3.0.0) | Cómo adaptarse |
|---|---|---|---|
| B9 | `find("Barcelona")` con `size=10` devolvía 10 direcciones («Carretera de Barcelona», …); `search_nearby` usaba la primera | Topónimos ordenados: municipio, resto de `topo1`, `topo2`, otras capas. `find("Barcelona")[0]` es la ciudad | Si se quería una calle, buscarla como dirección (`"Carrer X 10, Municipi"`) o con `find_address` |
| B9 | `autocomplete` en el orden del ICGC | Mismo orden que los topónimos | — |
| B8 | `autocomplete`, `find_placename`, `find_road`, `find_address`, `find_reverse` podían devolver hasta 3×`size` | Como mucho `size` resultados del ICGC (más la entrada «Coordenada»/«Rectangle» si aplica); `search_nearby` como mucho `max_results` | Pedir un `size` mayor si se necesitaban más |
| B13 | `"430000,5 4580000,5"` → rectángulo (430000, 5, 4580000, 5) | Coordenada (430000.5, 4580000.5). Solo cuando los números van separados por espacios | — |
| B4 | `is_rectangle(find("x1 y1 x2 y2"))` → `False`; además `find` recortaba a `size` y perdía la entrada «Rectangle»/«Coordenada» cuando el ICGC devolvía `size` resultados | `True`; la entrada propia se conserva siempre (hasta `size` del ICGC + 1) | Quien contara con exactamente `size` elementos en búsquedas por coordenadas o rectángulo verá uno más |
| B8 | `find(texto, size=0)` → `[]` | `size <= 0` → `default_size` en todos los métodos | Para no buscar, no llamar |
| B5 | Buscar tras `close()` fallaba | Funciona (cliente nuevo) | — |
| B10 | `find_reverse(..., layers="topo1")` → 0 resultados | Se traduce a `tops` | — |
| B1 | `time_ms=None` en `find_reverse_response` desde caché | Tiempo del acierto de caché | — |

## Firmas (aditivas)

| Firma | Parámetro nuevo |
|---|---|
| `GeoFinder.find_sync` | `size: int \| None = None` (palabra clave) |
| `GeoFinder.find_response_sync` | `size: int \| None = None` (palabra clave) |
| `GeoFinder.find_batch_sync` | `ignore_errors: bool = False` (palabra clave) |
| `GeoFinder.find_reverse_batch_sync` | `ignore_errors: bool = False` (palabra clave) |

## Sin cambios

- Clasificación de cualquier texto salvo el caso de B13.
- Orden de `find_reverse` (por distancia, el del ICGC), `find_address` y `find_road` (solo recorte).
- Claves de caché.
