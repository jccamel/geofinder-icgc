# Research: Quitar el servidor MCP del paquete

Sin incógnitas abiertas.

## R1. Inventario (búsqueda de «mcp», «fastmcp», «fastapi» fuera de specs y `.specify`)

| Elemento | Acción |
|---|---|
| `geofinder/mcp_server.py` | eliminar |
| `pyproject.toml`: extra `mcp`, `fastmcp` en `dev`, `[project.scripts] geofinder-icgc`, keywords `fastapi`/`mcp`, classifier `Framework :: FastAPI` | eliminar |
| `uv.lock` (`fastmcp` y su árbol) | regenerar con `uv lock` |
| `tests/mcp_server/` (`test_mcp_tools.py`, `test_mcp_standalone.py`) | eliminar |
| `tests/functional/test_module_run.py` | eliminar: no tiene funciones `test_*` (pytest no ejecuta nada) e importa `geofinder.mcp.server`, que no existe |
| `tests/functional/test_integration_install.py::test_works_without_fastmcp` | sustituir por un test que comprueba que el módulo del servidor no existe |
| `README-MCP.md`, `assets/media/reverse.mp4` (solo lo usa `README-MCP.md`) | eliminar |
| `README.md` (instalación `[mcp]`, enlaces a README-MCP y modelcontextprotocol.io) | quitar |
| `README-DEV.md` (sección «MCP Server Development», `tests/mcp_server/`, FastMCP en recursos) | quitar |
| `README-ARQ.md` (capa de presentación MCP, sección `mcp_server.py`, tabla herramienta→método, ejemplos) | reescribir sin MCP |
| `COOKBOOK.md` (instalación `[mcp]`, enlace a README-MCP) | quitar |
| `FORK.md` (MCP como añadido del fork) | indicar que se separó a otro repositorio en 3.0.0 |
| `geofinder/transport.py` (ejemplo de adaptador para `SafeHTTP` de `mcp-secure-core`) | se mantiene: es la referencia permitida al servidor aparte |
| `CHANGELOG.md` (entradas históricas) | se mantienen; se añaden filas de migración |
| `geofinder/utils/logging.py` (solo lo usaba el MCP) | se mantiene (spec, Assumptions) |

## R2. Migración

- **Decision**: tres filas en «Migración» (extra `mcp`, comando `geofinder-icgc`, módulo
  `geofinder.mcp_server`) con «fijar `geofinder-icgc<3` hasta que se publique el servidor nuevo
  (repositorio aparte sobre `mcp-secure-core`)»; y una entrada en `### Removed`.
- **Rationale**: principio II; no hay todavía nombre ni URL del servidor nuevo, así que no se
  inventan.
- **Alternatives considered**: dejar un módulo `geofinder.mcp_server` que lance un error
  explicativo (contradice el principio I: el paquete seguiría conteniendo el módulo).

## R3. Cómo comprobar que el paquete no trae servidor (FR-006)

- **Decision**: `tests/unit/test_packaging.py` lee los metadatos del paquete instalado con
  `importlib.metadata.distribution("geofinder-icgc")`: `Provides-Extra` sin `mcp`, ninguna
  `Requires-Dist` con `fastmcp`/`fastapi`, ningún entry point, `Keywords` sin `mcp`/`fastapi`,
  `Classifier` sin `Framework :: FastAPI`; y `importlib.util.find_spec("geofinder.mcp_server")`
  es `None`.
- **Rationale**: sin red y válido en 3.10 (`tomllib` no existe en 3.10); `uv run` sincroniza la
  instalación editable con `pyproject.toml`, así que los metadatos son los actuales. El contenido
  del wheel se revisa además con `uv build` en el gate (quickstart), sin convertirlo en test
  porque construir requiere descargar el backend.
- **Alternatives considered**: construir el wheel en el test (lento y con red); parsear
  `pyproject.toml` a mano (frágil).

## R4. Tests que se eliminan (constitución III)

`tests/mcp_server/*` prueban solo el servidor y `test_module_run.py` no contiene tests; se eliminan
con el módulo. `test_works_without_fastmcp` cambia porque el comportamiento que fijaba (el
servidor puede importarse si `fastmcp` está) desaparece a propósito. Se justifica en el commit.
