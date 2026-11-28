# Implementation Plan: Estabilización de la librería

**Branch**: `develop` (feature `001-estabilizar-libreria`) | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-estabilizar-libreria/spec.md`

## Summary

Dejar `ruff`, `mypy --strict` y `pytest` en verde en Python 3.10–3.12 y corregir las regresiones
conocidas sin romper la API pública: recuperar `pelias.py` desde `1877113^` (con `timeout=` y la
validación de `features`), corregir `find_batch` y `_sync`, arreglar `datetime.UTC` en 3.10,
desocultar los tests sin red mal marcados como integración, y añadir CI (push/PR y antes de publicar)
más tests de contrato semanales contra el ICGC con fixtures reales. Detalle en [research.md](research.md).

## Technical Context

**Language/Version**: Python ≥3.10 (CI: 3.10, 3.11, 3.12)

**Primary Dependencies**: `pydantic>=2`, `httpx>=0.27`; opcionales `pyproj`/`GDAL`; `fastmcp` (extra
`mcp`, sin tocar en esta feature)

**Storage**: N/A (caché en memoria existente; fixtures JSON en `tests/fixtures/icgc/`)

**Testing**: `pytest`, `pytest-asyncio` (modo auto), `pytest-cov`, `pytest-mock`; marcadores
`integration` (red) y `contract` (nuevo)

**Target Platform**: librería multiplataforma publicada en PyPI; CI en GitHub Actions `ubuntu-latest`

**Project Type**: library

**Performance Goals**: N/A (sin cambios de rendimiento); la suite por defecto sigue bajo ~10 s

**Constraints**: sin cambios incompatibles de API (FR-013); sin dependencias de usuario nuevas;
tests por defecto sin red; `pelias.py` alineado con lo publicado en 2.4.0

**Scale/Scope**: 4 módulos tocados (`pelias.py`, `geofinder.py`, `utils/logging.py`,
`pyproject.toml`), ~8 ficheros de test, 3 workflows, 1 script

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Cumplimiento en esta feature | Estado |
|---|---|---|
| I. Solo librería | No se añade nada de servidor. El MCP sigue en el paquete (incumplimiento previo, registrado en `MEJORAS.md`; se elimina en otra feature). Se arregla su `ImportError` en 3.10 porque la suite debe estar verde. | Cumple (deuda conocida, no nueva) |
| II. API estable y SemVer | Sin cambios incompatibles ([contracts/public-api.md](contracts/public-api.md)); `timeout=` vuelve como añadido compatible. `__version__` no cambia (release única 3.0.0). | Cumple |
| III. Test primero | Cada bug (A2, A3, regresión de `PeliasClient`) con test que falla antes; los tests ocultos se activan y sus fallos se corrigen en el código. Suite por defecto sin red con bloqueo `autouse`. | Cumple |
| IV. Calidad obligatoria | Es el objetivo: `ci.yml` en push/PR y `publish.yml` depende de él. | Cumple |
| V. Transporte inyectable | Fuera de alcance; no se empeora (no se añade más acoplamiento a `httpx`). | Cumple (deuda conocida) |
| VI. Python ≥3.10 | ruff `py310`, matriz de CI 3.10–3.12, `datetime.UTC` corregido. | Cumple |
| VII. Dependencias mínimas | Sin dependencias de usuario nuevas; `pyproj` solo en extra `dev` (justificado en R7); sin `pytest-socket` ni `nest_asyncio`. | Cumple |
| Restricción: errores en `GeoFinderError` | La validación de `features` lanza `ServiceError`. | Cumple |

**Resultado:** pasa. Re-evaluado tras la fase 1: sin cambios.

## Project Structure

### Documentation (this feature)

```text
specs/001-estabilizar-libreria/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── public-api.md
│   ├── icgc-contract.md
│   └── ci-workflows.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
geofinder/
├── pelias.py                  # R1: restaurar desde 1877113^ + endpoints nuevos
├── geofinder.py               # R2 find_batch, R3 _sync
└── utils/logging.py           # R5 timezone.utc

tests/
├── conftest.py                # bloqueo de red autouse salvo marca integration
├── unit/
│   ├── test_batch_options.py          # nuevo (A2)
│   ├── test_sync_api.py               # nuevo (A3)
│   ├── test_pelias_client.py          # nuevo/ampliado (timeout=, features)
│   ├── test_models_real_fixtures.py   # nuevo (FR-019)
│   └── test_parsing.py                # 2 tests pasan a mock
├── integration/               # se quita la marca integration a los tests sin red
├── functional/
│   └── test_integration_install.py    # A4 versión
├── contract/                  # nuevo
│   ├── schema.py
│   ├── conftest.py            # sondeo de disponibilidad
│   └── test_icgc_contract.py
└── fixtures/icgc/*.json       # nuevas, capturadas

scripts/capture_icgc_fixtures.py       # nuevo

.github/workflows/
├── ci.yml                     # nuevo
├── publish.yml                # needs: checks + tag == __version__
└── contract.yml               # nuevo

pyproject.toml                 # ruff py310, marcador contract, pyproj en dev
```

**Structure Decision**: paquete único existente (`geofinder/`) con tests por tipo; se añade
`tests/contract/` para separar los tests contra el servicio real de los de integración interna.

## Orden de implementación

US4 (P2) va antes que US3 (P1): el CI de US3 solo puede comprobarse con la base ya en verde, y US5
necesita el `pelias.py` restaurado.

1. **Base verde de verdad**: R7 (marcas, bloqueo de red, `pyproj` en dev) → aparecen los fallos
   ocultos. Es el «test que falla» de la regresión de `PeliasClient`.
2. **R1** `pelias.py` → pasan `test_malformed_json_response` y `test_latency_spike_causing_timeout`;
   ruff/mypy de `pelias.py` en verde.
3. **R5** logging, **R6** ruff py310, **R4** test de versión → suite y lint verdes en 3.10–3.12.
4. **R2** `find_batch` y **R3** `_sync`, cada uno test primero.
5. **R10** script de captura + fixtures + tests de conversión; **R9** esquema y tests de contrato.
6. **R8** workflows `ci.yml`, `publish.yml`, `contract.yml`.
7. Actualizar `MEJORAS.md` (A1–A5, D6, D7 marcados) y `CHANGELOG.md` (`[Unreleased]`).

## Complexity Tracking

No hay violaciones de la constitución que justificar.
