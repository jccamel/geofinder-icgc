# Data Model: Estabilización de la librería

Esta feature no añade entidades a la API pública. Los modelos son los de los tests y el CI.

## Contrato del servicio ICGC (`tests/contract/schema.py`)

Esquema declarativo, sin red, que importan tanto los tests de contrato como los de fixtures.

### Respuesta (todas las peticiones)

| Campo | Tipo | Regla |
|---|---|---|
| `type` | str | `== "FeatureCollection"` |
| `features` | list | puede estar vacía solo donde el caso lo permita |
| `features[].geometry.type` | str | `== "Point"` |
| `features[].geometry.coordinates` | list[float] | 2 números; lon ∈ [0.1, 3.4], lat ∈ [40.5, 42.9] |
| `features[].properties.layer` | str | ∈ capas permitidas del endpoint |
| `features[].properties.etiqueta` | str | no vacía (fuente del nombre en `GeoResult`) |

### Campos exigidos por capa (`properties`)

Solo lo que usa `GeoResult.from_icgc_feature` o identifica la capa. Campos extra: permitidos.

| Capa | Endpoints | Campos exigidos (todos `str` salvo indicación) |
|---|---|---|
| `address` | cerca, invers, autocompletar | `nom`, `municipi`, `comarca`, `id_municipi`, `id_comarca`, `tipus_via` |
| `topo1`, `topo2` | cerca, autocompletar | `nom`, `municipi`, `comarca`, `id_municipi`, `id_comarca`, `addendum.id_tipus` (int), `addendum.tipus` |
| `tops` | invers | igual que `topo1` |
| `pk` | cerca, invers | `km`, `via` |

`invers` añade `distancia` (float), que se exige en ese endpoint.

### Capas permitidas por endpoint (observado 2026-11-28)

| Endpoint | Capas |
|---|---|
| `/geocodificador/cerca` | `address`, `topo1`, `topo2`, `pk` |
| `/geocodificador/autocompletar` | `address`, `topo1`, `topo2`, `pk` |
| `/geocodificador/invers` | `address`, `tops`, `pk` |

Una capa nueva no listada es fallo de contrato (la librería no sabría tiparla).

### Errores de contrato

Formato del mensaje: `CONTRATO: <endpoint> <caso> [<capa>]: <ruta del campo> <falta|tipo X, esperado Y|valor fuera de rango>`.
Indisponibilidad: `ICGC_NO_DISPONIBLE: <error de transporte>`.

## Fixture real (`tests/fixtures/icgc/<caso>.json`)

| Campo | Tipo | Regla |
|---|---|---|
| `_captured.date` | str | ISO `YYYY-MM-DD` |
| `_captured.endpoint` | str | p. ej. `/geocodificador/cerca` |
| `_captured.params` | dict | parámetros de la petición |
| resto | — | la respuesta tal cual, recortada a ≤2 features por capa |

Regla: toda fixture cumple el esquema de su endpoint. Hay al menos una fixture por capa (SC-008).

## Lote de búsquedas (comportamiento fijado por tests, sin cambios de modelo)

- Entrada: `queries: list[str]` + `default_epsg`, `max_concurrency`, `use_cache`, `ignore_errors`.
- Salida: `list[GeoResponse]` de igual longitud y orden; las repetidas se resuelven una vez.
- Invariante nueva (FR-001): `find_batch([q], …)[0].results == find_response(q, …, use_cache=…).results`.

## Ciclo de vida del cliente en la API síncrona

```text
sin cliente ──(llamada *_sync)──► cliente creado en loop L1 ──(fin de la llamada)──► cerrado en L1 ► sin cliente
loop activo ──(llamada *_sync)──► RuntimeError («usa await»), corrutina cerrada, nada creado
```
