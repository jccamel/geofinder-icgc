# Implementation Plan: Interpretación de direcciones catalanas

**Branch**: `feat/address-parsing` (feature `005-interpretar-direcciones`) | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-interpretar-direcciones/spec.md`

## Summary

Reconocer como direcciones los textos con ortografía catalana (apóstrofo, punto volado, guion), portal
con letra y código postal, y dejar de anteponer «Carrer» a una calle que ya trae su tipo de vía.

Enfoque: el patrón actual **no se toca y se prueba primero**; solo si no encaja se prueba uno ampliado,
con guardas. Así, lo que hoy es una dirección conserva sus datos por construcción. El código postal se
separa antes, y solo si el resto sigue siendo una dirección. Medido con un prototipo sobre las 106.882
calles con nombre de Cataluña: de 84,9 % a 99,8 % bien interpretadas, y 0 de 210.242 topónimos cambian
de tipo. Detalle en [research.md](research.md); reglas en
[contracts/address-parser.md](contracts/address-parser.md).

## Technical Context

**Language/Version**: Python ≥3.10 (CI: 3.10, 3.11, 3.12)

**Primary Dependencies**: `pydantic>=2`, `httpx>=0.27` (sin dependencias nuevas; `re` y `unicodedata`)

**Storage**: N/A (fixture JSON nueva con tipos de vía y una muestra de calles)

**Testing**: `pytest`, `pytest-asyncio`; red bloqueada; marca `contract` para el ICGC real

**Target Platform**: librería en PyPI

**Project Type**: library

**Performance Goals**: sin coste apreciable frente a una petición de red; las expresiones se compilan
una vez y no tienen retroceso exponencial con textos largos

**Constraints**: cambios solo aditivos en la API; ningún texto cambia de tipo salvo los de la spec

**Scale/Scope**: `geofinder/query.py`, un módulo privado nuevo, `find_address` y tests

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Estado | Cómo |
|---|---|---|
| I. Solo librería | Cumple | Solo análisis de texto y construcción de la consulta. |
| II. API estable / SemVer | Cumple | Un campo opcional nuevo (`AddressQuery.postal_code`) y ninguna firma cambia → MINOR, 3.2.0. |
| III. Test primero | Cumple | La tabla del contrato se escribe antes y falla. No se modifica ninguna fila existente. |
| IV. Calidad obligatoria | Cumple | ruff, mypy y pytest en 3.10–3.12. |
| V. Transporte inyectable | Cumple | Sin cambios. |
| VI. Python ≥3.10 | Cumple | Nada posterior a 3.10. |
| VII. Dependencias mínimas | Cumple | Ninguna nueva. |

Re-check tras Phase 1: sin cambios.

## Project Structure

### Documentation (this feature)

```text
specs/005-interpretar-direcciones/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/address-parser.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
geofinder/
├── _street_types.py      # NUEVO: tipos de vía y starts_with_street_type() (único punto, FR-002)
├── query.py              # AddressQuery.postal_code, separación del código postal, patrón ampliado
└── geofinder.py          # find_address: «Carrer» solo si la calle no trae tipo

scripts/
├── capture_street_names.py       # NUEVO: genera la fixture desde la API Territorial
└── evaluate_addresses.py         # NUEVO: SC-006 (todas las calles) y SC-004 (50 direcciones reales)

tests/
├── fixtures/icgc/carrers.json    # NUEVO: todos los tipos de vía y ~200 calles con signos
└── unit/
    ├── test_address_parser.py    # NUEVO: tabla del contrato, guardas y muestra de calles
    ├── test_street_types.py      # NUEVO: FR-001 a FR-003, texto enviado al ICGC
    └── test_query_parser.py      # sin cambios en las filas existentes
```

**Structure Decision**: proyecto único existente. Un módulo privado para los tipos de vía porque lo usan
tanto `query.py` como `geofinder.py`.

## Orden de implementación

1. Fixture `carrers.json` (la necesitan los tests de US1 y US2).
2. US1: tests del texto enviado → `_street_types.py` → `find_address`. Se puede entregar sola.
3. US2: tabla de ortografía y de lo que no debe cambiar → patrón ampliado con guardas.
4. US3: portal con letra, sobre el patrón de US2.
5. US4: `postal_code` y separación previa.
6. Cierre: evaluación completa (SC-006), README, CHANGELOG y `MEJORAS.md`.
7. Con el ICGC disponible: SC-004 y contrato. **Condición para publicar.**

## Riesgos

| Riesgo | Mitigación |
|---|---|
| Quitar «Carrer» empeora algún resultado en el servicio real | SC-004 compara con la 3.1.0 por grupos antes de publicar |
| Una palabra es tipo de vía y también nombre («Pont», «Raval») | Se envía lo que escribió el usuario; el ICGC admite calles sin tipo (R3) |
| La forma «1 B» no es la mejor para buscar | SC-004 incluye 10 portales con letra; la normalización vive en un único punto |
| La pull request #4 cambia antes de fusionarse | La rama parte de ella; se rebasa sobre `develop` tras la fusión |

## Complexity Tracking

Sin violaciones de la constitución.
