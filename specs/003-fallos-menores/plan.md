# Implementation Plan: Corrección de fallos menores de la librería

**Branch**: `develop` (feature `003-fallos-menores`) | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-fallos-menores/spec.md`

## Summary

Corregir los puntos B1–B5, B8–B13 de `MEJORAS.md` para la 3.0.0. Lo más visible: ordenar los
resultados de topónimo (municipio, resto de `topo1`, `topo2`, otras capas) y recortar todos los
métodos públicos a `size`, de modo que `find("Barcelona")[0]` sea la ciudad; y tratar la coma
decimal cuando los números van separados por espacios. El resto son incoherencias pequeñas
(caché, firmas síncronas, `is_rectangle`, `close()`, nombres de capa, deduplicación). Detalle en
[research.md](research.md); cambios visibles en [contracts/behaviour-changes.md](contracts/behaviour-changes.md).

## Technical Context

**Language/Version**: Python ≥3.10 (CI: 3.10, 3.11, 3.12)

**Primary Dependencies**: `pydantic>=2`, `httpx>=0.27` (sin dependencias nuevas)

**Storage**: N/A (caché en memoria existente; fixtures JSON nuevas en `tests/fixtures/icgc/municipis/`)

**Testing**: `pytest`, `pytest-asyncio`; red bloqueada; marca `contract` para el ICGC real

**Target Platform**: librería en PyPI

**Project Type**: library

**Performance Goals**: sin coste apreciable (ordenar ≤ 3×`size` elementos)

**Constraints**: cambios de resultados permitidos solo los de contracts/behaviour-changes.md;
firmas solo aditivas

**Scale/Scope**: `geofinder/geofinder.py`, `geofinder/query.py`, script de capturas, ~4 ficheros
de test nuevos

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Estado | Cómo |
|---|---|---|
| I. Solo librería | Cumple | No toca el MCP salvo lo que hereda de `find`/`parse_query`. |
| II. API estable / SemVer | Cumple | Cambios de resultados → 3.0.0 con sección «Migración» (contracts/behaviour-changes.md); firmas solo aditivas. |
| III. Test primero | Cumple | Un test que falla por cada punto B; los tests previos que cambian lo hacen por un cambio de comportamiento intencionado, justificado en el commit (research R12). |
| IV. Calidad obligatoria | Cumple | ruff, mypy, pytest en 3.10–3.12. |
| V. Transporte inyectable | Cumple | Sin cambios; `close()` sigue sin cerrar transportes inyectados. |
| VI. Python ≥3.10 | Cumple | Nada posterior a 3.10. |
| VII. Dependencias mínimas | Cumple | Ninguna nueva. |

Re-check tras Phase 1: sin cambios.

## Project Structure

### Documentation (this feature)

```text
specs/003-fallos-menores/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/behaviour-changes.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
geofinder/
├── geofinder.py          # orden, recorte, caché, firmas sync, is_rectangle, close, capas, dedup
└── query.py              # normalización de coma decimal antes de punto/rectángulo

scripts/capture_icgc_fixtures.py   # conjunto MUNICIPIS → tests/fixtures/icgc/municipis/

tests/
├── fixtures/icgc/municipis/*.json # NUEVO: 10 capturas reales
├── contract/test_icgc_contract.py # + «Barcelona» primero contra el ICGC real
└── unit/
    ├── test_ranking.py            # NUEVO: B9 (orden, search_nearby, autocomplete)
    ├── test_size_limit.py         # NUEVO: B8 en cada método público
    ├── test_api_consistency.py    # NUEVO: B1–B5, B10, B11
    ├── test_query_parser.py       # B13 (fila cambiada + filas nuevas)
    └── test_public_api.py         # nuevos parámetros de los *_sync
```

**Structure Decision**: proyecto único existente; sin módulos nuevos.

## Orden de implementación

1. Capturas reales de municipios (necesarias para los tests de US1/US2).
2. US1 + US2 juntos (orden y recorte comparten métodos): tests → `_rank_placenames` → recortes.
3. US3: tests de la coma → normalización en `query.py`.
4. US4: un test por incoherencia → corrección.
5. Cierre: contrato real, README (orden, `size` máximo, búsqueda sin texto), CHANGELOG
   «Migración», MEJORAS.

## Complexity Tracking

Sin violaciones de la constitución.
