# Feature Specification: Estabilización de la librería

**Feature Branch**: `develop` (directorio de spec: `001-estabilizar-libreria`)

**Created**: 2026-11-28

**Status**: Draft

**Input**: User description: "Estabilización de la librería geofinder-icgc antes de la 3.0.0: dejar
ruff, mypy estricto y pytest en verde y corregir las regresiones y bugs conocidos, sin cambiar la API
pública (A1–A5, D6, D7 de MEJORAS.md). Cada bug corregido debe llevar un test que falle antes del
arreglo." Ampliado: "Testear también los endpoints del ICGC para detectar cambios."

## User Scenarios & Testing *(mandatory)*

Actores:

- **Usuario de la librería**: desarrollador que instala `geofinder-icgc` desde PyPI y llama a su API.
- **Mantenedor**: quien integra cambios en `develop`/`master` y publica versiones.

### User Story 1 - Las búsquedas en lote devuelven lo que se pide (Priority: P1)

Un usuario procesa una lista de búsquedas de texto en lote. Hoy cada búsqueda del lote devuelve como
mucho un resultado, aunque el servicio tenga más, y pedir que no se use la caché no tiene efecto.
Tras la corrección, cada búsqueda del lote devuelve el mismo número de resultados que la misma
búsqueda hecha de forma individual, y la opción de caché se respeta.

**Why this priority**: es un resultado incorrecto silencioso en la API pública; el usuario no recibe
error, solo datos incompletos.

**Independent Test**: lanzar un lote contra un servicio simulado que devuelve varios resultados por
búsqueda y comprobar el número de resultados y si se consultó la caché.

**Acceptance Scenarios**:

1. **Given** un servicio que devuelve 5 resultados para «Barcelona», **When** el usuario lanza un lote
   con «Barcelona», **Then** la respuesta del lote contiene los mismos resultados que una búsqueda
   individual de «Barcelona» con los valores por defecto.
2. **Given** un lote ya lanzado una vez, **When** el usuario lo relanza indicando que no use la caché,
   **Then** se vuelve a consultar el servicio para cada búsqueda.
3. **Given** un lote de geocodificación inversa, **When** se lanza, **Then** cada coordenada respeta el
   número de resultados y la opción de caché indicados (mismo contrato que el lote de texto).

---

### User Story 2 - La API síncrona falla de forma clara dentro de código asíncrono (Priority: P1)

Un usuario llama a un método síncrono (`*_sync`) desde código que ya se ejecuta dentro de un bucle de
eventos (por ejemplo, un notebook o un servidor asíncrono). Hoy recibe un error confuso de la propia
gestión interna, no el que explica el problema. Tras la corrección recibe un error claro que le dice
que use la versión asíncrona; y fuera de un bucle de eventos los métodos síncronos funcionan, también
si se llaman varias veces seguidas con la misma instancia.

**Why this priority**: la API síncrona es la puerta de entrada para scripts sencillos; un error
engañoso hace perder tiempo y no se sabe cómo resolverlo.

**Independent Test**: llamar a un método síncrono dentro y fuera de un bucle de eventos con un
servicio simulado.

**Acceptance Scenarios**:

1. **Given** código que se ejecuta dentro de un bucle de eventos activo, **When** el usuario llama a
   cualquier método `*_sync`, **Then** recibe un error cuyo mensaje indica que debe usar el método
   asíncrono con `await`, y no queda ninguna corrutina sin esperar ni aviso de recurso no cerrado.
2. **Given** un script sin bucle de eventos, **When** el usuario llama dos veces seguidas a
   `find_sync` con la misma instancia, **Then** ambas llamadas devuelven resultados.
3. **Given** cualquier versión de Python soportada, **When** se usan los métodos síncronos, **Then** no
   se emite ningún aviso de obsolescencia propio de la gestión del bucle de eventos.

---

### User Story 3 - El mantenedor no puede publicar una versión rota (Priority: P1)

El mantenedor crea un tag de versión. Hoy la publicación en PyPI se hace sin ejecutar ninguna
comprobación y llegó a publicarse código con errores de tipado y lint. Tras el cambio, la publicación
solo ocurre si el lint, la comprobación de tipos y los tests pasan en todas las versiones de Python
soportadas; y cada push o pull request a `develop` o `master` ejecuta esas mismas comprobaciones.

**Why this priority**: es la salvaguarda que impide que se repita la regresión de `pelias.py`; sin
ella, las correcciones de esta feature pueden volver a perderse.

**Independent Test**: provocar un fallo de lint en una rama y comprobar que el CI falla; revisar que el
job de publicación depende del de comprobaciones.

**Acceptance Scenarios**:

1. **Given** un push a `develop` con un error de lint, **When** se ejecuta el CI, **Then** el CI falla
   e informa del error.
2. **Given** un tag `vX.Y.Z` sobre un commit cuyos tests fallan en alguna versión soportada, **When**
   se ejecuta el workflow de publicación, **Then** no se publica nada en PyPI.
3. **Given** un tag sobre un commit en verde, **When** se ejecuta el workflow, **Then** se publica como
   hasta ahora (trusted publishing).

---

### User Story 4 - El código base vuelve a pasar sus propias comprobaciones (Priority: P2)

El mantenedor ejecuta lint, tipos y tests en local y obtiene verde sin excepciones. Hoy fallan por la
regresión de `pelias.py`, un error de tipos en el logging, un test con la versión escrita a mano y una
versión objetivo de lint que no coincide con la mínima soportada.

**Why this priority**: es condición previa para el resto del trabajo de la 3.0.0 (constitución,
principio IV), pero no cambia el comportamiento para el usuario.

**Independent Test**: ejecutar las tres comprobaciones en local en Python 3.10 y 3.12.

**Acceptance Scenarios**:

1. **Given** el repositorio tras la feature, **When** se ejecutan lint, comprobación estricta de tipos
   y tests sin integración, **Then** los tres terminan sin errores.
2. **Given** que se cambie `__version__`, **When** se ejecutan los tests, **Then** ningún test falla por
   ese motivo.
3. **Given** el cliente del servicio, **When** se crea sin URL explícita, **Then** usa
   `https://eines.icgc.cat` y los endpoints `/geocodificador/cerca`, `/geocodificador/invers` y
   `/geocodificador/autocompletar`, como en la 2.4.2.

---

### User Story 5 - Detectar a tiempo los cambios del servicio del ICGC (Priority: P2)

El mantenedor necesita saber cuándo el ICGC cambia sus endpoints o el formato de sus respuestas,
antes de que lo descubra un usuario. Hoy los tests trabajan con respuestas simuladas mínimas escritas a mano
(p. ej. solo `nom` y coordenadas `[0, 0]`, sin `etiqueta`, `layer` ni `addendum`), así que el parseo
nunca se prueba contra la forma real; y los pocos tests contra el servicio real solo se ejecutan a mano. Tras el cambio hay tests de contrato contra el servicio real
que comprueban, para cada endpoint y tipo de búsqueda que usa la librería, que responde y que su
respuesta trae los campos de los que depende la librería; se ejecutan de forma periódica y bajo
demanda, y avisan cuando algo cambia.

**Why this priority**: la librería depende por completo de un servicio externo sin contrato
publicado; un cambio de formato rompe a los usuarios sin que ningún test unitario falle.

**Independent Test**: ejecutar solo los tests de contrato contra el servicio real y comprobar que
pasan; alterar la lista de campos esperados y comprobar que el fallo nombra el endpoint y el campo.

**Acceptance Scenarios**:

1. **Given** el servicio del ICGC disponible, **When** se ejecutan los tests de contrato, **Then** se
   comprueban los tres endpoints (búsqueda, inversa y autocompletado) y los tipos de búsqueda de la
   librería (topónimo, dirección, punto kilométrico, inversa por capas), y pasan.
2. **Given** que el servicio deja de enviar un campo del que depende la librería, **When** se ejecutan,
   **Then** el fallo indica el endpoint, la búsqueda y el campo que falta.
3. **Given** el calendario periódico, **When** llega la ejecución, **Then** los tests de contrato se
   ejecutan solos y un fallo queda visible para el mantenedor.
4. **Given** que el servicio no responde (caída o timeout), **When** se ejecutan, **Then** el resultado
   distingue «servicio no disponible» de «contrato cambiado».
5. **Given** la ejecución normal de tests (local o CI de push/PR), **When** se lanza, **Then** los tests
   de contrato no se ejecutan (no acceden a red).

### Edge Cases

- Lote con búsquedas repetidas: se deduplican, pero la respuesta conserva el orden y la longitud de la
  lista original.
- Lote con `ignore_errors=False` y una búsqueda que falla: el error se propaga como hasta ahora.
- Método síncrono llamado desde un hilo sin bucle de eventos mientras otro hilo sí tiene uno: funciona
  (solo cuenta el bucle del hilo actual).
- Método síncrono llamado tras un fallo de red en una llamada síncrona anterior: la siguiente llamada
  funciona con un cliente nuevo.
- Tests ocultos: los tests sin red de `tests/integration/` se saltan por su marca y ocultaron la
  regresión de `PeliasClient`; al activarlos, sus fallos se corrigen en el código (constitución III).
- Código que compruebe tipos sobre la librería instalada: las anotaciones de `PeliasClient` vuelven a
  estar disponibles.
- Contrato: el ICGC cambia el orden o el número de resultados de una búsqueda (datos vivos): el test
  no falla por eso; solo comprueba estructura, tipos y campos, nunca resultados concretos frágiles.
- Contrato: un campo opcional (p. ej. `bloc`, `distancia`) aparece en unas respuestas y no en otras:
  solo se exige lo que la librería necesita para construir sus resultados.
- Contrato: el ICGC añade campos nuevos: no es un fallo.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `find_batch` MUST aplicar a cada búsqueda los mismos valores de `default_epsg`, tamaño y
  `use_cache` que recibe, con el mismo efecto que llamar a `find_response` con esos argumentos.
- **FR-002**: `find_reverse_batch` MUST cumplir el mismo contrato que FR-001 para `epsg`, `layers`,
  `size` y `use_cache` (verificado con test, aunque hoy no presente el fallo).
- **FR-003**: Los métodos `*_sync` MUST lanzar, si hay un bucle de eventos activo en el hilo actual, un
  `RuntimeError` con un mensaje que indique usar el método asíncrono con `await`, sin dejar corrutinas
  sin esperar.
- **FR-004**: Sin bucle de eventos activo, los métodos `*_sync` MUST ejecutar la operación y devolver
  su resultado, y llamadas sucesivas con la misma instancia MUST funcionar.
- **FR-005**: La gestión del bucle de eventos MUST NOT usar APIs obsoletas en las versiones de Python
  soportadas (3.10–3.12).
- **FR-006**: `PeliasClient` MUST recuperar las anotaciones de tipo completas y cumplir el lint del
  proyecto, conservando la URL por defecto y los endpoints de la 2.4.2, y MUST recuperar lo que la
  regresión eliminó respecto a la 2.4.0: el argumento `timeout=` del constructor y el rechazo, como
  `ServiceError`, de una respuesta JSON sin la clave `features`.
- **FR-007**: `geofinder/utils/logging.py` MUST pasar la comprobación estricta de tipos sin silenciar
  el error con un `ignore` sin justificar, y MUST importarse en Python 3.10 (hoy usa una constante que
  solo existe desde 3.11 y el servidor MCP no arranca en 3.10).
- **FR-008**: Ningún test MUST comparar la versión del paquete con un literal; MUST compararla con la
  versión del paquete instalado o validar solo su formato.
- **FR-009**: La versión objetivo del lint MUST ser Python 3.10, la mínima declarada.
- **FR-010**: MUST existir un CI que, en cada push y pull request a `develop` y `master`, ejecute lint,
  comprobación estricta de tipos y tests sin integración en Python 3.10, 3.11 y 3.12.
- **FR-011**: El workflow de publicación MUST ejecutar esas mismas comprobaciones y MUST NOT construir
  ni publicar si alguna falla.
- **FR-012**: Cada bug corregido (FR-001, FR-003, FR-004) MUST tener un test que falle con el código
  actual y pase tras la corrección.
- **FR-013**: La API pública (lo exportado en `geofinder/__init__.py` y las firmas de sus métodos
  públicos) MUST NOT cambiar.
- **FR-014**: Los tests de esta feature MUST NOT acceder a red, salvo los de contrato (FR-015), que
  van marcados como integración y quedan fuera de la ejecución por defecto.
- **FR-015**: MUST haber tests de contrato contra el servicio real que cubran los endpoints de
  búsqueda, inversa y autocompletado, y las búsquedas de topónimo, dirección, punto kilométrico e
  inversa con cada capa que usa la librería.
- **FR-016**: Cada test de contrato MUST comprobar: respuesta correcta en formato JSON, estructura de
  colección de features, geometría de tipo punto con coordenadas dentro de Cataluña, y la presencia
  y el tipo de los campos de los que depende la conversión a resultados de la librería (por capa).
- **FR-017**: Un fallo de contrato MUST identificar el endpoint, la búsqueda y el campo afectado; un
  fallo de disponibilidad del servicio (conexión, timeout, HTTP 5xx) MUST distinguirse de un cambio de
  contrato. Un HTTP 4xx (p. ej. endpoint renombrado) es cambio de contrato e indica endpoint y código.
- **FR-018**: Los tests de contrato MUST ejecutarse de forma periódica (al menos semanal) y bajo
  demanda en el CI, y MUST NOT bloquear el CI de push/PR ni la publicación.
- **FR-019**: Los tests unitarios de conversión de respuestas a resultados MUST usar respuestas reales
  capturadas del servicio (fixtures), y un test sin red MUST comprobar que esas fixtures cumplen el
  mismo contrato que los tests de contrato. Los mocks mínimos de los tests de reintentos y fallos de
  transporte pueden seguir como están (no prueban el parseo).
- **FR-020**: Solo los tests que acceden de verdad a red MUST estar marcados como integración; los
  tests sin red que hoy están marcados así (y por eso nunca se ejecutan) MUST ejecutarse por defecto,
  y los tests sin marca que hoy acceden a red MUST dejar de hacerlo.

### Key Entities

- **Lote de búsquedas**: lista ordenada de textos (o coordenadas) con opciones comunes; produce una
  lista de respuestas del mismo tamaño y orden.
- **Comprobaciones de calidad**: lint, tipos estrictos y tests sin integración, sobre cada versión de
  Python soportada.
- **Contrato del servicio**: por endpoint y capa, los campos de la respuesta de los que depende la
  librería y su tipo. Observado el 2026-11-28: colección GeoJSON con `features`; cada feature con
  geometría `Point` y `properties` con `etiqueta`, `nom`, `layer`, `municipi`, `comarca`,
  `id_municipi`, `id_comarca`; los topónimos añaden `addendum.id_tipus` y `addendum.tipus`; las
  direcciones `tipus_via`; los puntos kilométricos `km` y `via`. Capas de topónimos: `topo1`/`topo2` en
  búsqueda y `tops` en inversa.
- **Fixture de respuesta real**: respuesta capturada del servicio, guardada en el repositorio y usada
  por los tests unitarios en lugar de respuestas escritas a mano.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Lint, comprobación de tipos y tests terminan con 0 errores y 0 tests fallidos en Python
  3.10, 3.11 y 3.12 (hoy: 10 errores de lint, 14 de tipos y 1 test fallido).
- **SC-002**: Para un lote de N búsquedas, el número total de resultados coincide al 100 % con la suma
  de las mismas N búsquedas hechas una a una.
- **SC-003**: El 100 % de las llamadas síncronas dentro de un bucle de eventos producen el error
  explicativo, sin avisos de corrutinas no esperadas.
- **SC-004**: Un tag sobre código con cualquier comprobación en rojo no produce ninguna versión nueva
  en PyPI.
- **SC-005**: Ningún usuario de la 2.4.2 necesita cambiar su código: la suite existente pasa sin
  modificar las llamadas a la API pública.
- **SC-006**: Un cambio de formato del servicio que afecte a la librería se detecta en 7 días como
  mucho, sin intervención manual.
- **SC-007**: El 100 % de los endpoints y tipos de búsqueda que usa la librería tienen al menos un
  test de contrato.
- **SC-008**: El 100 % de las capas que la librería convierte a resultados (`address`, `topo1`,
  `topo2`, `tops`, `pk`) tienen al menos una fixture real usada por un test de conversión.

## Assumptions

- La feature se integra en `develop` y forma parte de la release única 3.0.0; no se publica una 2.4.3.
  `__version__` sigue en `2.4.2`.
- La versión correcta de `pelias.py` es la anterior a `1877113` más sus cambios de URL y endpoints.
  Verificado en el plan: `1877113` además eliminó `timeout=` y la validación de `features` (FR-006).
- El CI usa GitHub Actions (el repositorio está en GitHub) y las mismas versiones de Python que los
  classifiers de `pyproject.toml`.
- El cambio de `_sync` no altera el comportamiento visible fuera de un bucle de eventos, salvo eliminar
  el aviso de obsolescencia.
- Las incoherencias ya detectadas en `find_reverse_batch` (que hoy sí pasa bien sus argumentos) solo se
  fijan con test, no se reescriben.
- Los tests de contrato no bloquean la publicación porque el servicio es externo y puede estar caído;
  el mantenedor los lanza bajo demanda antes de cada release.
- Las diferencias de comportamiento ya observadas en el servicio (tamaño por capa, direcciones antes
  que topónimos, nombres de capa distintos por endpoint, campos `scn`/`id` ausentes) se fijan en los
  tests de contrato tal como son hoy, pero su corrección en la librería queda fuera de alcance
  (`MEJORAS.md`, puntos B8–B12).
- Fuera de alcance: transporte HTTP inyectable, parser público, eliminar el MCP y el resto de puntos B
  y D de `MEJORAS.md`. El MCP sigue en el paquete y sus tests deben seguir pasando.
