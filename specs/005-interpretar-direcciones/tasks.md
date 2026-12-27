# Tasks: Interpretación de direcciones catalanas

**Input**: Design documents from `specs/005-interpretar-direcciones/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/address-parser.md, quickstart.md

**Tests**: obligatorios (FR-017, constitución III). Cada test se escribe antes que el código y se comprueba
que falla. No se modifica ninguna fila existente de tests/unit/test_query_parser.py: si alguna falla, se
arregla el código.

**Organization**: por historia. US1 es independiente. US3 depende del patrón ampliado de US2. US4 solo
necesita el patrón actual, salvo la fila que combina código postal y portal con letra (US3). El análisis
vive en geofinder/query.py: las tareas que lo tocan van en serie.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Ejecutar la línea base (`uv run --no-sync ruff check .`, `uv run --no-sync mypy geofinder`, `uv run --no-sync pytest --no-cov`) y anotar el resultado (esperado 429 passed, 17 skipped) en «Notas de ejecución» de specs/005-interpretar-direcciones/tasks.md

---

## Phase 2: Foundational (bloquea US1 y US2)

- [X] T002 Crear scripts/capture_street_names.py: descarga `https://api.icgc.cat/territorial/collections/noms-carrer/items` (páginas de 5.000, `skipgeometry=true`, como mucho 3 peticiones a la vez, `httpx`) y escribe tests/fixtures/carrers.json con `_captured` (fecha, URL y origen ICGC), `types` (todos los `tipvia` no vacíos, ordenados) y `streets` (unas 200 vías como `{type, link, name}`, elegidas de forma determinista: 60 con apóstrofo, 50 con guion, 40 con punto volado y 50 sin signos; sin comillas, paréntesis ni comas)
- [X] T003 Ejecutar scripts/capture_street_names.py y comprobar que `types` tiene 101 valores e incluye «Carrer», «Rambla», «Gran Via», «Circumval·lació» y «Carrèr»; va fuera de tests/fixtures/icgc/ porque no es una respuesta del geocodificador y tests/unit/test_fixtures_conform.py valida todos los JSON de esa carpeta

**Checkpoint**: fixture lista; suite previa en verde.

---

## Phase 3: User Story 1 — El tipo de vía que escribo es el que se busca (P1) MVP

**Goal**: `find_address` no antepone «Carrer» a una calle que ya trae tipo de vía.

**Independent Test**: sin red, el parámetro `text` enviado para cada fila de «Texto que se envía al ICGC» de contracts/address-parser.md.

### Tests US1 (escribir primero, deben fallar)

- [X] T004 [P] [US1] Tests en tests/unit/test_street_types.py de `starts_with_street_type`: verdadero para todos los `types` de tests/fixtures/carrers.json seguidos de un nombre, para el tipo solo («Rambla»), en mayúsculas, sin acentos («Cami Ral», «Placa Major»), en castellano («Calle Mayor», «Avenida», «Plaza», «Paseo») y para `av`, `avda`, `avgda`, `pg`, `pl`, `pça`, `pza`, `ptge`, `ctra`, `rda`, `rbla`, `trav`, `urb` con punto y sin él, `c/` y `c.`; falso para «Viladomat», «Diagonal», «Aragó», «Plats», «C» y texto vacío
- [X] T005 [P] [US1] Tests en tests/unit/test_street_types.py con `RecordingTransport` y `params_of` de tests/fakes.py: `find(texto)` y `find_address(...)` envían el `text` de cada fila de «Texto que se envía al ICGC» de contracts/address-parser.md, salvo las filas con código postal y portal con letra (T017 y T021)

### Implementación US1

- [X] T006 [US1] Crear geofinder/_street_types.py con `STREET_TYPES: frozenset[str]` (en minúscula y sin acentos: los 101 tipos del ICGC, castellano y abreviaturas de research R3) y `starts_with_street_type(street: str) -> bool` (palabra completa al principio, punto opcional, expresión compilada una vez)
- [X] T007 [US1] En `find_address` de geofinder/geofinder.py: tipo explícito → como hoy; sin tipo y `starts_with_street_type(street)` → `"{street} {number}"`; sin tipo en ningún sitio → «Carrer», como hoy (FR-001, FR-003)
- [X] T008 [US1] Ejecutar la suite completa, ruff y mypy

**Checkpoint**: «Carrer Aragó 50, Barcelona» se envía tal cual. Se puede entregar sola.

---

## Phase 4: User Story 2 — Las direcciones con ortografía catalana se reconocen (P1)

**Goal**: patrón ampliado con guardas, que solo se prueba si el actual no encaja (research R2, R4).

**Independent Test**: tablas de contracts/address-parser.md con `parse_query`, sin red.

### Tests US2 (escribir primero, deben fallar)

- [X] T009 [P] [US2] Tests en tests/unit/test_address_parser.py: filas sin letra de «Textos que pasan a ser direcciones», comprobando `street`, `number`, `municipality` y `street_type is None`
- [X] T010 [P] [US2] Tests en tests/unit/test_address_parser.py: tablas «Direcciones que no cambian» y «Textos que no deben ser direcciones» enteras. Estas pasan ya antes del cambio: son la red de seguridad (SC-002)
- [X] T011 [P] [US2] Tests en tests/unit/test_address_parser.py: cada vía de `streets` de tests/fixtures/carrers.json, como `"<vía> 5, Girona"` y `"Girona, <vía> 5"`, da calle, número y municipio exactos; un texto con 5.000 espacios seguidos se analiza en menos de 1 s

### Implementación US2

- [X] T012 [US2] En geofinder/query.py: función privada `_parse_address_extended(text)` con el mismo retorno que `_parse_address`, que admite además `'`, `’`, `·`, `•` y `-` en calle y municipio, junta los espacios antes de analizar y aplica las cinco guardas de research R4; sin coma exige `starts_with_street_type`. `_parse_address` no se toca
- [X] T013 [US2] En `parse_query` de geofinder/query.py: probar `_parse_address` y, si no da calle y número, `_parse_address_extended`
- [X] T014 [US2] Ejecutar la suite completa, ruff y mypy; confirmar con `git diff` que tests/unit/test_query_parser.py no ha cambiado

**Checkpoint**: «Carrer de l'Església 1, Durro» es una dirección; «Turó de l'Home 1706» no.

---

## Phase 5: User Story 3 — El portal con letra forma parte del número (P2)

**Goal**: `1B`, `1 B` y `1b` dan el número «1 B» (research R5). Depende de US2.

**Independent Test**: las tres formas dan el mismo `AddressQuery` salvo mayúsculas, sin red.

### Tests US3 (escribir primero, deben fallar)

- [X] T015 [P] [US3] Tests en tests/unit/test_address_parser.py: filas con letra de «Textos que pasan a ser direcciones»; rango con letra (`"Aragó 48-50 B, Barcelona"` → «48-50 B»); `"Carrer Aragó 50 a Barcelona"` conserva el número «50» y `"Carrer Aragó 50 2n 1a, Barcelona"` sigue siendo topónimo
- [X] T016 [P] [US3] Test en tests/unit/test_address_parser.py: cada vía de `streets` como `"<vía> 5 B, Girona"` da el número «5 B»
- [X] T017 [P] [US3] Test en tests/unit/test_street_types.py: `find("Rambla Llibertat 1B, Girona")` envía «Rambla Llibertat 1 B, Girona»

### Implementación US3

- [X] T018 [US3] En `_parse_address_extended` de geofinder/query.py: aceptar una letra tras el número (junta en cualquier posición; separada, solo ante coma o final de texto) y normalizarla en un único punto a `"<número> <LETRA>"`

**Checkpoint**: el portal que devuelve la librería (`portal="1 B"`) se puede volver a buscar.

---

## Phase 6: User Story 4 — El código postal no se mezcla con el municipio (P2)

**Goal**: `AddressQuery.postal_code` y municipio limpio (research R6).

**Independent Test**: tabla «Direcciones cuyo código postal se separa», sin red.

### Tests US4 (escribir primero, deben fallar)

- [X] T019 [P] [US4] Tests en tests/unit/test_address_parser.py: tabla «Direcciones cuyo código postal se separa» entera, con `postal_code`
- [X] T020 [P] [US4] Tests en tests/unit/test_address_parser.py: `postal_code is None` sin código; `AddressQuery` se puede construir sin `postal_code` y sigue siendo inmutable; no se separa en `"Carrer Major 08015"`, ni con un prefijo de fuera de Cataluña (`"Calle Mayor 5, 28013 Madrid"`), ni si hay dos códigos en el texto; `"430000 4580000"` sigue siendo coordenada
- [X] T021 [P] [US4] Test en tests/unit/test_street_types.py: `find("Passeig de Gràcia 92, 08008 Barcelona")` envía «Passeig de Gràcia 92, Barcelona»

### Implementación US4

- [X] T022 [US4] En `AddressQuery` de geofinder/query.py: campo `postal_code: str | None = Field(default=None, ...)`, «Cinco cifras; empieza por 08, 17, 25 o 43»
- [X] T023 [US4] En geofinder/query.py: función privada que, si hay exactamente un código postal, lo quita y analiza el resto con T013; si es una dirección, la devuelve con `postal_code`; si no, se analiza el texto original. `find` no pasa `postal_code` a `find_address`
- [X] T024 [US4] Ejecutar la suite completa, ruff y mypy

**Checkpoint**: una dirección copiada de un sobre se interpreta entera.

---

## Phase 7: Polish & Cross-Cutting

- [X] T025 Crear scripts/evaluate_addresses.py con el modo `streets`: descarga todas las vías y los topónimos (`noms-geografics`) de la API Territorial y mide las seis formas de research R1 y los textos que cambian de tipo respecto a `_parse_address`; termina con error si no se cumple SC-006
- [X] T026 Ejecutar `uv run --no-sync python scripts/evaluate_addresses.py streets`; esperado ≥ 99 % en `<calle> 5, <municipio>` y 0 topónimos sin municipio; actualizar las cifras de specs/005-interpretar-direcciones/research.md R1 y R4 con el código final
- [X] T027 Añadir a scripts/evaluate_addresses.py el modo `live --baseline <versión>`: 50 direcciones reales de `adreces` (al menos 10 con apóstrofo, 10 con guion o ela geminada, 10 con letra y 10 con código postal), comparando el primer resultado con la calle y el municipio esperados, por grupos, y con la versión publicada indicada; antes de empezar comprueba que el geocodificador responde
- [X] T028 [P] Documentar en README.md los formatos de dirección admitidos y `postal_code`; en README-ARQ.md, la tabla de detectores y el tipo de vía; en COOKBOOK.md, un ejemplo con código postal y portal con letra. Sin iconos. Ejecutar los ejemplos con las fixtures
- [X] T029 [P] CHANGELOG.md, sección `[Unreleased]`: qué textos pasan a ser direcciones, `postal_code` y el cambio del texto enviado al ICGC
- [X] T030 [P] Marcar B7 en MEJORAS.md y dejar anotado lo que queda fuera (planta y puerta, «bis», «núm.»)
- [X] T031 Ejecutar los pasos 1 a 3 de specs/005-interpretar-direcciones/quickstart.md en Python 3.10 y 3.12

### Con el geocodificador del ICGC disponible (condición para publicar)

- [ ] T032 Ejecutar `uv run --no-sync python scripts/evaluate_addresses.py live --baseline 3.1.0` (SC-004) y anotar el resultado y las respuestas a research R8 en specs/005-interpretar-direcciones/research.md; si algún grupo empeora, no publicar y revisar R3 o R5
- [ ] T033 Ejecutar `uv run --no-sync pytest --integration --no-cov` (SC-005: tests/contract/, tests/functional/ y tests/integration/)

---

## Dependencies

```text
T001 → T002 → T003 ─┬→ US1 (T004–T008)
                    └→ US2 (T009–T014, usa T006) → US3 (T015–T018) → US4 (T019–T024)
US1 + US2 + US3 + US4 → Phase 7 → T032, T033 (servicio disponible; T032 necesita la 3.1.0 publicada)
```

- US2 usa `starts_with_street_type` (T006), así que ese módulo va antes aunque US1 no esté completa.
- US4 podría ir antes que US3, salvo la fila `Rambla Llibertat 1 B, 17004 Girona`.

## Parallel opportunities

- Los tests de cada historia, antes de su código: T004 y T005; T009 a T011; T015 a T017; T019 a T021. Los
  que comparten fichero se pueden escribir en cualquier orden, pero en una sola edición.
- T028, T029 y T030 tocan ficheros distintos.
- La implementación va en serie: casi todo es geofinder/query.py.

## Implementation strategy

1. **MVP**: Phase 1 a 3 (US1). Corrige la forma más habitual de escribir una dirección.
2. US2, que es la que más direcciones recupera (del 84,9 % al 99,8 % de las calles).
3. US3 y US4.
4. Phase 7. Un commit por tarea acabada; la suite, en verde al cerrar cada historia.
5. T032 y T033 cuando vuelva el ICGC, y solo entonces la 3.2.0.

## Notas de ejecución

- **T001** (2026-12-27, Python 3.12): ruff y mypy sin errores; pytest, 429 passed y 17 skipped.
- **T002 y T003** (2026-12-27): 109.417 vías descargadas, 101 tipos y 200 calles. Dos ejecuciones seguidas
  dan el mismo fichero. Tras crear la fixture, la suite sigue en 429 passed y 17 skipped.
  - La muestra excluye también los nombres cuya última palabra empieza por cifra («Olimpíada de 1992»): las
    guardas de research R4 los descartan a propósito, así que T011 y T016 no podrían exigirlos.
  - `link` se guarda como en el ICGC («de l'», «d'», «del» o vacío). Al componer la vía en T011 y T016, no
    va espacio detrás de un apóstrofo («Carrer de l'Acàcia»).
- **T004 a T008** (2026-12-27, Python 3.12): ruff y mypy sin errores; pytest, 588 passed y 17 skipped (159
  tests nuevos). Antes de T007 fallaban solo las 8 filas cuyo texto enviado cambia.
  - De los equivalentes en castellano quedan fuera «campo», «casas», «isla» y «puerto»: en los datos del ICGC
    solo aparecen como nombre («Carrer Puerto Rico», «Carrer Isla Cristina»).
- **T009 a T014** (2026-12-27, Python 3.12): ruff y mypy sin errores; pytest, 830 passed y 17 skipped.
  tests/unit/test_query_parser.py no ha cambiado.
  - Medido con todos los datos de la API Territorial (el control definitivo es T026): `<calle> 5, Girona` y
    `Girona, <calle> 5`, 99,75 % (3.1.0: 84,90 %); `<calle> 5 Girona`, 99,39 % (84,62 %). Cambian de tipo 0 de
    210.229 topónimos y 7 de 284.292 pares «topónimo, municipio».
  - Guardas añadidas a las de research R4: la calle acaba en «km» o «pk» (`Carretera N-340 km 1150,
    Vila-seca`), su última palabra no tiene letras (`Carrer Aragó 48 - 50, Barcelona`) o el municipio no empieza
    por letra (`Carrer de l'Església 1, 2n 1a, Durro`).
  - Sin coma, los nombres con punto (`Carrer de Josep M. Folch 5 Girona`) siguen siendo topónimos, como en la
    3.1.0. Con coma ya se reconocían.
- **T015 a T018** (2026-12-27, Python 3.12): ruff y mypy sin errores; pytest, 1.047 passed y 17 skipped.
  - Medido con todos los datos de la API Territorial: `<calle> 5 B, Girona` y `<calle>, 5B, Girona`, 99,41 %;
    `<calle> 5b Girona`, 98,72 %. Las formas sin letra no varían. Cambian de tipo 0 topónimos sueltos y 8 pares
    «topónimo, municipio» (el nuevo es `Centre Caní Omega 18 K, Olèrdola`).
  - También pasan a ser direcciones seis calles que se llaman como un portal con letra (`Pont 32B`).
  - Dos textos sin coma conservan los datos de la 3.1.0 (FR-013), aunque el reparto no sea bueno:
    `Carrer Aragó 50 B Barcelona` (municipio «B Barcelona») y `Plaça del 25 de Novembre 5b Girona` (número
    «25»). Con coma se interpretan bien.
- **T019 a T024** (2026-12-27, Python 3.12): ruff y mypy sin errores; pytest, 1.074 passed y 17 skipped.
  tests/unit/test_query_parser.py no ha cambiado.
  - Medido con todos los datos de la API Territorial: `<calle> 92, 17001 Girona` y `17001 Girona, <calle> 92`,
    99,75 %; `<calle> 92 17001 Girona`, 99,39 %. Las demás formas no varían. De los topónimos y pares que la
    3.1.0 ya trataba como dirección, ninguno cambia de datos.
  - Tampoco se separa si el municipio que queda empieza por nexo (`Carrer 11 de Setembre 08015`): el número
    del resto es parte del nombre. El `25831` de `EPSG:25831` no es un código postal.
  - Sin ninguna coma, el portal con letra separada y código postal queda mal repartido
    (`Rambla Llibertat 1 B 17004 Girona` → número «1», municipio «B Girona»), como pide FR-008. Con coma, o con
    la letra junta, se interpreta bien.
- **T025 a T027** (2026-12-27): la descarga común está en scripts/territorial.py. `streets` tarda unos 20 s y
  cumple SC-006. `live` está probado con un servidor falso y la 3.0.0 de PyPI; con el ICGC real termina con
  código 2 (HTTP 503), y la 3.1.0 aún no está publicada. Además de lo pedido, compara «1 B» con «1B»
  (research R8.2).
- **T028 a T031** (2026-12-27): ejemplos nuevos de README.md y COOKBOOK.md ejecutados con las fixtures. Pasos 1 a
  3 del quickstart en Python 3.10.22 y 3.12.15, en entornos aparte: ruff y mypy sin errores, 1.074 passed y 17
  skipped, y SC-006 cumplido en ambos.
  - `[Unreleased]` de CHANGELOG.md mezcla la 3.1.0 (pull request #4) y esta feature. De la 005 son la entrada de
    `AddressQuery.postal_code` y todo «Changed»: al publicar la 3.1.0 tienen que quedarse en `[Unreleased]`.
- **Pendiente:** T032 y T033, con el geocodificador disponible (HTTP 503 el 2026-12-27) y la 3.1.0 publicada.
