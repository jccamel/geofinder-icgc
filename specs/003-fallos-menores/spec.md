# Feature Specification: Corrección de fallos menores de la librería

**Feature Branch**: `develop` (directorio de spec: `003-fallos-menores`)

**Created**: 2026-11-28

**Status**: Draft

**Input**: User description: "Corregir los fallos menores de la librería (MEJORAS.md sección B)
antes de la 3.0.0: B9 orden de topónimos, B8 size por capa, B13 coma decimal, B1 time_ms en caché,
B2 parámetros de los *_sync, B3 caché antes de recortar, B4 is_rectangle, B5 close(), B10 nombres
de capa, B11 deduplicación sin id, B12 documentar búsqueda sin texto. Se permite cambiar resultados
de búsqueda (3.0.0 con migración). Fuera de alcance: B7 y quitar el MCP."

## User Scenarios & Testing *(mandatory)*

Actor: **usuario de la librería** (scripts, aplicaciones y el futuro servidor MCP) que busca lugares
de Cataluña y confía en el primer resultado, en el número de resultados que pide y en que la API
se comporte igual en todas sus variantes.

### User Story 1 - El primer resultado de un topónimo es el lugar buscado (Priority: P1)

Quien busca «Barcelona», «Girona» o «Montserrat» espera que el primer resultado sea la ciudad o el
lugar, no una calle que contiene esa palabra. `search_nearby("Barcelona")` debe buscar cerca de la
ciudad.

**Why this priority**: hoy `find("Barcelona")[0]` es la «Carretera de Barcelona» de Avinyonet del
Penedès y `search_nearby` busca a 40 km del lugar pedido. Es el fallo más visible para un usuario.

**Independent Test**: con la respuesta real capturada del ICGC para «Barcelona», el primer resultado
de `find` es el municipio y `search_nearby` usa sus coordenadas.

**Acceptance Scenarios**:

1. **Given** la respuesta real del ICGC para «Barcelona» (direcciones primero, luego topónimos),
   **When** se llama a `find("Barcelona")`, **Then** el primer resultado es «Barcelona» de tipo
   «Cap de municipi».
2. **Given** esa misma respuesta, **When** se llama a `search_nearby("Barcelona")`, **Then** la
   búsqueda cercana usa las coordenadas del municipio.
3. **Given** un texto que solo coincide con direcciones, **When** se busca como topónimo, **Then**
   se devuelven esas direcciones (no se pierde nada por reordenar).
4. **Given** el orden de prioridad elegido, **When** dos resultados tienen la misma prioridad,
   **Then** conservan el orden en que los devolvió el ICGC.

Orden de prioridad (decidido: opción B): 1) `topo1` de tipo «Cap de municipi»; 2) resto de `topo1`;
3) `topo2`; 4) cualquier otra capa (direcciones, puntos kilométricos). Dentro de cada grupo se
conserva el orden del ICGC.

---

### User Story 2 - Pido N resultados y recibo como mucho N (Priority: P1)

Quien llama a cualquier búsqueda con `size=5` recibe como mucho 5 resultados, también en
`autocomplete`, `find_reverse`, `find_road`, `find_address` y `find_placename`.

**Why this priority**: el ICGC aplica `size` a cada capa, así que `autocomplete("Barc", size=5)`
devuelve hasta 15. Rompe paginaciones, interfaces y el límite de salida de una herramienta MCP.

**Independent Test**: con respuestas reales de varias capas, cada método público devuelve
`len(resultados) <= size`.

**Acceptance Scenarios**:

1. **Given** una respuesta con 5 resultados por capa en 3 capas, **When** se pide `size=5` a
   cualquier método público de búsqueda, **Then** se devuelven 5 resultados.
2. **Given** el recorte y el orden de la US1, **When** se recorta un topónimo, **Then** se conservan
   los de mayor prioridad.
3. **Given** `size=None`, **When** se busca, **Then** se usa `default_size` como límite.
4. **Given** una búsqueda por coordenadas o por rectángulo, que añade una entrada propia (el punto o
   el rectángulo), **When** se pide `size=N`, **Then** se devuelven como mucho N resultados del ICGC
   más esa entrada (documentado), como hoy.

---

### User Story 3 - Las coordenadas con coma decimal se buscan como coordenadas (Priority: P2)

Quien escribe coordenadas con coma decimal (habitual en catalán y castellano) obtiene una búsqueda
por coordenadas y no un rectángulo absurdo.

**Why this priority**: `"430000,5 4580000,5"` se interpreta hoy como el rectángulo (430000, 5,
4580000, 5). Afecta a quien copia coordenadas de una hoja de cálculo en formato europeo.

**Independent Test**: tabla de textos con coma decimal, coma separadora y mezclas, comprobando el
tipo devuelto por `parse_query`.

**Acceptance Scenarios**:

1. **Given** `"430000,5 4580000,5"`, **When** se analiza, **Then** es coordenada con x=430000.5 e
   y=4580000.5.
2. **Given** `"2,1734 41,3851 EPSG:4326"`, **When** se analiza, **Then** es coordenada WGS84.
3. **Given** `"1.0, 42.0, 2.0, 41.0"` (coma seguida de espacio), **When** se analiza, **Then** sigue
   siendo un rectángulo.
4. **Given** la regla elegida, **When** se analizan los textos de la tabla de la feature 002, **Then**
   solo cambia `"430000,5 4580000,5"` (de rectángulo a coordenada); el resto conserva su tipo.

Regla (decidida: opción A, con un matiz para no romper lo que ya funciona): cuando los números van
separados por espacios, una coma entre dos dígitos y sin espacios es separador decimal; una coma
seguida o precedida de espacio separa números. Si el texto no tiene espacios entre números
(`"430000,4580000"`, `"2.17,41.38"`, `"1,2,3,4"`), las comas siguen separando como hasta ahora.

---

### User Story 4 - La API se comporta igual en todas sus variantes (Priority: P2)

Las versiones síncronas aceptan los mismos parámetros que las asíncronas, la caché no altera los
resultados ni sus metadatos, `is_rectangle` reconoce una búsqueda por rectángulo, una instancia
cerrada se puede volver a usar y los nombres de capa funcionan en todos los métodos.

**Why this priority**: son incoherencias que obligan a conocer detalles internos (B1–B5, B10); no
dan resultados erróneos pero sí sorpresas.

**Independent Test**: un test por incoherencia, sin red.

**Acceptance Scenarios**:

1. **Given** una búsqueda inversa ya en caché, **When** se repite con `find_reverse_response`,
   **Then** la respuesta trae `time_ms` (B1).
2. **Given** `find_sync`, `find_response_sync`, `find_batch_sync` y `find_reverse_batch_sync`,
   **When** se llaman con `size` (los dos primeros) o `ignore_errors` (los lotes), **Then** se
   comportan como sus equivalentes asíncronos (B2).
3. **Given** `find(texto, size=3)` seguido de `find(texto, size=3)`, **When** la segunda sale de
   caché, **Then** devuelve exactamente lo mismo que la primera (B3).
4. **Given** el resultado de buscar un rectángulo, **When** se llama a `is_rectangle(resultados)`,
   **Then** devuelve `True`, y `get_rectangle` devuelve sus límites; con resultados de otra búsqueda
   devuelve `False` (B4).
5. **Given** un `GeoFinder` cerrado con `close()`, **When** se vuelve a buscar, **Then** funciona
   abriendo un cliente nuevo (B5).
6. **Given** `find_reverse(..., layers="topo1,address")` (o `search_nearby` con esas capas),
   **When** se busca, **Then** se piden los topónimos con el nombre de capa que entiende la
   búsqueda inversa (`tops`) (B10).
7. **Given** dos resultados del ICGC idénticos en nombre, tipo, capa y coordenadas, **When** se
   combinan los resultados de una búsqueda por coordenadas, **Then** aparecen una sola vez (B11).

### Edge Cases

- Topónimo sin ningún resultado de capas topo: el orden no cambia nada y el recorte se aplica igual.
- `size=0` o negativo: se usa `default_size`, igual en todos los métodos (hoy `find` con
  `size=0` devuelve `[]` y el resto usa `default_size`).
- Coma decimal en un solo número (`"430000,5 4580000"`): coordenada.
- Coordenadas con coma decimal y EPSG delante o detrás.
- `is_rectangle([])`: `False`, sin excepción.
- Textos sin espacios entre números (`"430000,4580000"`, `"2.17,41.38"`, `"1,2,3,4"`): se
  clasifican igual que en la feature 002 (las comas separan).
- `"2,17,41,38 EPSG:4326"`: el único espacio es el que precede al EPSG, no hay espacios entre
  números → las comas separan (rectángulo, como en 002).
- Varios municipios con el mismo nombre en `topo1` (p. ej. homónimos): todos van antes que el resto,
  en el orden del ICGC.
- `close()` dos veces seguidas, o `close()` y luego `*_sync`: sin error.
- Capa desconocida en `layers`: se envía tal cual (el ICGC decide), sin excepción.
- Una búsqueda sin texto devuelve `[]` sin llamar al ICGC (ya ocurre); el ICGC respondería 200 con
  lista vacía (B12).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Los resultados de una búsqueda de topónimo (`find_placename` y `find` cuando el texto
  es un topónimo) MUST ordenarse según la prioridad de la US1, con orden estable dentro de cada
  prioridad.
- **FR-002**: `search_nearby` MUST usar como referencia el primer resultado tras ese orden.
- **FR-003**: `autocomplete` MUST aplicar el mismo orden que los topónimos. *(Asunción: el
  autocompletado se usa para elegir un lugar; ver Assumptions.)*
- **FR-004**: Todo método público de búsqueda MUST devolver como mucho `size` resultados del ICGC
  (o `default_size` si `size` es `None` o `<= 0`), recortando después de ordenar; las búsquedas por
  coordenadas y rectángulo MUST conservar siempre su entrada propia («Coordenada»/«Rectangle»),
  además de esos `size`. `find` no vuelve a recortar lo que le devuelve cada búsqueda.
- **FR-005**: La clasificación de textos con coma MUST seguir la regla de la US3; los textos sin
  coma decimal MUST clasificarse igual que en la feature 002.
- **FR-006**: `find_reverse_response` MUST rellenar `time_ms` también cuando responde desde caché.
- **FR-007**: `find_sync` y `find_response_sync` MUST aceptar `size`; `find_batch_sync` y
  `find_reverse_batch_sync` MUST aceptar `ignore_errors`, con los mismos valores por defecto que las
  versiones asíncronas. Solo parámetros nuevos opcionales con palabra clave.
- **FR-008**: La caché de `find` MUST guardar los resultados ya recortados, de modo que una llamada
  desde caché devuelve lo mismo que la original.
- **FR-009**: `is_rectangle(resultados)` MUST devolver `True` si y solo si los resultados contienen
  la entrada de rectángulo que añade la búsqueda por rectángulo; `get_rectangle` MUST devolver los
  límites de esa entrada.
- **FR-010**: Tras `close()`, una instancia de `GeoFinder` MUST poder volver a buscar; `close()` MUST
  ser idempotente.
- **FR-011**: Los métodos públicos que aceptan `layers` (todos hacen búsqueda inversa:
  `find_reverse`, `find_reverse_response`, `search_nearby`, `find_point_coordinate_icgc`) MUST
  traducir `topo1`/`topo2` a `tops`, sin duplicados; las demás capas se envían sin cambios. La regla
  de traducción vive en un único punto que también conoce el sentido contrario (`tops` →
  `topo1,topo2` para la búsqueda directa), para cuando un método directo acepte `layers`.
- **FR-012**: La deduplicación de resultados de una búsqueda por coordenadas MUST usar una clave
  formada por datos que el ICGC sí envía (capa, nombre, tipo y coordenadas redondeadas).
- **FR-013**: La documentación MUST indicar que una búsqueda sin texto devuelve lista vacía sin
  consultar el servicio (B12), que `size` es un máximo y cómo se ordenan los topónimos.
- **FR-014**: Todo cambio de resultados visible para el usuario MUST aparecer en la sección de
  migración del CHANGELOG de la 3.0.0 (constitución II).
- **FR-015**: Cada corrección MUST empezar con un test que falla y usar respuestas reales del ICGC
  (`tests/fixtures/icgc/`) donde el fallo dependa de la forma de la respuesta (constitución III).
- **FR-016**: Ninguna firma pública existente MUST perder parámetros; los nuevos son opcionales y
  van al final.

### Key Entities

- **Prioridad de resultado**: posición de un resultado del ICGC según su capa (y, si se elige, su
  tipo) en la ordenación de topónimos.
- **Entrada propia**: el resultado sintético que la librería añade a una búsqueda por coordenadas
  («Coordenada») o por rectángulo («Rectangle»).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para las 10 capitales de comarca más pobladas (Barcelona, Terrassa, Sabadell,
  Mataró, Reus, Girona, Tarragona, Lleida, Manresa, Granollers), el primer resultado de
  `find(nombre)` es el municipio en el 100 % de los casos (con respuestas reales del ICGC
  capturadas).
- **SC-002**: En el 100 % de los métodos públicos de búsqueda, el número de resultados del ICGC
  devueltos es ≤ `size`.
- **SC-003**: Las coordenadas con coma decimal de la tabla de prueba se clasifican como coordenadas
  en el 100 % de los casos, y los textos de la tabla de la feature 002 sin coma decimal conservan su
  tipo en el 100 %.
- **SC-004**: Las incoherencias B1–B5, B10 y B11 tienen cada una un test que fallaba antes y pasa
  después.
- **SC-005**: Los tests de contrato contra el ICGC real siguen pasando.

## Assumptions

- La versión de destino es la 3.0.0: cambiar el orden y el número de resultados es aceptable si se
  documenta en la sección de migración del CHANGELOG.
- `autocomplete` sigue el mismo orden que los topónimos, porque se usa para elegir un lugar.
- Las búsquedas de dirección (`find_address`) y punto kilométrico (`find_road`) ya piden una sola
  capa: solo se recortan, no se reordenan. La búsqueda inversa mantiene el orden por distancia del
  ICGC y solo se recorta.
- Para SC-001 se capturan respuestas reales nuevas con el script existente
  (`scripts/capture_icgc_fixtures.py`).
- Fuera de alcance: B7 (regex de direcciones), quitar el MCP del paquete, cambiar la caché por
  otra estrategia.
