# Tasks: Quitar el servidor MCP del paquete

**Input**: Design documents from `specs/004-quitar-mcp/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/removals.md, quickstart.md

**Tests**: obligatorios (FR-006, constitución III). El test de metadatos se escribe primero y debe
fallar mientras existan el extra, el comando o el módulo. Los tests que se eliminan solo probaban
el MCP (research R4); se justifica en el commit.

**Organization**: por historia. US1 es la eliminación en sí; US2 (migración) y US3 (documentación
y tests funcionales) dependen de US1 solo en que describen lo eliminado, y tocan ficheros
distintos.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Ejecutar la línea base (`uv run --no-sync ruff check .`, `uv run --no-sync mypy geofinder`, `uv run --no-sync pytest`) y anotar el resultado (esperado 431 passed, 17 skipped) en «Notas de ejecución» de specs/004-quitar-mcp/tasks.md

---

## Phase 2: Foundational

Sin tareas: no hay infraestructura compartida que preparar.

---

## Phase 3: User Story 1 — Instalar la librería sin nada de servidor (P1) 🎯 MVP

**Goal**: el paquete no contiene el servidor, el comando ni dependencias de servidor (FR-001–FR-004).

**Independent Test**: `uv run pytest tests/unit/test_packaging.py` y la revisión del wheel de quickstart §3.

### Tests US1 (escribir primero, deben fallar)

- [X] T002 [US1] Crear tests/unit/test_packaging.py (research R3), con `importlib.metadata.distribution("geofinder-icgc")` y sin red: (a) `Provides-Extra` no contiene `mcp` y es exactamente `{"gdal", "pyproj", "all", "dev", "docs"}` (data-model.md); (b) ninguna `Requires-Dist` contiene `fastmcp` ni `fastapi` (sin distinguir mayúsculas); (c) `distribution.entry_points` está vacío; (d) `Keywords` (una sola cadena; separar por comas y quitar espacios) no contiene `mcp` ni `fastapi`; (e) ningún `Classifier` es `Framework :: FastAPI`; (f) `importlib.util.find_spec("geofinder.mcp_server") is None`. FR-004 (API exportada sin cambios) ya lo cubre `test_all_exports_unchanged` de tests/unit/test_public_api.py, que no se toca. Ejecutarlo y comprobar que (a)–(f) fallan

### Implementación US1

- [X] T003 [US1] En pyproject.toml: borrar el extra `mcp` (y su comentario «Servidor MCP»), la línea `"fastmcp>=2.13.0",  # Para desarrollo del servidor MCP` de `dev`, la sección `[project.scripts]` completa, `"fastapi"` y `"mcp"` de `keywords` y `"Framework :: FastAPI"` de `classifiers`
- [X] T004 [US1] Eliminar geofinder/mcp_server.py y tests/mcp_server/ completo (`__init__.py`, `test_mcp_tools.py`, `test_mcp_standalone.py`)
- [X] T005 [US1] Ejecutar `uv lock` y comprobar que `grep -c fastmcp uv.lock` da 0 y que no queda `name = "mcp"` (dependencia de `fastmcp`); después `uv sync --extra dev` y comprobar que `uv run --no-sync python -c "import fastmcp"` falla con `ModuleNotFoundError`
- [X] T006 [US1] Ejecutar tests/unit/test_packaging.py (todo en verde) y la suite completa; anotar en «Notas de ejecución» cuántos tests se han eliminado con tests/mcp_server/

**Checkpoint**: el paquete ya no trae servidor; la API pública no cambia.

---

## Phase 4: User Story 2 — Saber qué hacer si usaba el MCP de este paquete (P1)

**Goal**: filas de migración en el CHANGELOG (FR-009, SC-004).

**Independent Test**: leer `### Migration` en CHANGELOG.md y cruzarlo con contracts/removals.md.

- [X] T007 [P] [US2] En CHANGELOG.md, bajo `## [Unreleased]` → `### Migration`, añadir al final de la tabla las tres filas de specs/004-quitar-mcp/contracts/removals.md en inglés (extra `mcp`; comando `geofinder-icgc`; módulo `geofinder.mcp_server`, incluidos `python -m geofinder.mcp_server` y `fastmcp run geofinder/mcp_server.py:mcp`), cada una con «Pin `geofinder-icgc<3` until the new MCP server (separate repository on `mcp-secure-core`) is released»; y añadir una sección `### Removed` con una línea que lo resuma y cite el principio «library only». No tocar las entradas históricas

---

## Phase 5: User Story 3 — Documentación y tests sin rastro del MCP (P2)

**Goal**: FR-005, FR-007, FR-008; SC-002, SC-003.

**Independent Test**: quickstart §4 (`git grep`) solo devuelve menciones permitidas; la suite pasa sin saltos por dependencias de servidor.

### Tests funcionales

- [X] T008 [P] [US3] Eliminar tests/functional/test_module_run.py (no tiene funciones `test_*` e importa `geofinder.mcp.server`, que no existe; research R1)
- [X] T009 [P] [US3] En tests/functional/test_integration_install.py sustituir `test_works_without_fastmcp` por `test_no_mcp_server`: `GeoFinder()` se instancia y `import geofinder.mcp_server` lanza `ModuleNotFoundError` (con `pytest.raises`); sin `try/except` que acepte ambos casos

### Documentación (ficheros distintos, en paralelo)

- [X] T010 [P] [US3] Eliminar README-MCP.md y assets/media/reverse.mp4; si assets/media/ queda vacío, eliminar también el directorio; comprobar con `git grep -n "reverse.mp4\|README-MCP"` que no queda ninguna referencia fuera de specs/ y CHANGELOG.md
- [X] T011 [P] [US3] README.md: quitar el bloque de instalación «With MCP server support (AI integration)» / `pip install geofinder-icgc[mcp]`, el enlace a README-MCP.md de «Documentation» y el de modelcontextprotocol.io de «Resources»; añadir una frase en «Documentation» o junto a «Custom HTTP transport»: el servidor MCP se distribuye aparte (repositorio sobre `mcp-secure-core`) desde 3.0.0
- [X] T012 [P] [US3] README-DEV.md: quitar `mcp_server/` del árbol de tests, la sección «🌐 MCP Server Development» completa (instalación `[mcp,...]`, ejecución, testing, «Estructura del Código MCP») y el enlace a la documentación de FastMCP; revisar que el índice o enlaces internos del documento no apunten a la sección borrada
- [X] T013 [P] [US3] README-ARQ.md: quitar el MCP de la capa de presentación (texto y diagrama: queda solo la API pública), la sección «3. `mcp_server.py` - Servidor MCP (Async)», la tabla «Herramienta MCP → Método GeoFinder → …» (convertirla en «Método GeoFinder → Método PeliasClient → Endpoint ICGC» si aporta, o quitarla), los ejemplos de flujo que empiezan en «[Herramienta MCP]» (reescribirlos empezando en el método de GeoFinder), las referencias a líneas de mcp_server.py, la frase «Aunque hay 9 herramientas MCP…» y el enlace a geofinder/mcp_server.py; renumerar las secciones si hace falta
- [X] T014 [P] [US3] COOKBOOK.md: quitar el bloque `# With MCP server for AI` / `pip install -e ".[mcp,pyproj]"` y el enlace a README-MCP.md; revisar con `grep -n -i mcp COOKBOOK.md` que no queda ninguna receta del servidor (si la hay, reescribirla con la API de la librería o quitarla)
- [X] T015 [P] [US3] FORK.md: en los añadidos del fork, sustituir la línea de `geofinder/mcp_server.py` y «✅ MCP (Model Context Protocol) server for AI assistants» por una nota: el servidor MCP estuvo incluido hasta 2.4.2 y desde 3.0.0 vive en un repositorio aparte

### Verificación US3

- [X] T016 [US3] Ejecutar `git grep -n -i -e mcp -e fastapi -- . ':!specs' ':!.specify' ':!.claude' ':!CHANGELOG.md'` (quickstart §4) y comprobar que solo aparecen las referencias a `mcp-secure-core`/`SafeHTTP` de geofinder/transport.py y tests/unit/test_transport_geofinder.py y las notas de separación de README.md y FORK.md (`uv.lock` no debe aparecer); anotar el resultado en «Notas de ejecución»

---

## Phase 6: Polish & Cross-Cutting

- [X] T017 Marcar D1, D2 y D10 como hechos en MEJORAS.md (local) con referencia a esta feature
- [X] T018 Gate final: ruff, mypy y pytest con `UV_PYTHON=3.10`, `3.11` y `3.12` (`uv run --extra dev ...`); comprobar con `-rs` que los únicos tests saltados son los de `--integration`; anotar resultados
- [X] T019 Quickstart §3: `uv build --wheel -o <scratchpad>/dist`, y con `unzip -l` comprobar que el wheel no contiene `mcp_server.py` ni `entry_points.txt`; anotar el resultado

---

## Dependencies & Execution Order

- Phase 1 → US1 (T002 antes que T003–T005; T006 al final).
- US2 y US3 tras US1 (describen lo eliminado); entre sí son independientes.
- T016 tras T010–T015. Polish al final.

### Paralelo

- US2 (T007) y todo US3 de T008 a T015 tocan ficheros distintos: se pueden hacer juntos.

## Implementation Strategy

1. **MVP**: US1 (el paquete deja de traer servidor) — un commit.
2. US2 + US3: migración, documentación y tests funcionales — un commit.
3. Polish: gate en 3.10–3.12 y wheel.
4. Commits sin coautoría; suite en verde antes de cada uno.

## Notas de ejecución

- T001: línea base 431 passed, 17 skipped; ruff y mypy limpios.
- T005: `uv.lock` sin `fastmcp` ni `mcp` (y su árbol de dependencias); `import fastmcp` →
  `ModuleNotFoundError`.
- T006: se eliminan los 52 tests de tests/mcp_server/; suite 384 passed (431 − 52 + 5 nuevos),
  17 skipped.
- T010: `assets/media/` queda vacío y desaparece (git no guarda directorios); `assets/pics/` sigue.
- T012: README-DEV no tenía `.env.example` ni la librería lee variables de entorno; la sección
  del servidor se quita entera y «Verificar Compatibilidad» y «API Dual» pasan a «Async and Sync
  APIs».
- T013: README-ARQ: capa de presentación solo con la API pública, tabla «Mapeo de Llamadas» sin
  columna MCP, ejemplos que empiezan en el método de GeoFinder (pasos renumerados).
- T016: además de las menciones previstas aparecen (a) los tests nuevos que comprueban que el MCP
  no está (`test_packaging.py`, `test_no_mcp_server`) y (b) las recetas FastAPI de COOKBOOK.md:
  enseñan a usar la librería dentro de una app FastAPI del usuario, no son parte del paquete ni
  una dependencia; se mantienen. `uv.lock` no aparece.
- T018: ruff, mypy y pytest en verde con 3.10, 3.11 y 3.12: 384 passed, 17 skipped; los 17 saltos
  son todos «need --integration option to run».
- T019: `uv build --wheel`: el wheel contiene solo `geofinder/` (14 módulos) y `dist-info`; sin
  `mcp_server.py` ni `entry_points.txt`; METADATA sin extra `mcp`, sin `fastmcp`/`fastapi`, sin
  `Framework :: FastAPI` y con keywords sin `mcp`/`fastapi`.
