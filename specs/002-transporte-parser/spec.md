# Feature Specification: Transporte HTTP inyectable y parser público de consultas

**Feature Branch**: `develop` (directorio de spec: `002-transporte-parser`)

**Created**: 2026-11-28

**Status**: Draft

**Input**: User description: "Transporte HTTP inyectable y parser público de consultas en
geofinder-icgc (principio V de la constitución y punto B6 de MEJORAS.md), preparando el uso desde un
servidor MCP sobre mcp-secure-core cuya única salida a red es SafeHTTP. (1) Protocolo de transporte
pequeño, implementación por defecto con httpx e inyección en PeliasClient y GeoFinder; la librería
conserva URL, códigos HTTP, JSON, validación de 'features' y reintentos, desactivables y con un
presupuesto de tiempo total; un transporte inyectado no se cierra; `http_client=` sigue funcionando y
combinarlo con un transporte es ConfigurationError. (2) Parser público de consultas con un modelo
tipado; find() y el MCP actual lo usan. Sin cambios incompatibles."

## User Scenarios & Testing *(mandatory)*

Actores:

- **Integrador con salida a red controlada**: quien usa la librería dentro de un sistema que solo
  permite salir a red por su propio cliente (el caso inmediato: el servidor MCP sobre
  `mcp-secure-core`, cuyo cliente `SafeHTTP` solo hace GET https a una URL completa, sin
  redirecciones, y señala cualquier respuesta distinta de 200, un destino no permitido, un timeout o
  un fallo de red con su propia excepción, sin devolver el código de estado).
- **Usuario actual de la librería**: usa `GeoFinder`/`PeliasClient` tal cual, con o sin `http_client=`.
- **Consumidor que necesita saber qué tipo de búsqueda es un texto** antes de ejecutarla (el MCP
  actual con `parse_search_query`, interfaces que muestran «se buscará como dirección», etc.).

### User Story 1 - Usar la librería con mi propio cliente HTTP (Priority: P1)

Un integrador crea un objeto que sabe hacer «GET a esta URL» con su cliente de red y se lo pasa a
`GeoFinder` (o a `PeliasClient`). A partir de ahí, todas las peticiones al ICGC (búsqueda, inversa y
autocompletado) salen por ese objeto; la librería no abre ninguna conexión propia. El integrador no
reimplementa nada del ICGC: la librería sigue construyendo la URL con sus parámetros, interpretando la
respuesta, validándola y reintentando cuando toca.

**Why this priority**: es el bloqueo para construir el servidor MCP: sus reglas prohíben salir a red
por fuera de `SafeHTTP`.

**Independent Test**: inyectar un transporte de prueba que registra las URL y devuelve respuestas
reales capturadas; ejecutar `find`, `find_reverse` y `autocomplete` con la red bloqueada.

**Acceptance Scenarios**:

1. **Given** un `GeoFinder` con un transporte inyectado, **When** se ejecuta `find("Barcelona")`,
   **Then** la petición pasa por el transporte con una URL completa (endpoint y parámetros
   codificados) y el resultado es el mismo que con el transporte por defecto ante la misma respuesta.
2. **Given** un transporte que solo sabe devolver el cuerpo de una respuesta correcta y lanza su
   propia excepción en cualquier otro caso (como `SafeHTTP`), **When** se adapta a la librería,
   **Then** la adaptación cabe en una clase corta sin lógica del ICGC (ver SC-002).
3. **Given** un transporte inyectado, **When** se cierra el `GeoFinder` o el `PeliasClient`, **Then**
   el transporte no se cierra y puede seguir usándose desde otras instancias.
4. **Given** un transporte inyectado, **When** se usan los métodos `*_sync`, **Then** funcionan igual
   que con el transporte por defecto.

---

### User Story 2 - Los errores y reintentos se comportan igual con cualquier transporte (Priority: P1)

El integrador necesita que un fallo de su cliente llegue al usuario final como una excepción de la
librería, que se reintente solo lo que es transitorio y que el tiempo total nunca supere el que su
sistema le concede (el núcleo MCP corta cada herramienta a los pocos segundos).

**Why this priority**: sin esto, el transporte inyectado funciona solo en el camino feliz; un fallo
mal clasificado produce reintentos inútiles contra un destino prohibido o un timeout externo antes de
tiempo.

**Independent Test**: transportes de prueba que fallan de cada forma posible, midiendo número de
intentos, tipo de excepción y tiempo total.

**Acceptance Scenarios**:

1. **Given** un transporte que señala error de conexión o timeout, **When** se hace una petición,
   **Then** se reintenta según `max_retries` y, agotados los intentos, el usuario recibe
   `ServiceConnectionError` o `ServiceTimeoutError`.
2. **Given** un transporte que devuelve un código 5xx, **When** se hace una petición, **Then** se
   reintenta (si `retry_on_5xx`) y al final se recibe `ServiceHTTPError` con ese código; con un 4xx no
   se reintenta.
3. **Given** un transporte que lanza una excepción que no es de la librería (p. ej. «destino no
   permitido»), **When** se hace una petición, **Then** no se reintenta y el usuario recibe un
   `ServiceError` que conserva la excepción original como causa.
4. **Given** un presupuesto de tiempo total de T segundos y un transporte que siempre falla de forma
   transitoria, **When** se llama a cualquier método público de `GeoFinder` (también los que hacen
   varias peticiones, como `search_nearby`), **Then** la llamada termina en T segundos como mucho
   (más un margen pequeño) con `ServiceTimeoutError`, aunque queden reintentos.
5. **Given** `max_retries=0`, **When** el transporte falla, **Then** hay exactamente un intento.

---

### User Story 3 - Saber qué tipo de búsqueda es un texto, igual que la hará find() (Priority: P1)

Un consumidor pasa un texto a una función pública y recibe el tipo de búsqueda (rectángulo,
coordenada, carretera, dirección o topónimo) con sus datos ya extraídos (coordenadas y EPSG,
carretera y km, municipio/tipo de vía/calle/número). `find()` usa exactamente esa misma
clasificación, así que lo que dice el parser es lo que se busca.

**Why this priority**: hoy el MCP usa métodos privados y una condición distinta a la de `find()` para
las direcciones, así que puede anunciar «dirección» y buscar un topónimo; la constitución prohíbe que
los consumidores dependan de miembros privados (principio II).

**Independent Test**: tabla de textos de ejemplo (los de los tests de parseo actuales y casos límite)
comparando el tipo devuelto por el parser con el método de búsqueda que invoca `find()`, sin red.

**Acceptance Scenarios**:

1. **Given** `"430000 4580000 EPSG:25831"`, **When** se analiza, **Then** el tipo es coordenada con
   x=430000, y=4580000, EPSG 25831.
2. **Given** `"C-32 km 10"`, **When** se analiza, **Then** el tipo es carretera con carretera `C-32` y
   km `10`.
3. **Given** `"Barcelona, Diagonal 100"`, **When** se analiza, **Then** el tipo es dirección con
   municipio `Barcelona`, calle `Diagonal` y número `100`.
4. **Given** cualquier texto de la tabla de ejemplos, **When** se analiza y se ejecuta `find()` sobre
   él, **Then** el tipo coincide con la búsqueda que ejecuta `find()` en el 100 % de los casos.
5. **Given** un texto sin EPSG explícito, **When** se analiza indicando un EPSG por defecto, **Then**
   el resultado lleva ese EPSG y señala que no venía en el texto.
6. **Given** el MCP actual, **When** se usa `parse_search_query`, **Then** su tipo de consulta sale
   del parser público, ya no de los métodos privados.

---

### User Story 4 - Nada cambia para quien no usa las novedades (Priority: P2)

Un usuario de la 2.4.2 actualiza y su código sigue funcionando igual: `GeoFinder()` sin argumentos,
`http_client=` para compartir conexiones, el atributo `client` de `PeliasClient`, los métodos privados
de parseo (que algunos usan aunque no sean públicos) y los mismos resultados de búsqueda.

**Why this priority**: la feature suma API; romper la existente obligaría a una migración que no
aporta nada (principio II).

**Independent Test**: la suite actual y `tests/unit/test_public_api.py` pasan sin cambios en las
llamadas a la API.

**Acceptance Scenarios**:

1. **Given** `PeliasClient(url, http_client=mi_cliente)`, **When** se hacen peticiones, **Then** van
   por `mi_cliente`, `client` es `mi_cliente` y `close()` no lo cierra (como en 2.4.2).
2. **Given** `http_client=` y un transporte a la vez, **When** se crea el cliente, **Then** se recibe
   `ConfigurationError` antes de hacer ninguna petición.
3. **Given** código que llama a `GeoFinder._parse_point(...)` u otro método privado de parseo,
   **When** se ejecuta, **Then** devuelve lo mismo que en 2.4.2.

### Edge Cases

- Parámetros con caracteres especiales (`Carrer Aragó 50, Barcelona`, `boundary.circle.radius`): la
  URL que recibe el transporte los lleva codificados de forma que el ICGC los interpreta igual que
  hoy.
- Parámetros con valor `None`: no aparecen en la URL (como hoy).
- Un transporte que devuelve un cuerpo que no es JSON o un JSON sin `features`: `ServiceError`, como
  con el transporte por defecto.
- Presupuesto de tiempo menor que el timeout por petición: la petición en curso se corta al agotarse
  el presupuesto.
- Presupuesto no configurado: el comportamiento es el de hoy (sin límite total).
- Transporte inyectado compartido por varias instancias de `GeoFinder` a la vez (concurrencia): cada
  petición es independiente.
- Texto vacío o solo espacios en el parser: tipo topónimo con ese mismo texto, sin excepción
  (`find()` devuelve `[]` como hoy, sin llegar a analizarlo).
- Coordenadas WGS84 fuera de rango (`200 100 EPSG:4326`): el parser no las clasifica como coordenada,
  igual que hoy.
- Dirección sin municipio (`Balmes 123`): dirección con municipio vacío, como hoy hace `find()`.

## Requirements *(mandatory)*

### Functional Requirements

**Transporte**

- **FR-001**: La librería MUST definir un protocolo público de transporte con una única operación:
  GET a una URL completa (con su query string) con un timeout por petición, que devuelve el código de
  estado y el cuerpo como texto.
- **FR-002**: Un transporte MUST poder señalar fallos lanzando excepciones de la librería:
  `ServiceConnectionError` (red), `ServiceTimeoutError` (timeout) o `ServiceHTTPError` con código de
  estado (para transportes que no devuelven respuestas no correctas, como `SafeHTTP`).
- **FR-003**: La librería MUST ofrecer una implementación pública del protocolo basada en el cliente
  HTTP actual, que es la que se usa por defecto.
- **FR-004**: `PeliasClient` y `GeoFinder` MUST aceptar un transporte opcional; si se da, todas las
  peticiones al servicio pasan por él y la librería no abre conexiones propias.
- **FR-005**: La librería MUST seguir encargándose de construir la URL (base, endpoint, parámetros
  codificados, sin los de valor `None`), interpretar el código de estado, parsear el JSON, validar la
  clave `features` y reintentar.
- **FR-006**: Clasificación de fallos, igual para todo transporte: conexión y timeout → reintentables;
  5xx → reintentable si `retry_on_5xx`; 4xx → no reintentable; cualquier otra `ServiceError` del
  transporte → no reintentable, se propaga tal cual; cualquier otra excepción del transporte → no
  reintentable, envuelta en `ServiceError` con la original como causa.
- **FR-007**: `PeliasClient` y `GeoFinder` MUST aceptar un presupuesto de tiempo total. En
  `GeoFinder` cubre cada llamada a un método público entero (todas sus peticiones, en serie o en
  paralelo, reintentos y esperas incluidos; p. ej. `search_nearby` hace varias y comparten el mismo
  presupuesto; un lote cuenta como una sola llamada). En `PeliasClient` cubre cada llamada a
  `geocode`/`reverse`/`autocomplete`/`call`. Una llamada pública anidada dentro de otra no amplía el
  presupuesto de la exterior. Al agotarse, la llamada termina con `ServiceTimeoutError` sin más
  intentos. Sin presupuesto, el comportamiento es el actual.
- **FR-008**: La librería MUST NOT cerrar un transporte inyectado; solo cierra el que crea ella.
- **FR-009**: `http_client=` MUST seguir funcionando como en 2.4.2 (se usa ese cliente y no se cierra);
  pasar `http_client=` y un transporte a la vez MUST lanzar `ConfigurationError`.
- **FR-010**: El atributo `client` de `PeliasClient` MUST seguir siendo el cliente HTTP en uso cuando
  se usa el transporte por defecto o `http_client=`; con un transporte inyectado distinto MUST ser
  `None`.
- **FR-011**: `last_sent()` MUST devolver la URL completa de la última petición, con cualquier
  transporte.
- **FR-012**: Con el transporte por defecto, las peticiones al ICGC MUST ser equivalentes a las de hoy
  (mismo endpoint y mismos parámetros decodificados).

**Parser**

- **FR-013**: La librería MUST exponer una función pública que, dado un texto y un EPSG por defecto,
  devuelve un modelo tipado con el tipo de consulta (`rectangle`, `coordinate`, `road`, `address`,
  `placename`) y sus datos: coordenadas y EPSG (indicando si venía en el texto), límites del
  rectángulo, carretera y km, municipio/tipo de vía/calle/número, o el texto del topónimo.
- **FR-014**: `GeoFinder` MUST exponer la misma operación como método público.
- **FR-015**: `find()` MUST decidir qué búsqueda ejecutar a partir de ese parser público, de modo que
  la clasificación del parser y la búsqueda de `find()` coincidan siempre.
- **FR-016**: La clasificación MUST ser idéntica a la que hace hoy `find()` (mismo orden de
  prioridad: rectángulo, coordenada, carretera, dirección, topónimo; mismas reglas).
- **FR-017**: Los métodos privados `_parse_rectangle`, `_parse_point`, `_parse_road` y
  `_parse_address` MUST seguir existiendo y devolviendo lo mismo que en 2.4.2.
- **FR-018**: `parse_search_query` del servidor MCP del paquete MUST obtener el tipo y los datos del
  parser público, sin llamar a métodos privados, conservando sus claves de respuesta actuales.

**General**

- **FR-019**: Los nuevos elementos públicos (protocolo, implementación por defecto, función de
  parseo y su modelo) MUST exportarse en `geofinder/__init__.py` y documentarse.
- **FR-020**: Ningún cambio incompatible en la API pública existente (`tests/unit/test_public_api.py`
  sigue pasando; solo se permiten parámetros nuevos opcionales con palabra clave).
- **FR-021**: Cada comportamiento nuevo MUST tener tests sin red, escritos antes que el código.

### Key Entities

- **Transporte**: objeto que hace GET a una URL completa con un timeout y devuelve código de estado y
  cuerpo de texto, o lanza una excepción de la librería. No conoce el ICGC.
- **Respuesta de transporte**: código de estado, cuerpo de texto y URL final.
- **Presupuesto de tiempo**: segundos máximos que puede durar una llamada a un método público de la
  librería, con todas sus peticiones y reintentos.
- **Consulta analizada**: tipo de consulta y sus datos; es la entrada de la que parte `find()`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Con un transporte inyectado y la red bloqueada, el 100 % de las operaciones públicas de
  búsqueda (`find`, `find_response`, `find_reverse`, `autocomplete`, `search_nearby`, lotes y sus
  versiones síncronas) funcionan.
- **SC-002**: Un adaptador para un cliente que solo devuelve el cuerpo de una respuesta correcta y
  lanza su propia excepción en otro caso ocupa 30 líneas o menos y no contiene lógica del ICGC
  (verificado con un adaptador de ejemplo en los tests).
- **SC-003**: Con un presupuesto de T segundos y fallos transitorios continuos, ninguna llamada a un
  método público (incluidas las que encadenan varias peticiones) dura más de T + 0,5 segundos.
- **SC-004**: Para todos los textos de la tabla de ejemplos, el tipo del parser coincide con la
  búsqueda ejecutada por `find()` en el 100 % de los casos, y con la clasificación de la 2.4.2 en el
  100 % de los casos.
- **SC-005**: El servidor MCP del paquete no contiene ninguna llamada a métodos `_parse_*`.
- **SC-006**: La suite existente (232 tests) y la guarda de API pública pasan sin modificar ninguna
  llamada a la API pública.

## Assumptions

- La librería sigue dependiendo del cliente HTTP actual para su transporte por defecto (constitución
  VII); el protocolo no obliga a usarlo.
- El transporte es asíncrono, como el resto de la librería.
- Un transporte como `SafeHTTP`, que no expone el código de estado de una respuesta no correcta, se
  adapta lanzando `ServiceHTTPError` cuando conoce el código, o `ServiceConnectionError` /
  `ServiceError` cuando no; el adaptador real para `SafeHTTP` vive en el repositorio del servidor MCP,
  no en esta librería (principio I). Aquí solo hay un adaptador de ejemplo en los tests.
- El presupuesto de tiempo es opcional y por defecto desactivado; el valor recomendado para el
  servidor MCP lo decidirá ese servidor.
- Los tests que hoy sustituyen el método `get` del cliente HTTP interno siguen siendo válidos con el
  transporte por defecto; si alguno depende de detalles internos que cambian (p. ej. cómo se pasan los
  parámetros), se ajusta la ayuda de test, no el comportamiento (constitución III).
- Fuera de alcance: eliminar el MCP del paquete, los puntos B8–B12 de `MEJORAS.md` y cualquier cambio
  en los resultados de las búsquedas.
