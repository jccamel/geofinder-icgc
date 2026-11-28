# Research: Estabilización de la librería

Investigación del 2026-11-28 sobre `develop` (`e57e5aa`). Cada apartado: decisión, razón, alternativas.

## Hallazgos que cambian el alcance

Ejecutando la suite con `--integration` y con la red bloqueada (sockets parcheados):

| Hallazgo | Evidencia | Efecto en la spec |
|---|---|---|
| `1877113` eliminó `timeout=` de `PeliasClient` y la validación de `features` | `git diff -w 1877113^ 1877113`; fallan `test_malformed_json_response` y `test_latency_spike_causing_timeout` | FR-006 ampliado |
| 36 tests sin red de `tests/integration/` nunca se ejecutan | `conftest.py` salta todo lo marcado `integration` sin `--integration`; con red bloqueada pasan todos salvo los anteriores y `test_batch.py` | FR-020 |
| 2 tests «unitarios» acceden a red | `tests/unit/test_parsing.py::test_find_with_size` y `::test_response_performance_metadata` fallan con red bloqueada | FR-020 |
| `utils/logging.py` no importa en Python 3.10 | `from datetime import UTC` → `ImportError` en 3.10; `tests/mcp_server/test_mcp_tools.py` no se puede recoger | FR-007 ampliado |
| `pyproj` no está en las dependencias de desarrollo | `test_batch.py` falla con `ImportError: Se requiere GDAL o pyproj…` | R7 |
| ruff con `py310` no añade errores nuevos | `ruff check --target-version py310` → los mismos 10 de `pelias.py` | D6 es trivial |

Tests que acceden de verdad a red: `tests/functional/test_integration_icgc.py` (4) y
`tests/integration/test_batch.py` (3).

## R1. Recuperar `pelias.py`

- **Decisión:** partir de `git show 1877113^:geofinder/pelias.py` (incluye tipado `8b2379b`/`3fff11f`
  y lint `bf90b11`) y aplicar solo los cambios funcionales de `1877113`: endpoints
  `/geocodificador/cerca|invers|autocompletar` y el ejemplo del docstring con `https://eines.icgc.cat`.
  Se recuperan `timeout: float | None = None` (prioridad sobre `default_timeout`) y la validación
  «sin `features` → `ServiceError`».
- **Razón:** es la última versión revisada y publicada (2.4.0); `1877113` editó una copia vieja.
  Recuperar `timeout=` es un añadido compatible respecto a la 2.4.2 (SemVer MINOR, dentro de 3.0.0).
- **Alternativas:** re-tipar a mano la versión actual (más trabajo y riesgo de divergir de lo
  publicado en 2.4.0); `ruff --fix` + anotaciones mínimas (no recupera lo perdido).

## R2. `find_batch` y `find_reverse_batch`

- **Decisión:** llamar a `find_response(query, default_epsg, use_cache=use_cache)` con palabra clave.
  `find_reverse_batch` ya pasa bien sus argumentos; se fija con test. La firma pública no cambia (no se
  añade `size` a `find_batch`, que queda para otra feature).
- **Test que falla antes:** mock con 5 features; `find_batch(["X"])[0].count == 5` (hoy 1) y
  `use_cache=False` dos veces → 2 llamadas al servicio (hoy 1).

## R3. `_sync`

- **Decisión:**
  1. `asyncio.get_running_loop()`; si no lanza, hay loop: `coro.close()` y `RuntimeError` con el
     mensaje de usar `await`. Se comprueba antes de crear nada.
  2. Sin loop: `asyncio.run(self._run_then_reset(coro))`, donde el envoltorio espera la corrutina y,
     en `finally`, cierra y descarta el cliente Pelias **en el mismo loop** y recrea `_client_lock`.
- **Razón:** `get_running_loop` no está deprecado y solo mira el hilo actual (caso borde de hilos).
  Cerrar el cliente httpx en el loop que lo creó evita el `asyncio.run(self._reset_client())` actual,
  que cierra transportes de un loop ya cerrado y traga la excepción. Recrear el lock evita
  «bound to a different event loop» en 3.10+ si hubo contención.
- **Cliente externo** (`http_client=`): `PeliasClient.close()` no lo cierra (ya es así); el reset solo
  descarta el `PeliasClient` propio. Usar un cliente externo con la API síncrona sigue siendo
  responsabilidad del usuario (documentado, sin cambio).
- **Alternativas:** `nest_asyncio` (dependencia nueva, viola VII); ejecutar en un hilo aparte cuando hay
  loop (oculta el error de diseño del llamador y no es lo que pide la spec).
- **Tests:** dentro de un test async → `RuntimeError` con «await», y `-W error::RuntimeWarning` para
  detectar «coroutine was never awaited»; dos `find_sync` seguidos fuera de loop; ningún
  `DeprecationWarning` con `-W error::DeprecationWarning`.

## R4. Test de versión

- **Decisión:** `geofinder.__version__ == importlib.metadata.version("geofinder-icgc")`.
- **Razón:** el paquete se instala editable con `uv sync`; la versión instalada sale de
  `[tool.setuptools.dynamic]`, que lee `__version__`, así que detecta desajustes reales sin literal.

## R5. `utils/logging.py`

- **Decisión:** `from datetime import timezone` y usar `timezone.utc` (o `UTC = timezone.utc`).
- **Razón:** existe en todas las versiones soportadas; corrige mypy (`python_version = "3.10"`) y el
  `ImportError` real en 3.10.

## R6. Versión objetivo de ruff

- **Decisión:** `target-version = "py310"`. Sin cambios de código derivados (verificado).

## R7. Marcas de tests y dependencias de desarrollo

- **Decisión:**
  - Quitar la marca `integration` de los tests sin red de `tests/integration/` (se ejecutan siempre).
  - Mantener la marca en `test_integration_icgc.py` y `test_batch.py`; mover ambos a `tests/contract/`
    si encajan, o dejarlos donde están con su marca.
  - Los dos tests de `test_parsing.py` que acceden a red pasan a usar el mock (`pelias_mock`).
  - Añadir `pyproj>=3.0` al extra `dev` (justificación VII: los tests de transformaciones y de
    búsqueda por coordenadas lo necesitan; no afecta a las dependencias de usuario).
  - Mantener la opción `--integration` del `conftest.py` (mecanismo existente).
- **Detección de red en CI:** el job de CI ejecuta pytest sin `--integration`; un test sin marca que
  acceda a red fallará solo si no hay red, así que se añade un fixture `autouse` que bloquea sockets
  salvo en tests marcados `integration` (sin dependencia nueva: parche de `socket.socket.connect`).
- **Alternativas:** `pytest-socket` (dependencia nueva para algo de 15 líneas).

## R8. CI y publicación (GitHub Actions)

- **Decisión:**
  - `.github/workflows/ci.yml`: `on: push`/`pull_request` a `develop` y `master`, más
    `workflow_call`. Matriz `python-version: ["3.10", "3.11", "3.12"]`. Pasos: `actions/checkout`,
    `astral-sh/setup-uv` (versión fijada), `uv sync --extra dev --python ${{ matrix.python-version }}`,
    `uv run ruff check .`, `uv run mypy geofinder`, `uv run pytest`.
  - `publish.yml`: nuevo job `checks: uses: ./.github/workflows/ci.yml`; `build: needs: checks`; y un
    paso que falla si el tag `vX.Y.Z` no coincide con `geofinder.__version__`.
  - Acciones fijadas a versión mayor como ya hace el repo (`@v4`, `@v5`); `pypa/gh-action-pypi-publish`
    sigue en `release/v1` (recomendación oficial).
- **Razón:** un solo origen de comprobaciones para push/PR y para publicar; uv ya es el gestor del repo
  (`uv.lock`).
- **Alternativas:** duplicar pasos en `publish.yml` (divergen con el tiempo); tox/nox (otra herramienta).

## R9. Tests de contrato del ICGC

- **Decisión:**
  - `tests/contract/test_icgc_contract.py`, marcados `integration` y `contract` (nuevo marcador
    registrado en `pyproject.toml`).
  - Usan `PeliasClient` real con su configuración por defecto (prueban los endpoints tal como los
    llama la librería) y validan el dict crudo contra un esquema declarativo por capa
    (`tests/contract/schema.py`), descrito en [data-model.md](data-model.md).
  - Casos: ver [contracts/icgc-contract.md](contracts/icgc-contract.md).
  - **Disponibilidad vs contrato:** un fixture síncrono de sesión hace el sondeo con `asyncio.run`
    (pytest-asyncio 1.3.0 exige `loop_scope="session"` para fixtures asíncronos de sesión; se evita) y
    el cliente de cada test es un fixture de función. Si el sondeo falla por conexión, timeout o 5xx,
    cada test falla con `pytest.fail("ICGC_NO_DISPONIBLE: …")`. Un 4xx es cambio de contrato
    (`CONTRATO: <endpoint> <caso>: HTTP <código>`). Los casos viven en `tests/contract/cases.py`, que
    comparten tests y script de captura (el script añade la raíz del repo a `sys.path`). Los fallos de
    contrato son `AssertionError` con `CONTRATO: <endpoint> <búsqueda> <capa>: <campo> <problema>`.
    Ambos ponen el job en rojo (visible), pero el mensaje los distingue.
  - Sin reintentos extra en el test: el cliente ya reintenta (3 intentos con backoff).
- **Workflow:** `.github/workflows/contract.yml`, `schedule` semanal (lunes 06:00 UTC) y
  `workflow_dispatch`; ejecuta `uv run pytest --integration -m contract`. GitHub notifica por correo
  los fallos de workflows programados a quien los mantiene. No bloquea `ci.yml` ni `publish.yml`.
- **Alternativas:** abrir una issue automática al fallar (más permisos y ruido; se puede añadir
  después); tests de snapshot del JSON completo (fallarían con cada cambio de datos).

## R10. Fixtures reales

- **Decisión:**
  - `scripts/capture_icgc_fixtures.py`: captura una respuesta por caso del contrato y la guarda,
    recortada a 2 features por capa, en `tests/fixtures/icgc/<caso>.json`, con un campo
    `_captured` (fecha y URL relativa sin parámetros sensibles; no hay credenciales).
  - Tests sin red de conversión (`tests/unit/test_models_real_fixtures.py`): `GeoResult.from_icgc_feature`
    sobre cada fixture produce nombre no vacío, coordenadas en Cataluña, tipo esperado por capa.
  - Test sin red de conformidad: cada fixture cumple el mismo esquema que el contrato
    (`tests/contract/schema.py` se importa sin red).
  - Los mocks mínimos de reintentos/transporte no se tocan.
- **Razón:** el parseo se prueba con la forma real sin depender de red; si el contrato cambia, se
  recapturan las fixtures y los tests de conversión muestran el impacto.

## Comportamiento observado del servicio (fijado, no corregido)

Recogido en `MEJORAS.md` B8–B12: `size` por capa; direcciones antes que topónimos en `cerca`; capas
`topo1`/`topo2` en `cerca` y `tops` en `invers`; sin `addendum.scn` ni `id`; sin `text` → 200 vacío.
Los tests de contrato fijan nombres de capa y estructura; no fijan orden ni número de resultados.
