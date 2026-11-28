# Implementation Plan: Quitar el servidor MCP del paquete

**Branch**: `develop` (feature `004-quitar-mcp`) | **Date**: 2026-11-28 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-quitar-mcp/spec.md`

## Summary

Eliminar del paquete el servidor MCP (`geofinder/mcp_server.py`), el comando `geofinder-icgc`, el
extra `mcp`, `fastmcp` de `dev`, las palabras clave y el clasificador de servidor, los tests y la
documentación del MCP (MEJORAS D1, D2, D10), con su sección de migración en el CHANGELOG. Un test
nuevo, sin red, comprueba en los metadatos instalados que no queda nada de servidor. Detalle en
[research.md](research.md); lo que desaparece en [contracts/removals.md](contracts/removals.md).

## Technical Context

**Language/Version**: Python ≥3.10 (CI: 3.10, 3.11, 3.12)

**Primary Dependencies**: `pydantic>=2`, `httpx>=0.27`; se elimina `fastmcp` (extra `mcp` y `dev`)

**Storage**: N/A

**Testing**: `pytest`; metadatos del paquete instalado con `importlib.metadata` (sin red)

**Target Platform**: librería en PyPI

**Project Type**: library

**Performance Goals**: N/A

**Constraints**: la API exportada (`geofinder.__all__`) no cambia; sin dependencias nuevas

**Scale/Scope**: 1 módulo, 2 ficheros de test MCP, 1 test funcional sin tests reales, 1 guía, 1
vídeo, `pyproject.toml`, `uv.lock` y 6 documentos

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Estado | Cómo |
|---|---|---|
| I. Solo librería | Cumple | Es el objetivo de la feature: sin servidor ni `fastmcp`, tampoco como extra. |
| II. API estable / SemVer | Cumple | Desaparecen el módulo, el comando y el extra → 3.0.0 con filas en «Migración». Sin aviso de obsolescencia: la eliminación la exige el principio I (excepción prevista en II). `__all__` no cambia. |
| III. Test primero | Cumple | El test de metadatos (research R3) se escribe antes y falla mientras existan extra, comando o módulo. Los tests eliminados solo probaban el MCP (justificado en el commit). |
| IV. Calidad obligatoria | Cumple | ruff, mypy y pytest en 3.10–3.12. |
| V. Transporte inyectable | Cumple | Sin cambios; la documentación del adaptador `SafeHTTP` se mantiene. |
| VI. Python ≥3.10 | Cumple | El test usa `importlib.metadata` (stdlib 3.8+), no `tomllib` (3.11+). |
| VII. Dependencias mínimas | Cumple | Se quita una dependencia; ninguna nueva. |

Re-check tras Phase 1: sin cambios.

## Project Structure

### Documentation (this feature)

```text
specs/004-quitar-mcp/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/removals.md
├── checklists/requirements.md
└── tasks.md             # /speckit-tasks
```

### Source Code (repository root)

```text
geofinder/mcp_server.py                      # ELIMINAR
pyproject.toml                               # extra mcp, fastmcp en dev, scripts, keywords, classifier
uv.lock                                      # regenerar sin fastmcp
README-MCP.md, assets/media/reverse.mp4      # ELIMINAR
README.md, README-DEV.md, README-ARQ.md,
COOKBOOK.md, FORK.md                         # quitar el MCP como parte del paquete
CHANGELOG.md                                 # filas en «Migración» + Removed

tests/
├── mcp_server/                              # ELIMINAR
├── functional/test_module_run.py            # ELIMINAR (script sin tests; importa un módulo inexistente)
├── functional/test_integration_install.py   # test_works_without_fastmcp → test sin MCP
└── unit/test_packaging.py                   # NUEVO: metadatos sin servidor (FR-006)
```

**Structure Decision**: proyecto único existente; solo eliminaciones y un test nuevo.

## Orden de implementación

1. Test de metadatos que falla (US1).
2. `pyproject.toml`, `uv.lock`, borrar el módulo y los tests MCP → test en verde (US1).
3. CHANGELOG «Migración» (US2).
4. Documentación y test funcional (US3).
5. Gate en 3.10–3.12, `uv build` y revisión del wheel; MEJORAS.

## Complexity Tracking

Sin violaciones de la constitución.
