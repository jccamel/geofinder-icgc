# Tasks: Transporte HTTP inyectable y parser público de consultas

**Input**: Design documents from `specs/002-transporte-parser/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: obligatorios (FR-021, constitución III). Cada test nuevo se escribe antes que el código y
se comprueba que falla. Si un test previo falla, se arregla el código; solo se toca andamiaje de
test donde research R4/R10/R11 lo indica.

**Organization**: por historia de usuario. US1 y US2 tocan `geofinder/pelias.py` y van en serie; US3
es independiente de ambas.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: paralelizable (ficheros distintos, sin dependencias pendientes)
- **[Story]**: US1–US4 de spec.md

---

## Phase 1: Setup

- [X] T001 Ejecutar la línea base (`uv run --no-sync ruff check .`, `uv run --no-sync mypy geofinder`, `uv run --no-sync pytest`) y anotar el resultado (esperado 232 passed, 16 skipped) en specs/002-transporte-parser/tasks.md bajo «Notas de ejecución»

---

## Phase 2: Foundational (bloquea US1 y US2)

- [X] T002 Escribir tests de `TransportResponse` (dataclass congelada con `status_code: int`, `text: str`, `url: str`) y de que un objeto con `async def get(self, url, *, timeout)` satisface `isinstance(obj, HTTPTransport)` en tests/unit/test_transport.py
- [X] T003 Crear geofinder/transport.py con `TransportResponse` y el protocolo `HTTPTransport` (`typing.Protocol` + `runtime_checkable`, único método `async def get(self, url: str, *, timeout: float) -> TransportResponse`) con docstrings según contracts/transport.md; `__all__` del módulo

**Checkpoint**: T002 en verde; ruff y mypy limpios.

---

## Phase 3: User Story 1 — Usar la librería con mi propio cliente HTTP (P1) 🎯 MVP

**Goal**: todas las peticiones de `PeliasClient`/`GeoFinder` salen por un transporte inyectable; el
transporte por defecto es `HttpxTransport` sobre el cliente httpx actual.

**Independent Test**: transporte de prueba que registra URLs y devuelve fixtures de
tests/fixtures/icgc/; `find`, `find_reverse` y `autocomplete` con red bloqueada.

### Tests US1 (escribir primero, deben fallar)

- [X] T004 [P] [US1] Tests de `HttpxTransport` en tests/unit/test_transport.py: llama a `client.get(url, timeout=...)` con la URL posicional y sin `params`; devuelve `TransportResponse(status, text, str(response.url))`; traduce `httpx.TimeoutException`→`ServiceTimeoutError`, `httpx.ConnectError`/`httpx.NetworkError`→`ServiceConnectionError`, `httpx.HTTPStatusError`→`ServiceHTTPError` con `status_code` y `response_text`; deja pasar otras excepciones; nunca cierra el cliente
- [X] T005 [P] [US1] Tests de construcción de URL en tests/unit/test_transport.py: con un transporte de prueba, `PeliasClient.geocode("Carrer Aragó 50, Barcelona", layers="address", size=None)` envía exactamente `str(httpx.URL(base+endpoint, params={...sin None}))`; `last_sent()` devuelve la `url` de la respuesta tras éxito y la URL enviada tras fallo (FR-011, FR-012)
- [X] T006 [P] [US1] Tests de inyección en PeliasClient en tests/unit/test_transport.py: con `transport=t` todas las llamadas (`geocode`, `reverse`, `autocomplete`) pasan por `t`; `client is None`; `_owns_client is False`; `close()` no llama a nada del transporte y puede repetirse; sin argumentos `client` es `httpx.AsyncClient` y `_owns_client is True` (data-model, tabla de estados)
- [X] T007 [P] [US1] Tests de GeoFinder con transporte en tests/unit/test_transport_geofinder.py: con la red bloqueada y un transporte que sirve las fixtures reales de tests/fixtures/icgc/ según el endpoint, funcionan `find`, `find_response`, `find_reverse`, `find_reverse_response`, `autocomplete`, `search_nearby`, `find_batch`, `find_reverse_batch` y sus `*_sync` (SC-001); el mismo transporte compartido por dos `GeoFinder` concurrentes con `asyncio.gather`; tras `close()` de ambos el transporte sigue usable

### Implementación US1

- [X] T008 [US1] Implementar `HttpxTransport(client: httpx.AsyncClient)` en geofinder/transport.py según research R3 (busca `self._client.get` en cada llamada para que sustituir `pelias.client.get` siga funcionando; excepciones con `from e`)
- [X] T009 [US1] En geofinder/pelias.py: parámetro `transport: HTTPTransport | None = None` (solo palabra clave, al final); construir `self.client` y `_owns_client` como hoy cuando no hay transporte y envolver en `HttpxTransport`; con transporte, `self.client = None` y `_owns_client = False`; anotación `self.client: httpx.AsyncClient | None`; aviso de log si `verify_ssl=False` con transporte; `close()` solo cierra el cliente httpx propio
- [X] T010 [US1] En geofinder/pelias.py `call()`: construir la URL con `httpx.URL(self.url + call_name.lstrip("/"), params=params)` (sin `None`), llamar a `self._transport.get(str(url), timeout=self.timeout)`, parsear `text` con `json.loads` si el status es 2xx y validar `features`; reescribir el bucle de reintentos sobre la tabla de research R5 (excepciones de la librería y status devuelto) con los mismos mensajes, `details`, `status_code` y `response_text` que 2.4.2, para que los tests de reintentos existentes sigan pasando con `HttpxTransport`; `get_response_time` se mantiene
- [X] T011 [US1] Adaptar `MockResponseGenerator.mock_get` en tests/conftest.py (research R4): separar la URL con `urllib.parse.urlsplit`; casar el patrón contra `scheme://netloc/path` o contra los valores de `parse_qsl(query)`; seguir aceptando `params=` si llegan. Justificar el cambio de andamiaje en el mensaje del commit (research R4, constitución III)
- [X] T012 [US1] En geofinder/geofinder.py: parámetro `transport: HTTPTransport | None = None` en `GeoFinder.__init__` (palabra clave, al final), guardado y pasado a `PeliasClient` en `get_icgc_client`; documentar en el docstring
- [X] T013 [US1] Ejecutar la suite completa; T004–T007 en verde y los tests previos sin cambios (salvo conftest de T011)

**Checkpoint**: US1 usable como MVP: un consumidor puede inyectar un transporte.

---

## Phase 4: User Story 2 — Errores y reintentos iguales con cualquier transporte (P1)

**Goal**: tabla de fallos de research R5 para todo transporte y presupuesto `total_timeout` (R6).

**Independent Test**: transportes de prueba que fallan de cada forma, midiendo intentos, tipo de
excepción y tiempo.

### Tests US2 (escribir primero, deben fallar)

- [X] T014 [P] [US2] Tests de la tabla R5 en tests/unit/test_transport_retries.py, una prueba por fila con `retry_base_delay=0.001`: `ServiceTimeoutError` y `ServiceConnectionError` reintentan `max_retries` veces y terminan con el mismo tipo y mensaje de 2.4.2 («Timeout después de …», «Error de conexión (…) tras N intentos»); status 5xx devuelto y `ServiceHTTPError(503)` lanzado reintentan si `retry_on_5xx` y no si es `False`; 4xx no reintenta y da `ServiceHTTPError` con `status_code` y `response_text`; otra `ServiceError` se propaga sin reintentar; `RuntimeError("host_not_allowed")` → `ServiceError` con `__cause__` original y 1 intento; cuerpo no JSON y JSON sin `features` → `ServiceError` sin reintento
- [X] T015 [P] [US2] Tests de `max_retries=0` (exactamente 1 intento con cada fallo transitorio) en tests/unit/test_transport_retries.py
- [X] T016 [P] [US2] Tests de presupuesto en `PeliasClient` en tests/unit/test_transport_retries.py: `total_timeout=0.3`, `max_retries=50`, transporte que siempre lanza `ServiceConnectionError` → `ServiceTimeoutError` en ≤ 0,8 s (SC-003); transporte que duerme más que el presupuesto ignorando `timeout` → cortado en ≤ T + 0,5 s; cada intento recibe `timeout <= restante`; un backoff mayor que lo restante no se espera; sin `total_timeout` el comportamiento es el de hoy; `total_timeout <= 0` → `ConfigurationError`
- [X] T016b [P] [US2] Tests de presupuesto por método público de `GeoFinder` en tests/unit/test_budget.py (research R6): con `total_timeout=0.3` y un transporte lento o que falla siempre, `find` de coordenadas (dos peticiones en paralelo), `search_nearby` (peticiones en serie) y `find_sync` terminan con `ServiceTimeoutError` en ≤ 0,8 s; un método anidado no amplía el plazo exterior; `find_batch(ignore_errors=True)` con un transporte que responde rápido a unas consultas y se cuelga en otras devuelve los resultados obtenidos y `error` en las colgadas, todo en ≤ 0,8 s; con `ignore_errors=False` lanza `ServiceTimeoutError`; dos llamadas consecutivas tienen cada una su presupuesto completo; tests de `deadline_scope`/`remaining` (anidado toma el mínimo, se restaura al salir, se propaga a `asyncio.gather`)
- [X] T017 [P] [US2] Test del adaptador tipo SafeHTTP (criterio de US1/SC-002; va aquí porque necesita la tabla de errores completa) en tests/unit/test_transport_geofinder.py (SC-002): doble `FakeSafeHTTP.fetch_text(url)` que devuelve un objeto con `final_url`/`text` o lanza `FakeSecureError(reason)` con `status:503`, `status:404`, `timeout`, `network`, `host_not_allowed`; adaptador de ≤ 30 líneas (comprobado con `inspect.getsource`) según contracts/transport.md; verificar intentos y errores finales de cada motivo con `GeoFinder(transport=..., max_retries=2)`

### Implementación US2

- [X] T018 [US2] Completar en geofinder/pelias.py los casos de la tabla R5 que T014/T015 encuentren sin cubrir tras T010 (en particular: `ServiceError` del transporte se propaga sin reintentar; excepciones desconocidas → `ServiceError(f"Error en la petición: {e}")` con la original como `__cause__` y sin reintentar)
- [X] T019 [US2] Crear geofinder/_deadline.py (privado) con el `ContextVar[float | None]`, `deadline_scope(seconds)` (fija `min(actual, ahora + seconds)` y restaura al salir) y `remaining()` según data-model.md; añadir `total_timeout: float | None = None` a `PeliasClient.__init__` (palabra clave, al final; `<= 0` → `ConfigurationError`) y en `call()` abrir el ámbito, limitar cada intento a `min(self.timeout, restante)` con `asyncio.wait_for` (sin `asyncio.timeout`, Python 3.10) y no esperar un backoff mayor que lo restante (research R6)
- [X] T020 [US2] Añadir `total_timeout` a `GeoFinder.__init__` en geofinder/geofinder.py (sin pasarlo a `PeliasClient`, que hereda el plazo por contexto) y decorar con `_with_budget` los métodos públicos de búsqueda listados en research R6: abre `deadline_scope(self._total_timeout)` y ejecuta el cuerpo con `asyncio.wait_for(…, restante)` convirtiendo `asyncio.TimeoutError` en `ServiceTimeoutError`; `find_batch`/`find_reverse_batch` solo abren el ámbito, sin `wait_for` exterior
- [X] T021 [US2] Ejecutar la suite completa, incluidos tests/integration/test_complex_failures.py y tests/integration/test_robustness.py sin cambios

**Checkpoint**: US1 + US2 cubren todo el lado de transporte.

---

## Phase 5: User Story 3 — Parser público coherente con find() (P1)

**Goal**: `parse_query` público como única fuente de clasificación para `find()` y el MCP.

**Independent Test**: tabla de contracts/query-parser.md sin red.

### Tests US3 (escribir primero, deben fallar)

- [X] T022 [P] [US3] Tests del parser en tests/unit/test_query_parser.py con la tabla de contracts/query-parser.md: `kind` y datos de cada fila; `epsg = explícito or default_epsg` y `epsg_explicit`; modelos congelados (asignar lanza error); `text` no `str` → `ParsingError`; antes de fijar cada fila, comprobar el resultado real de los `_parse_*` de 2.4.2 y usar ese (FR-016)
- [X] T023 [P] [US3] Test de coherencia en tests/unit/test_query_parser.py (SC-004): para cada fila, parchear `_find_rectangle`, `_find_point_coordinate`, `find_road`, `find_address`, `find_placename` con `AsyncMock` y comprobar que `find()` llama exactamente al que corresponde al `kind` con los argumentos del modelo (tabla de data-model.md); y que una implementación de referencia del orden de 2.4.2 (los cuatro `_parse_*` en secuencia con las condiciones de `_find_data` actual) da el mismo `kind`
- [X] T024 [P] [US3] Test de `GeoFinder.parse_query(text, default_epsg)` igual a `parse_query` en tests/unit/test_query_parser.py
- [X] T025 [P] [US3] Adaptar tests/mcp_server/test_mcp_tools.py (research R10): quitar del fixture `mock_geofinder` las líneas que fijan `_parse_*` y quitar los `return_value` de `_parse_*` de los tests `test_parse_search_query_*`, manteniendo textos y aserciones; añadir test de `", 10, Barcelona"` → `placename` y test de que `parse_search_query` no llama a `get_geofinder`. Justificar el cambio en el mensaje del commit (research R10, constitución III)

### Implementación US3

- [X] T026 [US3] Crear geofinder/query.py: modelos pydantic `frozen=True` `RectangleQuery`, `CoordinateQuery`, `RoadQuery`, `AddressQuery`, `PlacenameQuery` con `kind: Literal[...]` y los campos de data-model.md (`municipality: str | None`, `street_type: str | None`, `street: str`, `number: str`, `km: str`, `epsg: int`, `epsg_explicit: bool`); `ParsedQuery = Annotated[Union[...], Field(discriminator="kind")]`; `parse_query(text, default_epsg=25831)` reutilizando `GeoFinder._parse_*` (importados sin ciclos: mover los cuatro a funciones de query.py y dejar en `GeoFinder` los `staticmethod` que las llaman, mismo retorno, FR-017) con el orden y condiciones de research R9
- [X] T027 [US3] Añadir `GeoFinder.parse_query` en geofinder/geofinder.py y reescribir `_find_data` para despachar con `match` sobre el `kind` de `parse_query(text, default_epsg)` (tabla de data-model.md)
- [X] T028 [US3] Reescribir `parse_search_query` en geofinder/mcp_server.py sobre `parse_query`, con las mismas claves de respuesta (`query_type`, `confidence`, `details`, `suggestion`, `example`, `note`) y los mismos valores por defecto (`"no detectado"`, `"Carrer"`, `epsg` resuelto); sin llamadas a `_parse_*` ni a `get_geofinder` (SC-005)
- [X] T029 [US3] Ejecutar la suite completa, incluidos tests/unit/test_parsing.py y tests/integration/test_geofinder.py sin cambios; `grep -n "_parse_" geofinder/mcp_server.py` sin resultados

**Checkpoint**: clasificación única para `find()` y MCP.

---

## Phase 6: User Story 4 — Nada cambia para quien no usa las novedades (P2)

**Goal**: compatibilidad total con 2.4.2 y errores de configuración tempranos.

**Independent Test**: suite previa + guarda de API.

- [X] T030 [P] [US4] Tests en tests/unit/test_transport.py y tests/unit/test_transport_geofinder.py: `http_client=` + `transport=` → `ConfigurationError` en `PeliasClient(...)` y en `GeoFinder(...)` (en el constructor, sin petición); `PeliasClient(url, http_client=c)` usa `c`, `client is c`, `close()` no lo cierra
- [X] T031 [US4] Implementar la validación `http_client` + `transport` en `PeliasClient.__init__` (geofinder/pelias.py) y en `GeoFinder.__init__` (geofinder/geofinder.py)
- [X] T032 [US4] Actualizar tests/unit/test_public_api.py (research R11): `__all__` debe contener todo lo de la referencia y, como añadidos, exactamente `HTTPTransport`, `HttpxTransport`, `TransportResponse`, `parse_query`, `ParsedQuery`, `RectangleQuery`, `CoordinateQuery`, `RoadQuery`, `AddressQuery`, `PlacenameQuery`; `ALLOWED_ADDITIONS` con `transport=None` y `total_timeout=None` en `PeliasClient.__init__` y `GeoFinder.__init__`. Justificar el cambio en el mensaje del commit (research R11, constitución III)
- [X] T033 [US4] Exportar los nuevos nombres en geofinder/__init__.py (`__all__` e imports) y mencionar transporte y parser en el docstring del paquete
- [X] T034 [US4] Ejecutar la suite completa y tests/integration/test_dependency_injection.py sin cambios

---

## Phase 7: Polish & Cross-Cutting

- [X] T035 [P] Documentar transporte, presupuesto y `parse_query` en README.md (sección de uso con ejemplo del adaptador de contracts/transport.md) y la ayuda de test `pelias_mock` en README-DEV.md
- [X] T036 [P] Añadir en CHANGELOG.md, bajo [Unreleased]: Added (transporte, `total_timeout`, `parse_query` y modelos) y Changed (anotación de `PeliasClient.client`, `last_sent()` tras fallo incluye la query, `__cause__` de errores finales, `parse_search_query` con calle vacía → `placename`), según contracts/public-api.md
- [X] T037 [P] Marcar B6 y el principio V como hechos en MEJORAS.md (local) con referencia a esta feature
- [X] T038 Gate final: `uv run --no-sync ruff check .`, `uv run --no-sync mypy geofinder`, `uv run --no-sync pytest` con `UV_PYTHON=3.10`, `3.11` y `3.12`; y `uv run --no-sync pytest --integration -m contract -v --no-cov` contra el ICGC (FR-012); anotar resultados en «Notas de ejecución»
- [X] T039 Recorrer specs/002-transporte-parser/quickstart.md completo y comprobar SC-001..SC-006

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 → US2 (mismo fichero `pelias.py`).
- US3 depende solo de Phase 1; puede hacerse en paralelo con US1/US2 (toca `geofinder.py` en otra zona: coordinar T012/T020 con T027).
- US4: T030–T031 tras US1; T032–T033 tras US1, US2 y US3 (necesita todos los nombres).
- Polish tras todas las historias.

### Paralelo dentro de cada historia

- US1: T004, T005, T006, T007 juntos (tests); luego T008 → T009 → T010 → T011 → T012.
- US2: T014, T015, T016, T016b, T017 juntos; luego T018 → T019 → T020.
- US3: T022, T023, T024, T025 juntos; luego T026 → T027 → T028.
- Polish: T035, T036, T037 juntos.

## Implementation Strategy

1. **MVP**: Phase 1–3 (US1). Ya permite construir el adaptador SafeHTTP en el servidor MCP.
2. US2 para que los fallos se comporten bien bajo SafeHTTP y el timeout del núcleo.
3. US3 independiente; puede adelantarse si interesa antes el parser.
4. US4 y Polish cierran la compatibilidad y la documentación.
5. Un commit por historia (sin coautoría), suite en verde antes de cada uno.

## Notas de ejecución

- T001 línea base: ruff OK, mypy OK, 232 passed / 16 skipped.
- T013 (US1): 262 passed / 16 skipped. La guarda de API se ajusta por partes en cada historia
  (añadidos de US1 ya listados) para que cada commit quede en verde; T032 la completa.
- T030 adelantada en parte: los tests de `http_client` + `transport` ya están en test_transport.py
  y test_transport_geofinder.py, y la validación (T031) en ambos constructores.
- T018: sin código adicional; las filas de la tabla R5 ya pasaban con T010 (verificado por T014).
- T019: el plazo usa `time.monotonic()` (no `loop.time()`) para poder leerlo sin loop; es el mismo
  reloj monotónico. Un `TimeoutError` ajeno al presupuesto (plazo no vencido) no se confunde con él.
- T021 (US2): 302 passed / 16 skipped en 3.10, 3.11 y 3.12.
- T022: la tabla de contracts/query-parser.md tenía una fila mal: en 2.4.2 `"430000,5 4580000,5"`
  es un **rectángulo** (la coma también separa números), no una coordenada con coma decimal. El
  test fija lo que hace el código (FR-016); el hallazgo va a MEJORAS.md para tratarlo aparte.
  Se añadieron `Avda. Diagonal 100 Barcelona` (dirección sin comas).
- T026: los cuatro detectores se movieron a geofinder/query.py; `GeoFinder._parse_*` son
  `staticmethod` que apuntan a ellos (mismo retorno, tests de parsing previos sin cambios).
- T029 (US3): 370 passed / 16 skipped; `grep _parse_ geofinder/mcp_server.py` vacío.
- T034 (US4): test_public_api + test_dependency_injection: 46 passed, sin cambios en este último.
- T037: MEJORAS.md marca B6 y el punto de inyección de transporte (sección E); añade B13 (coma
  decimal ambigua).
- T038: ruff OK, mypy OK (15 ficheros); 370 passed / 16 skipped en 3.10, 3.11 y 3.12; cobertura
  89 % (antes 83 %); contrato contra el ICGC real: 9 passed con el transporte por defecto.
- T039: quickstart contra el ICGC real: `find_sync` por defecto, `find_sync` con transporte propio
  y `total_timeout=8`, presupuesto de 0,01 s cortado en 0,011 s, `search_nearby` con 5 s → 31
  resultados. Hallazgo: un cliente httpx inyectado no puede compartirse entre varias llamadas
  `*_sync` (cada una abre su loop); ya pasaba con `http_client=` en 2.4.2. Documentado en README.
