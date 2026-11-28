# Tasks: Corrección de fallos menores de la librería

**Input**: Design documents from `specs/003-fallos-menores/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: obligatorios (FR-015, constitución III). Cada test nuevo se escribe antes que el código y
se comprueba que falla. Un test previo solo se cambia si fija un comportamiento que esta feature
cambia a propósito (contracts/behaviour-changes.md, research R12), y se justifica en el commit.

**Organization**: por historia. US2 depende de US1 (el recorte va después del orden); US3 y US4 son
independientes. Casi todo el código vive en `geofinder/geofinder.py`: las tareas de implementación
que tocan ese fichero van en serie.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Ejecutar la línea base (`uv run --no-sync ruff check .`, `uv run --no-sync mypy geofinder`, `uv run --no-sync pytest`) y anotar el resultado (esperado 370 passed, 16 skipped) en «Notas de ejecución» de specs/003-fallos-menores/tasks.md

---

## Phase 2: Foundational (bloquea US1 y US2)

- [X] T002 Añadir a scripts/capture_icgc_fixtures.py el conjunto `MUNICIPIS` (Barcelona, Terrassa, Sabadell, Mataró, Reus, Girona, Tarragona, Lleida, Manresa, Granollers), capturado con `PeliasClient.geocode(nombre, size=10)`, recortado con `trim` (2 features por capa) y validado con `validate_response`; escribir en tests/fixtures/icgc/municipis/<nombre en minúsculas sin acentos>.json con `_captured` como las fixtures existentes; no escribir nada si alguna incumple el contrato; opción `--only {contrato,municipis}` (por defecto ambos) (research R11)
- [X] T003 Ejecutar `uv run python scripts/capture_icgc_fixtures.py --only municipis` y comprobar que cada fichero de tests/fixtures/icgc/municipis/ contiene capas `address`, `topo1` y `topo2` y que el primer `topo1` tiene `addendum.id_tipus == 1`; `git status` no debe mostrar cambios en las 7 fixtures existentes
- [X] T004 [P] Extender tests/fakes.py con `municipi_fixture_handler(name)`: sirve tests/fixtures/icgc/municipis/<name>.json para `cerca`/`autocompletar` y `icgc_fixture_handler` para el resto

**Checkpoint**: fixtures reales listas; suite previa en verde.

---

## Phase 3: User Story 1 — El primer resultado de un topónimo es el lugar buscado (P1) 🎯 MVP

**Goal**: orden de topónimos de data-model.md: 0 = `layer == "topo1"` e `idTipus == 1`; 1 = resto de `topo1`; 2 = `topo2`; 3 = otras capas; estable.

**Independent Test**: con las fixtures de municipios, `find(nombre)[0]` es el municipio y `search_nearby` usa sus coordenadas.

### Tests US1 (escribir primero, deben fallar)

- [X] T005 [P] [US1] Tests en tests/unit/test_ranking.py: para cada fixture de tests/fixtures/icgc/municipis/, `GeoFinder(transport=RecordingTransport(municipi_fixture_handler(n)), cache_size=0).find(nombre)[0]` tiene `nom == nombre`, `layer == "topo1"` e `idTipus == 1` (SC-001); `find_placename` igual
- [X] T006 [P] [US1] Tests en tests/unit/test_ranking.py de la función de orden con `GeoResult` construidos a mano: prioridades 0–3 de data-model.md, estabilidad a igual prioridad, lista sin topónimos sin cambios, lista vacía, `layer=None` va al grupo 3
- [X] T007 [P] [US1] Tests en tests/unit/test_ranking.py: `search_nearby("Barcelona")` envía a `/invers` las coordenadas del municipio de la fixture (lat/lon de la feature `topo1` Barcelona), y el primer resultado es ese municipio; `autocomplete` aplica el mismo orden (con tests/fixtures/icgc/autocompletado.json: los `topo1` antes que `address`)

### Implementación US1

- [X] T008 [US1] Implementar `_rank_placenames(results: list[GeoResult]) -> list[GeoResult]` (privada, módulo geofinder/geofinder.py) con `sorted` estable y la clave de prioridad de data-model.md
- [X] T009 [US1] Aplicar `_rank_placenames` en `find_placename` y `autocomplete` de geofinder/geofinder.py justo después de `_parse_icgc_response`
- [X] T010 [US1] Ejecutar la suite; revisar los tests previos que fallen por el nuevo orden (p. ej. los que comprueban `results[0]` con mocks de varias capas): si el fallo es el cambio de US1, ajustar la expectativa, anotarlo en «Notas de ejecución» y justificarlo en el mensaje del commit (constitución III); si no, arreglar el código

**Checkpoint**: `find("Barcelona")[0]` es la ciudad con datos reales.

---

## Phase 4: User Story 2 — Pido N resultados y recibo como mucho N (P1)

**Goal**: recorte a `size` en todos los métodos públicos (research R3), después del orden.

**Independent Test**: con respuestas de varias capas, `len(resultados) <= size` en cada método.

### Tests US2 (escribir primero, deben fallar)

- [X] T011 [P] [US2] Tests en tests/unit/test_size_limit.py con un transporte que devuelve 3 capas × `size` features (construido con features reales de tests/fixtures/icgc/toponimo.json repetidas con coordenadas distintas): `autocomplete`, `find_placename`, `find_road`, `find_address`, `find_point_coordinate_icgc`, `find_reverse`, `find_reverse_response` devuelven ≤ `size` (SC-002); `size=None`, `size=0` y `size=-1` usan `default_size` en todos los métodos, también en `find`; `find` de coordenadas con un transporte que devuelve `size` features por petición devuelve ≤ `size` del ICGC **y siempre** la entrada «Coordenada» al final; `find` de rectángulo igual con «Rectangle»; `search_nearby(max_results=N)` ≤ N
- [X] T012 [P] [US2] Test en tests/unit/test_size_limit.py: con la fixture de Barcelona, `find("Barcelona", size=3)` devuelve los 3 de mayor prioridad (el municipio primero, ningún `address` si hay ≥ 3 topónimos)

### Implementación US2

- [X] T013 [US2] En geofinder/geofinder.py: helper privado `_size(size)` (`None` o `<= 0` → `default_size`) usado por todos los métodos públicos de búsqueda; recortar a ese tamaño en `find_placename`, `autocomplete`, `find_road`, `find_address` y `find_point_coordinate_icgc` (después del orden en los dos primeros) y a `max_results` el resultado final de `search_nearby`; `find` deja de hacer `results[:final_size]` y guarda en caché y devuelve la lista tal cual (research R3)
- [X] T014 [US2] Ejecutar la suite; mismo criterio que T010 para los tests previos (incluida la justificación en el commit)

**Checkpoint**: US1 + US2 entregan el cambio visible principal de la 3.0.0.

---

## Phase 5: User Story 3 — Coordenadas con coma decimal (P2)

**Goal**: regla de research R4: si hay espacios entre números, una coma entre dos dígitos es decimal; si no, las comas separan como en 002.

**Independent Test**: tabla de textos en tests/unit/test_query_parser.py.

### Tests US3 (escribir primero, deben fallar)

- [X] T015 [US3] En tests/unit/test_query_parser.py: cambiar la fila `"430000,5 4580000,5"` a `coordinate` con x=430000.5, y=4580000.5 y excluirla de `test_same_kind_as_2_4_2` (cambio intencionado, research R12; justificar en el commit); añadir filas: `"2,1734 41,3851 EPSG:4326"` → coordinate WGS84; `"EPSG:4326 2,1734 41,3851"` → coordinate; `"430000,5 4580000"` → coordinate; `"1.0, 42.0, 2.0, 41.0"` → rectangle; `"430000,4580000"` → coordinate (430000, 4580000); `"2.17,41.38"` → coordinate; `"1,2,3,4"` → rectangle (1, 2, 3, 4); `"2,17,41,38 EPSG:4326"` → rectangle; las nuevas filas sin coma decimal deben coincidir también con `_kind_2_4_2`

### Implementación US3

- [X] T016 [US3] Implementar `_decimal_commas(text: str) -> str` en geofinder/query.py (research R4: quitar `EPSG:\d+` para decidir; si lo restante tiene espacios entre números, sustituir `(?<=\d),(?=\d)` por `.` en el texto completo) y aplicarla al inicio de `_parse_rectangle` y `_parse_point`; no aplicarla a `_parse_road` ni `_parse_address`
- [X] T017 [US3] Ejecutar tests/unit/test_query_parser.py, tests/unit/test_parsing.py y tests/integration/test_geofinder.py; la suite completa en verde

---

## Phase 6: User Story 4 — La API se comporta igual en todas sus variantes (P2)

**Goal**: B1–B5, B10, B11.

**Independent Test**: un test por incoherencia en tests/unit/test_api_consistency.py, sin red.

### Tests US4 (escribir primero, deben fallar)

- [X] T018 [P] [US4] B1 en tests/unit/test_api_consistency.py: `find_reverse_response` repetida con caché devuelve `time_ms` no `None` en la segunda llamada
- [X] T019 [P] [US4] B2 en tests/unit/test_api_consistency.py: `find_sync(t, size=2)` y `find_response_sync(t, size=2)` devuelven ≤ 2; `find_batch_sync([...], ignore_errors=True)` y `find_reverse_batch_sync([...], ignore_errors=True)` no lanzan con una consulta que falla y la devuelven con `error`; sin `ignore_errors` lanzan como las asíncronas
- [X] T020 [P] [US4] B3 en tests/unit/test_api_consistency.py: `find(texto, size=3)` dos veces con caché; la segunda sale de caché (una sola petición al transporte) y es igual a la primera, también para una búsqueda de coordenadas (que añade «Coordenada»)
- [X] T021 [P] [US4] B4 en tests/unit/test_api_consistency.py: con un transporte que devuelve `size` features completas en cada petición inversa (no solo las 2 por capa de la fixture), `is_rectangle(await gf.find("1.0 42.0 2.0 41.0 EPSG:4326"))` es `True` y `get_rectangle` devuelve los límites de la entrada «Rectangle»; `is_rectangle` de un topónimo y de `[]` es `False`
- [X] T022 [P] [US4] B5 en tests/unit/test_api_consistency.py: `await gf.close()` y luego `await gf.find(...)` funciona; `close()` dos veces no falla; con `transport=` el transporte no se cierra y la instancia sigue usable
- [X] T023 [P] [US4] B10 en tests/unit/test_api_consistency.py: `find_reverse(..., layers="topo1,address")` y `search_nearby(..., layers="topo1,address")` envían `layers=tops,address` a `/invers`; `layers="topo1,topo2"` envía `tops` una sola vez; capas desconocidas se envían sin cambios; test unitario del helper en sentido contrario: `_layers_for("cerca", "tops,address")` → `"topo1,topo2,address"`
- [X] T024 [P] [US4] B11 en tests/unit/test_api_consistency.py: en una búsqueda por coordenadas cuyas dos peticiones devuelven la misma feature real (misma capa, nombre, tipo y coordenadas), aparece una vez; dos features con mismo nombre y coordenadas pero distinta capa aparecen ambas

### Implementación US4

- [X] T025 [US4] B1 y B3 en geofinder/geofinder.py: comprobar que tras T013 `find` guarda en caché exactamente lo que devuelve (B3 queda resuelto por T013; si T020 falla, corregirlo aquí); `find_reverse_response` pone `time_ms` del acierto de caché
- [X] T026 [US4] B2 en geofinder/geofinder.py: añadir `*, size: int | None = None` a `find_sync` y `find_response_sync`, y `*, ignore_errors: bool = False` a `find_batch_sync` y `find_reverse_batch_sync`, pasándolos a los métodos asíncronos; añadir los cuatro a `ALLOWED_ADDITIONS` en tests/unit/test_public_api.py
- [X] T027 [US4] B4 en geofinder/geofinder.py: `is_rectangle` = `any(r.nomTipus == "Rectangle" and r.west is not None for r in results)`; `get_rectangle` usa esa entrada y, si no la hay, `results[0]` como hoy
- [X] T028 [US4] B5 en geofinder/geofinder.py: `close()` llama a `_reset_client()`
- [X] T029 [US4] B10 en geofinder/geofinder.py: helper privado `_layers_for(endpoint, layers)` según la tabla de data-model.md (sin duplicados, orden conservado) y su uso en `find_point_coordinate_icgc`
- [X] T030 [US4] B11 en geofinder/geofinder.py: clave de deduplicación `(layer, nom, nomTipus, round(x, 6), round(y, 6))` en `_find_point_coordinate`, sin la rama por `id`
- [X] T031 [US4] Ejecutar la suite completa

---

## Phase 7: Polish & Cross-Cutting

- [X] T032 [P] Test de contrato en tests/contract/test_icgc_contract.py (marca `contract` e `integration`, como los existentes): contra el ICGC real, `GeoFinder().find("Barcelona")[0]` es el municipio (`nom == "Barcelona"`, `idTipus == 1`) y `len(autocomplete("Barc", size=5)) <= 5`
- [X] T033 [P] Documentar en README.md: los topónimos se ordenan (municipio primero), `size` es un máximo (más la entrada propia en coordenadas/rectángulo), coma decimal con espacios, búsqueda sin texto devuelve `[]` sin consultar el servicio (B12)
- [X] T034 [P] Añadir a CHANGELOG.md, bajo [Unreleased], una sección «Migración» (o completarla) con cada fila de contracts/behaviour-changes.md, y en Added los nuevos parámetros de los `*_sync`
- [X] T035 [P] Marcar B1–B5, B8–B13 como hechos en MEJORAS.md (local) con referencia a esta feature
- [X] T036 Gate final: ruff, mypy y pytest con `UV_PYTHON=3.10`, `3.11` y `3.12`; `uv run --no-sync pytest --integration -m contract -v --no-cov`; anotar resultados
- [X] T037 Recorrer specs/003-fallos-menores/quickstart.md y comprobar SC-001..SC-005

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 → US2.
- US3 solo depende de Phase 1 (toca geofinder/query.py y su test): puede ir en paralelo con US1/US2.
- US4 depende de Phase 1; sus tareas de implementación tocan geofinder/geofinder.py, así que van después de T013 o coordinadas en serie con US1/US2.
- Polish tras todas las historias.

### Paralelo

- Phase 2: T004 junto a T002/T003 (fichero distinto, pero necesita las fixtures para probarse).
- US1: T005, T006, T007 juntos. US2: T011, T012 juntos. US4: T018–T024 juntos (mismo fichero de test nuevo: escribir en una pasada).
- Polish: T032–T035 juntos.

## Implementation Strategy

1. **MVP**: Phase 1–4 (US1 + US2): el cambio que se nota (`find("Barcelona")[0]` y `size` respetado).
2. US3 (coma decimal) y US4 (incoherencias) en cualquier orden.
3. Polish: contrato real, documentación y migración.
4. Un commit por historia, sin coautoría, suite en verde antes de cada uno.

## Notas de ejecución

- T001: línea base 370 passed, 16 skipped; ruff y mypy limpios.
- T002/T003: en la búsqueda «Mataró» el ICGC devuelve una dirección incompleta (`nom_via` vacío,
  sin `tipus_via`, bbox `0,0,0,0`). Para las fixtures de municipios el contrato completo se exige
  solo a `topo1`/`topo2` (lo que prueban); de `address` basta con que esté. La librería no usa
  `tipus_via`. Las 7 fixtures existentes no cambian.
- T010/T014: ningún test previo cambia (394 passed, 16 skipped).
- T016: `_decimal_commas` se aplica en `parse_query` antes de los detectores de rectángulo y
  punto, no dentro de ellos: así `GeoFinder._parse_*` siguen devolviendo lo mismo que en 2.4.2
  (FR-017 de la 002) y `_kind_2_4_2` sigue siendo una referencia independiente. Para `find` el
  efecto es el mismo (usa `parse_query`).
- T017: 418 passed, 16 skipped.
- T020/T025: el test de B3 ya pasaba antes de US4 (lo resolvió T013); T025 solo añade `time_ms`.
- T031: 431 passed, 16 skipped.
- T036: ruff, mypy y pytest en verde con 3.10, 3.11 y 3.12 (431 passed, 17 skipped; el skip
  nuevo es el test de contrato añadido); contrato contra el ICGC real: 10 passed.
- T037: quickstart contra el ICGC real: `find_sync("Barcelona")[0]` = Barcelona «Cap de
  municipi»; `autocomplete_sync("Barc", size=5)` → 5; `"430000,5 4580000,5"` → «Punt 430000.50
  4580000.50»; `is_rectangle` → True; `find_reverse(layers="topo1")` = mismo resultado que `tops`.
