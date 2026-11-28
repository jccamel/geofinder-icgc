# Implementation Plan: Transporte HTTP inyectable y parser público de consultas

**Branch**: `develop` (feature `002-transporte-parser`) | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-transporte-parser/spec.md`

## Summary

Separar la salida a red de `PeliasClient` detrás de un protocolo `HTTPTransport` (GET a URL completa
→ `TransportResponse(status_code, text, url)`), con `HttpxTransport` como implementación por
defecto que envuelve el `httpx.AsyncClient` actual, para que el servidor MCP pueda usar `SafeHTTP`.
`PeliasClient` conserva URL, códigos, JSON, `features` y reintentos, con una tabla de fallos única
para cualquier transporte y un presupuesto de tiempo total opcional (`total_timeout`) que cubre cada método público entero. Además, un
parser público `parse_query` que devuelve una unión discriminada de modelos pydantic y que
`find()` y el MCP usan como única fuente de clasificación. Detalle en [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥3.10 (CI: 3.10, 3.11, 3.12)

**Primary Dependencies**: `pydantic>=2`, `httpx>=0.27` (sin dependencias nuevas)

**Storage**: N/A

**Testing**: `pytest`, `pytest-asyncio` (modo auto), red bloqueada por `tests/conftest.py`

**Target Platform**: librería en PyPI; CI GitHub Actions `ubuntu-latest`

**Project Type**: library

**Performance Goals**: sin coste añadido apreciable por petición (una construcción de `httpx.URL`)

**Constraints**: sin cambios incompatibles; `asyncio.timeout` no disponible (3.10) → `wait_for`;
presupuesto con margen ≤ 0,5 s (SC-003)

**Scale/Scope**: 2 módulos nuevos (`transport.py`, `query.py`), cambios en `pelias.py`,
`geofinder.py`, `mcp_server.py`, `__init__.py`; ~6 ficheros de test nuevos

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Estado | Cómo |
|---|---|---|
| I. Solo librería | Cumple | El adaptador SafeHTTP real vive en el servidor MCP; aquí solo un doble en tests. El MCP del paquete solo se toca para quitar el uso de privados (FR-018); su retirada es otra feature. |
| II. API estable / SemVer | Cumple | Solo adiciones (contracts/public-api.md); la guarda pasa a «solo añadir» (R11). Cambios observables menores listados para el CHANGELOG. Entra en la 3.0.0. |
| III. Test primero | Cumple | Cada historia empieza con tests que fallan. Los ajustes a `pelias_mock` y a los mocks de `_parse_*` del MCP cambian andamiaje, no lo comprobado (R4, R10). |
| IV. Calidad obligatoria | Cumple | ruff, mypy strict y pytest en 3.10–3.12 por CI. |
| V. Transporte HTTP inyectable | Cumple | Objeto de la feature. |
| VI. Python ≥3.10 | Cumple | `wait_for`, `match` y `typing.Protocol` disponibles en 3.10. |
| VII. Dependencias mínimas | Cumple | Ninguna nueva; `mcp-secure-core` no entra. |
| Errores en `GeoFinderError` | Cumple | Todo error de transporte acaba en `ServiceError` o subclases (R5). |

Re-check tras Phase 1: sin cambios, sin violaciones.

## Project Structure

### Documentation (this feature)

```text
specs/002-transporte-parser/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── transport.md
│   ├── query-parser.md
│   └── public-api.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
geofinder/
├── __init__.py          # nuevos exports
├── transport.py         # NUEVO: HTTPTransport, HttpxTransport, TransportResponse
├── _deadline.py         # NUEVO (privado): plazo en ContextVar para total_timeout
├── query.py             # NUEVO: parse_query + modelos *Query + ParsedQuery
├── pelias.py            # call() sobre transporte, tabla R5, total_timeout, transport=
├── geofinder.py         # transport=/total_timeout=, parse_query(), _find_data despacha sobre ParsedQuery
└── mcp_server.py        # parse_search_query usa parse_query

tests/
├── conftest.py                          # pelias_mock casa patrones sobre la URL (R4)
├── unit/
│   ├── test_transport.py                # NUEVO: HttpxTransport, construcción de URL, propiedad
│   ├── test_transport_retries.py        # NUEVO: tabla R5, max_retries=0, presupuesto en PeliasClient
│   ├── test_budget.py                   # NUEVO: presupuesto por método público de GeoFinder (R6)
│   ├── test_transport_geofinder.py      # NUEVO: GeoFinder con transporte, SC-001, adaptador tipo SafeHTTP
│   ├── test_query_parser.py             # NUEVO: tabla de contracts/query-parser.md, coherencia con find()
│   └── test_public_api.py               # solo-añadir + nuevos parámetros (R11)
└── mcp_server/test_mcp_tools.py         # sin mocks de _parse_* (R10)
```

**Structure Decision**: proyecto único existente; dos módulos nuevos para que transporte y parser
se puedan importar sin cargar `GeoFinder`.

## Orden de implementación

1. **Transporte (US1, US2)**: tests de `HttpxTransport` y de la tabla de fallos → `transport.py` →
   `pelias.py` (URL con `httpx.URL`, bucle sobre transporte, `total_timeout`) → `pelias_mock`.
2. **GeoFinder (US1, US4)**: tests de inyección y `ConfigurationError` → parámetros nuevos.
3. **Parser (US3)**: tabla de ejemplos con resultado de 2.4.2 → `query.py` → `_find_data` → MCP.
4. **Cierre**: guarda de API, `__init__`, README/README-DEV, CHANGELOG, MEJORAS (B6 y principio V).

## Complexity Tracking

Sin violaciones de la constitución.
