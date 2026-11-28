---

description: "Tareas de la feature 001-estabilizar-libreria"
---

# Tasks: Estabilización de la librería

**Input**: `specs/001-estabilizar-libreria/` (plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md)

**Tests**: obligatorios (FR-012 y constitución III): en cada historia, el test se escribe primero y se
comprueba que **falla** antes de tocar el código.

**Organization**: por historia de usuario (spec.md). Rama de trabajo: `develop`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: paralelizable (ficheros distintos, sin dependencias pendientes)
- **[Story]**: US1–US5 de spec.md
- Comandos: `uv run ruff check .`, `uv run mypy geofinder`, `uv run pytest`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: dependencias de desarrollo y configuración de herramientas

- [X] T001 Añadir `"pyproj>=3.0"` al extra `dev` de `pyproject.toml` (comentario: «tests de transformaciones y búsqueda por coordenadas; R7») y ejecutar `uv lock` para actualizar `uv.lock`
- [X] T002 [P] Cambiar `[tool.ruff] target-version = "py312"` a `"py310"` en `pyproject.toml` (D6, FR-009)
- [X] T003 [P] Registrar el marcador `"contract: tests de contrato contra el servicio real del ICGC (requieren --integration)"` en `[tool.pytest.ini_options] markers` de `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: que la suite por defecto ejecute todos los tests sin red y ninguno con red. Destapa los
fallos ocultos que las historias corrigen.

**⚠️ CRITICAL**: ninguna historia empieza hasta terminar esta fase

- [X] T004 En `tests/conftest.py`, `pytest_collection_modifyitems`: sustituir `if "integration" in item.keywords` por `if item.get_closest_marker("integration")` (hoy el nombre del paquete `tests/integration` cuenta como keyword y salta sus 36 tests sin red)
- [X] T005 En `tests/conftest.py`, añadir un fixture `autouse` que, salvo en tests con marca `integration`, parchee `socket.socket.connect` y `asyncio.base_events.BaseEventLoop.create_connection` para lanzar `RuntimeError("Acceso a red bloqueado en tests sin marca integration")` (R7, FR-014; sin dependencias nuevas)
- [X] T006 [P] Añadir `pytestmark = pytest.mark.integration` a `tests/integration/test_batch.py` (sus 3 tests llaman al ICGC real)
- [X] T007 [P] Reescribir `test_find_with_size` y `test_response_performance_metadata` en `tests/unit/test_parsing.py` para usar el fixture `pelias_mock` de `tests/conftest.py` en lugar del servicio real (mock con ≥5 features para «Barcelona»; mismas aserciones)
- [X] T008 Ejecutar `uv run pytest --no-cov -q` y anotar en el commit los fallos que aparecen (esperados: `test_malformed_json_response`, `test_latency_spike_causing_timeout` en `tests/integration/test_complex_failures.py`, y `test_version_available`); no corregirlos aquí

**Checkpoint**: suite sin red completa en ejecución; los fallos restantes son los de las historias.

---

## Phase 3: User Story 1 - Las búsquedas en lote devuelven lo que se pide (Priority: P1) 🎯 MVP

**Goal**: `find_batch` respeta `use_cache` y el tamaño por defecto; `find_reverse_batch` fijado con test.

**Independent Test**: `uv run pytest tests/unit/test_batch_options.py` con servicio simulado.

### Tests for User Story 1 ⚠️ (deben fallar antes de T012)

- [X] T009 [P] [US1] Crear `tests/unit/test_batch_options.py` con `test_find_batch_returns_same_results_as_find_response`: mock con 5 features para «Barcelona»; `(await gf.find_batch(["Barcelona"]))[0].count == (await gf.find_response("Barcelona", use_cache=False)).count == 5`
- [X] T010 [P] [US1] En `tests/unit/test_batch_options.py`, `test_find_batch_use_cache_false_hits_service`: dos `find_batch(["X"], use_cache=False)` seguidos → `pelias_mock.call_count == 2`; y con `use_cache=True` → 1 llamada
- [X] T011 [P] [US1] En `tests/unit/test_batch_options.py`, `test_find_reverse_batch_respects_size_and_cache`: `find_reverse_batch([(2.17, 41.38)], epsg=4326, size=3, use_cache=False)` dos veces → ≤3 resultados por respuesta y 2 llamadas al servicio; y `test_find_batch_preserves_order_with_duplicates`: `["A","B","A"]` → 3 respuestas en ese orden

### Implementation for User Story 1

- [X] T012 [US1] En `geofinder/geofinder.py`, `find_batch._bounded_find`: cambiar `self.find_response(query, default_epsg, use_cache)` por `self.find_response(query, default_epsg, use_cache=use_cache)` (FR-001; sin cambiar la firma pública)
- [X] T013 [US1] Ejecutar `uv run pytest tests/unit/test_batch_options.py tests/unit/test_batch_failures.py` → verde

**Checkpoint**: US1 completa e independiente.

---

## Phase 4: User Story 2 - La API síncrona falla de forma clara dentro de código asíncrono (Priority: P1)

**Goal**: `*_sync` con loop activo → `RuntimeError` claro; sin loop → funciona en llamadas sucesivas, sin avisos.

**Independent Test**: `uv run pytest tests/unit/test_sync_api.py -W error::DeprecationWarning -W error::RuntimeWarning`

### Tests for User Story 2 ⚠️ (deben fallar antes de T017)

- [ ] T014 [P] [US2] Crear `tests/unit/test_sync_api.py` con `test_sync_inside_running_loop_raises_clear_error` (test `async`): `gf.find_sync("Barcelona")` lanza `RuntimeError` cuyo mensaje contiene `"await"`; marcar con `@pytest.mark.filterwarnings("error::RuntimeWarning")` para detectar «coroutine was never awaited»
- [ ] T015 [P] [US2] En `tests/unit/test_sync_api.py`, `test_sync_twice_without_loop` (test síncrono, con `pelias_mock`): dos `gf.find_sync("Barcelona")` seguidos devuelven resultados; `test_sync_after_network_failure`: primera llamada con el mock devolviendo `httpx.ConnectError` (y `max_retries=0`) → `ServiceError`, segunda llamada con respuesta correcta → devuelve resultados (caso límite de spec.md); y `test_sync_emits_no_deprecation_warning` con `@pytest.mark.filterwarnings("error::DeprecationWarning")`
- [ ] T016 [P] [US2] En `tests/unit/test_sync_api.py`, `test_sync_from_thread_without_loop`: llamar a `find_sync` desde un `threading.Thread` mientras el hilo principal ejecuta un loop → devuelve resultados (solo cuenta el loop del hilo actual)

### Implementation for User Story 2

- [ ] T017 [US2] En `geofinder/geofinder.py`, reescribir `_sync` según research.md R3: `try: asyncio.get_running_loop()` → si hay loop, `coro.close()` y `raise RuntimeError("No se pueden usar métodos '_sync' dentro de un entorno asíncrono. Usa 'await' con el método asíncrono correspondiente.")`; si no, `return asyncio.run(self._run_then_reset(coro))`
- [ ] T018 [US2] En `geofinder/geofinder.py`, añadir `async def _run_then_reset(self, coro: Coroutine[Any, Any, T]) -> T`: `try: return await coro` / `finally:` cerrar `self._icgc_client` si existe, ponerlo a `None` y recrear `self._client_lock = asyncio.Lock()`; eliminar la llamada `asyncio.run(self._reset_client())` y el `except Exception: pass` (mantener `_reset_client` para el resto de usos)
- [ ] T019 [US2] Ejecutar `uv run pytest tests/unit/test_sync_api.py tests/integration -W error::DeprecationWarning` → verde

**Checkpoint**: US1 y US2 completas.

---

## Phase 5: User Story 4 - El código base vuelve a pasar sus propias comprobaciones (Priority: P2)

> Se hace antes que US3 porque el CI de US3 necesita la base en verde para poder probarse.

**Goal**: ruff, mypy y pytest en verde en 3.10–3.12; `PeliasClient` recupera tipado, `timeout=` y la validación de `features`.

**Independent Test**: los tres comandos en Python 3.10 y 3.12 (quickstart.md §1).

### Tests for User Story 4 ⚠️ (deben fallar antes de T024)

- [ ] T020 [P] [US4] Crear `tests/unit/test_pelias_client.py`: `test_timeout_kwarg_overrides_default` (`PeliasClient("https://x.example", timeout=0.05).timeout == 0.05` y sin `timeout` → `default_timeout`); `test_missing_features_raises_service_error` (respuesta 200 `{"type": "FeatureCollection"}` → `ServiceError` con «features»); `test_default_endpoints` (`search_call == "/geocodificador/cerca"`, `reverse_call == "/geocodificador/invers"`, `autocomplete_call == "/geocodificador/autocompletar"`; `GeoFinder()._icgc_url == "https://eines.icgc.cat"`)
- [ ] T021 [P] [US4] En `tests/functional/test_integration_install.py:99`, sustituir `assert geofinder.__version__ == "2.4.0"` por `assert geofinder.__version__ == importlib.metadata.version("geofinder-icgc")` (A4, FR-008)
- [ ] T022 [P] [US4] Crear `tests/unit/test_logging_py310.py`: `test_logging_module_imports` (`import geofinder.utils.logging`) y que el formateador JSON emita un timestamp con zona UTC (`+00:00` o `Z`); verificarlo con `uv run --python 3.10 --isolated --extra dev pytest tests/unit/test_logging_py310.py` (falla hoy con `ImportError`)

### Implementation for User Story 4

- [ ] T023 [US4] Ejecutar `git show 1877113^:geofinder/pelias.py` y guardar su salida en `geofinder/pelias.py`
- [ ] T024 [US4] En `geofinder/pelias.py`, aplicar solo los cambios funcionales de `1877113`: defaults `default_search_call="/geocodificador/cerca"`, `default_reverse_call="/geocodificador/invers"`, `default_autocomplete_call="/geocodificador/autocompletar"`, y el ejemplo del docstring `PeliasClient("https://eines.icgc.cat")`; conservar `timeout: float | None = None` y la validación `"features" not in data → ServiceError("Respuesta malformada: falta la clave 'features'")`
- [ ] T025 [P] [US4] En `geofinder/utils/logging.py:4`, sustituir `datetime.UTC` por `datetime.timezone.utc` (FR-007, R5)
- [ ] T026 [US4] Ejecutar `uv run ruff check .`, `uv run mypy geofinder` y `uv run pytest` → 0 errores; después `for v in 3.10 3.11; do uv run --python $v --isolated --extra dev pytest -q --no-cov; done` → 0 fallos (SC-001)

**Checkpoint**: base en verde en todas las versiones soportadas.

---

## Phase 6: User Story 3 - El mantenedor no puede publicar una versión rota (Priority: P1)

**Goal**: CI en push/PR y publicación condicionada a las comprobaciones (contracts/ci-workflows.md).

**Independent Test**: revisar los workflows y, tras subir `develop`, ver `ci.yml` en verde en las 3 versiones.

- [ ] T027 [P] [US3] Crear `.github/workflows/ci.yml`: `on: push`/`pull_request` con `branches: [develop, master]` y `workflow_call`; `permissions: contents: read`; job `checks` con `strategy.matrix.python-version: ["3.10", "3.11", "3.12"]`, `fail-fast: false`; pasos `actions/checkout@v4`, `astral-sh/setup-uv@v6` (con `enable-cache: true`), `uv sync --extra dev --python ${{ matrix.python-version }}`, `uv run ruff check .`, `uv run mypy geofinder`, `uv run pytest`
- [ ] T028 [US3] En `.github/workflows/publish.yml`: añadir job `checks: uses: ./.github/workflows/ci.yml`; en `build` añadir `needs: checks` y, antes de construir, un paso que compare `${GITHUB_REF_NAME#v}` con `python -c "import re;print(re.search(r'__version__ = \"(.+?)\"', open('geofinder/__init__.py').read()).group(1))"` y haga `exit 1` si difieren; añadir `permissions: contents: read` a nivel de workflow (el job de publicación mantiene `id-token: write`)
- [ ] T029 [US3] Validar sintaxis de ambos workflows con `uvx --from actionlint-py actionlint .github/workflows/ci.yml .github/workflows/publish.yml` (si no está disponible, revisión manual contra contracts/ci-workflows.md)

**Checkpoint**: no se puede publicar con comprobaciones en rojo ni con tag ≠ `__version__`.

---

## Phase 7: User Story 5 - Detectar a tiempo los cambios del servicio del ICGC (Priority: P2)

**Goal**: tests de contrato semanales y bajo demanda; fixtures reales para los tests de conversión.

**Independent Test**: `uv run pytest --integration -m contract -v` (red) y `uv run pytest tests/unit/test_models_real_fixtures.py tests/unit/test_fixtures_conform.py` (sin red).

### Esquema y contrato

- [ ] T030 [US5] Crear `tests/contract/__init__.py`; `tests/contract/cases.py` (sin red) con la lista `CASES` de los 7 casos de contracts/icgc-contract.md como datos (`name`, `method` ∈ {`geocode`,`reverse`,`autocomplete`}, `endpoint`, `params`, `required_layers`), que comparten T033 y T035; y `tests/contract/schema.py` (sin red) con: `ALLOWED_LAYERS = {"/geocodificador/cerca": {"address","topo1","topo2","pk"}, "/geocodificador/autocompletar": {"address","topo1","topo2","pk"}, "/geocodificador/invers": {"address","tops","pk"}}`; campos exigidos por capa de data-model.md («`address`: `nom`, `municipi`, `comarca`, `id_municipi`, `id_comarca`, `tipus_via`»; «`topo1`/`topo2`/`tops`: `nom`, `municipi`, `comarca`, `id_municipi`, `id_comarca`, `addendum.id_tipus` (int), `addendum.tipus`»; «`pk`: `km`, `via`»; `invers` exige además `distancia` (float)); y `validate_response(data, endpoint, case) -> list[str]` que compruebe `type == "FeatureCollection"`, `geometry.type == "Point"`, «lon ∈ [0.1, 3.4], lat ∈ [40.5, 42.9]», `etiqueta` str no vacía, `layer` ∈ capas del endpoint, (el código HTTP y el JSON válido ya los garantiza `PeliasClient`, que lanza `ServiceHTTPError`/`ServiceError`; FR-016) y devuelva mensajes con el formato `CONTRATO: <endpoint> <caso> [<capa>]: <ruta del campo> <falta|tipo X, esperado Y|valor fuera de rango>`
- [ ] T031 [P] [US5] Crear `tests/contract/test_schema_selftest.py` (sin red): una feature válida por capa no da errores; quitar `addendum.id_tipus` a una `topo1` da exactamente un mensaje que empieza por `CONTRATO:` y contiene `topo1` y `addendum.id_tipus`; una capa desconocida da error; campos extra no dan error
- [ ] T032 [US5] Crear `tests/contract/conftest.py` con: (a) fixture **síncrono** de sesión, no `autouse`, `icgc_unavailable` que haga el sondeo con `asyncio.run(...)` (cliente propio creado y cerrado dentro de esa llamada, `geocode("Barcelona", size=1)`) y devuelva `None` si responde o el texto del error si lanza `ServiceConnectionError`, `ServiceTimeoutError` o `ServiceHTTPError` con `status_code >= 500` (evita los fixtures asíncronos de sesión, que en pytest-asyncio 1.3.0 exigen `loop_scope="session"`); (b) fixture asíncrono de **función** `icgc_client` que dependa de `icgc_unavailable`, llame a `pytest.fail(f"ICGC_NO_DISPONIBLE: {err}")` si no es `None`, y si no cree `PeliasClient("https://eines.icgc.cat")`, lo entregue y lo cierre
- [ ] T033 [US5] Crear `tests/contract/test_icgc_contract.py` con `pytestmark = [pytest.mark.integration, pytest.mark.contract]` y un test parametrizado por `tests/contract/cases.py::CASES` (`toponimo`, `toponimo_capas`, `direccion`, `punto_km`, `inversa_direccion`, `inversa_toponimo`, `autocompletado`, con sus parámetros y su «Debe haber» exactos) que use `icgc_client` y haga `assert not errores, "\n".join(errores)` con `validate_response`; capturar `ServiceHTTPError` con `status_code` 4xx y convertirlo en `pytest.fail(f"CONTRATO: {endpoint} {case}: HTTP {status_code}")` (FR-017: un endpoint renombrado es cambio de contrato)
- [ ] T034 [US5] En `tests/contract/test_icgc_contract.py`, añadir los casos de observación `capas_cerca` (`geocode(text="Barcelona", layers="tops")` → 0 features) y `size_por_capa` (`geocode(text="Barcelona", size=1)` → como mucho 1 feature por capa), con mensaje `CONTRATO:` si cambian

### Fixtures reales

- [ ] T035 [US5] Crear `scripts/capture_icgc_fixtures.py`: al inicio añade la raíz del repo a `sys.path` (`Path(__file__).resolve().parents[1]`), porque `uv run python scripts/…` solo pone `scripts/` en la ruta; importa `CASES` de `tests.contract.cases` y `validate_response` de `tests.contract.schema`; llama a `PeliasClient` por defecto, recorta a «≤2 features por capa», añade `_captured = {"date": "YYYY-MM-DD", "endpoint": ..., "params": {...}}`, valida con `validate_response` antes de escribir y guarda `tests/fixtures/icgc/<caso>.json` (UTF-8, `indent=2`, `ensure_ascii=False`)
- [ ] T036 [US5] Ejecutar `uv run python scripts/capture_icgc_fixtures.py` y commitear las 7 fixtures en `tests/fixtures/icgc/`; comprobar que juntas cubren las capas `address`, `topo1`, `topo2`, `tops`, `pk` (SC-008)
- [ ] T037 [P] [US5] Crear `tests/unit/test_fixtures_conform.py` (sin red): cada `tests/fixtures/icgc/*.json` cumple `validate_response` para su `_captured.endpoint`, y el conjunto cubre las 5 capas
- [ ] T038 [P] [US5] Crear `tests/unit/test_models_real_fixtures.py` (sin red): para cada feature de cada fixture, `GeoResult.from_icgc_feature(f, 4326)` da `nom` no vacío, `is_in_catalonia()` verdadero y `layer` igual al de la feature; para `topo1`/`tops`, `idTipus` igual a `addendum.id_tipus` y `nomTipus` igual a `addendum.tipus`; para `pk`, `idTipus == 1001` y `nomTipus == "Punt quilomètric"`; para `address`, `nomTipus` igual a `tipus_via`

### Workflow

- [ ] T039 [US5] Crear `.github/workflows/contract.yml`: `on: schedule: - cron: "0 6 * * 1"` y `workflow_dispatch`; `permissions: contents: read`; un job en Python 3.12 con `actions/checkout@v4`, `astral-sh/setup-uv@v6`, `uv sync --extra dev`, `uv run pytest --integration -m contract -v --no-cov`; validar con actionlint como en T029
- [ ] T040 [US5] Ejecutar `uv run pytest --integration -m contract -v` → verde; y `uv run pytest` (sin `--integration`) → los tests de `tests/contract/test_icgc_contract.py` aparecen saltados y los de esquema/fixtures pasan

**Checkpoint**: todas las historias completas.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [ ] T041 [P] Ejecutar quickstart.md §1–§4 completo y corregir lo que falle
- [ ] T042 [P] En `CHANGELOG.md`: añadir la entrada que falta `## [2.4.2] - 2026-02-17` (`### Changed`: URL por defecto `https://eines.icgc.cat` con endpoints `/geocodificador/...`; `### Known issues`: regresión de `PeliasClient`, corregida en Unreleased; la 2.4.1 nunca se publicó, no lleva entrada) y una sección `## [Unreleased]` con `### Fixed` (find_batch, _sync, Python 3.10 en logging, `timeout=` y validación de `features` de `PeliasClient` recuperados) y `### Added` (CI, tests de contrato del ICGC, fixtures reales); sin tocar `__version__`
- [ ] T043 [P] En `README-DEV.md`, documentar `uv run pytest --integration -m contract`, `scripts/capture_icgc_fixtures.py` y el bloqueo de red en tests sin marca
- [ ] T044 Marcar `[x]` A1–A5, D6 y D7 en `MEJORAS.md` (fichero local) con el commit de cada uno
- [ ] T045 [P] Crear `tests/unit/test_public_api.py` (FR-013, SC-005): `set(geofinder.__all__)` igual a la lista de 2.4.2 (`GeoFinder`, `PeliasClient`, `GeoResult`, `GeoResponse`, las 8 excepciones y los 3 alias `Pelias*`); y, para cada método público de `GeoFinder` y `PeliasClient`, los nombres y valores por defecto de `inspect.signature` iguales a los de 2.4.2 (tomados de `git show 2cf1800:geofinder/geofinder.py` y `…/pelias.py`), con la única diferencia permitida de `timeout: float | None = None` en `PeliasClient.__init__`
- [ ] T046 **(requiere confirmación del usuario: cambio visible en GitHub)** Activar la protección de la rama `master` en `jccamel/geofinder-icgc` exigiendo los checks de `ci.yml` (`checks (3.10)`, `checks (3.11)`, `checks (3.12)`) antes de merge (constitución IV), con `gh api -X PUT repos/jccamel/geofinder-icgc/branches/master/protection ...` tras el primer push de `ci.yml`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** → historias.
- **US1 (3)** y **US2 (4)**: tocan `geofinder/geofinder.py` en funciones distintas; secuenciales por
  fichero, independientes en comportamiento.
- **US4 (5)**: independiente de US1/US2; debe terminar antes de **US3 (6)** para que el CI salga verde.
- **US5 (7)**: depende de US4 (T024: endpoints por defecto y validación de `features`) y de T003.
- **Polish (8)**: al final.

### Within Each User Story

- Tests primero y comprobar que fallan → implementación → verificación.
- T030 antes de T031–T035; T035 antes de T036; T036 antes de T037–T038.

### Parallel Opportunities

- Setup: T002 y T003 en paralelo tras T001.
- Foundational: T006 y T007 en paralelo.
- US1: T009–T011 en paralelo (mismo fichero nuevo, escribir juntos).
- US4: T020, T021, T022 en paralelo; T025 en paralelo con T023–T024.
- US5: T031 en paralelo con T032–T034; T037 y T038 en paralelo.
- Polish: T041–T043 y T045 en paralelo; T046 al final, tras subir `ci.yml` y con confirmación.

---

## Parallel Example: User Story 4

```bash
# Tests que fallan, a la vez:
Task: "T020 tests/unit/test_pelias_client.py"
Task: "T021 tests/functional/test_integration_install.py"
Task: "T022 tests/unit/test_logging_py310.py"
# Después, en paralelo:
Task: "T023+T024 geofinder/pelias.py"
Task: "T025 geofinder/utils/logging.py"
```

---

## Implementation Strategy

### MVP First (User Story 1)

1. Fases 1 y 2 (base sin red completa).
2. Fase 3 (US1): el bug de resultados incorrectos silenciosos, el de más impacto para usuarios.
3. Validar con `uv run pytest tests/unit/test_batch_options.py`.

### Incremental Delivery

Un commit por fase como mínimo (Conventional Commits, en `develop`):
1. `test: run offline tests by default and block network in unit tests` (fases 1–2)
2. `fix(batch): pass use_cache by keyword in find_batch` (US1)
3. `fix(sync): raise clear error inside running loop and close client in its loop` (US2)
4. `fix(pelias): restore typing, timeout kwarg and features validation lost in 1877113` + `fix(logging): support Python 3.10` (US4)
5. `ci: run ruff, mypy and pytest on 3.10-3.12 and gate publishing` (US3)
6. `test(contract): weekly ICGC contract tests and real fixtures` (US5)
7. `docs: changelog and dev guide` (Polish)

---

## Notes

- `__version__` no cambia (release única 3.0.0).
- Si un test falla, se arregla el código, no el test (constitución III).
- Sin push a GitHub hasta que el usuario lo pida.
- Commits sin línea `Co-Authored-By` ni otra atribución.
