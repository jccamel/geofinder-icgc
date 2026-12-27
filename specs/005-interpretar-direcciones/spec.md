# Feature Specification: Interpretación de direcciones catalanas

**Feature Branch**: `feat/address-parsing` (directorio de spec: `005-interpretar-direcciones`)

**Created**: 2026-12-26

**Status**: Draft

**Input**: User description: "Mejorar la interpretación de direcciones en find()/parse_query para la
3.2.0: reconocer como dirección textos con apóstrofo, punto volado, guion y portal con letra;
separar el código postal del municipio; y no anteponer «Carrer» cuando el texto ya trae tipo de vía.
Compatible con la API actual (MINOR). Los filtros por municipio y comarca quedan fuera, en otra
spec."

Recoge el punto B7 de `MEJORAS.md`.

## User Scenarios & Testing *(mandatory)*

Actor: **usuario de la librería** (scripts, aplicaciones y el futuro servidor MCP) que escribe o
recibe direcciones de Cataluña tal como aparecen en un sobre, un formulario o una hoja de cálculo.

### User Story 1 - El tipo de vía que escribo es el que se busca (Priority: P1)

Quien busca «Rambla Llibertat 1, Girona» espera que se busque una rambla, y quien busca «Carrer
Aragó 50, Barcelona», que «Carrer» aparezca una sola vez.

**Why this priority**: afecta a la forma más habitual de escribir una dirección. Hoy la librería
pide al ICGC «Carrer Carrer Aragó 50, Barcelona» y «Carrer Rambla Llibertat 1, Girona»: solo
reconoce como tipo de vía las abreviaturas con punto o barra (`C/`, `Avda.`).

**Independent Test**: sin red, comprobando el texto que se envía al ICGC para una tabla de
direcciones con y sin tipo de vía.

**Acceptance Scenarios**:

1. **Given** `"Carrer Aragó 50, Barcelona"`, **When** se busca, **Then** se pide
   «Carrer Aragó 50, Barcelona».
2. **Given** `"Rambla Llibertat 1, Girona"`, **When** se busca, **Then** se pide
   «Rambla Llibertat 1, Girona».
3. **Given** `"Avda Diagonal 100, Barcelona"` (abreviatura sin punto), **When** se busca, **Then** no
   se antepone «Carrer».
4. **Given** `"Viladomat 10, Barcelona"`, que empieza como «Via» pero no lo es, **When** se busca,
   **Then** no se confunde con un tipo de vía y se pide lo mismo que hoy («Carrer Viladomat 10,
   Barcelona»).
5. **Given** una dirección sin tipo de vía (`"Barcelona, Diagonal 100"`), **When** se busca, **Then**
   se pide lo mismo que hoy («Carrer Diagonal 100, Barcelona»).
6. **Given** una búsqueda estructurada de dirección, sin texto libre, cuya calle ya incluye el tipo
   («Carrer Aragó») y sin tipo aparte, **When** se busca, **Then** tampoco se repite.

---

### User Story 2 - Las direcciones con ortografía catalana se reconocen (Priority: P1)

Quien escribe «Carrer de l'Església 1, Durro», «Avinguda Paral·lel 10, Barcelona» o «Carrer
Vila-real 3, Reus» obtiene una búsqueda de dirección, no de topónimo.

**Why this priority**: el apóstrofo, la ela geminada y el guion son ortografía corriente. Hoy esos
textos (el 15 % de las calles de Cataluña, ver research R1) se buscan como topónimos en todas las capas y los lugares se colocan por delante de las
calles, así que el primer resultado puede no ser la dirección.

**Independent Test**: tabla de textos, sin red, comprobando el tipo y los datos que devuelve
`parse_query`.

**Acceptance Scenarios**:

1. **Given** `"Carrer de l'Església 1, Durro"`, **When** se analiza, **Then** es una dirección con
   calle «Carrer de l'Església», número «1» y municipio «Durro».
2. **Given** el mismo texto con apóstrofo tipográfico (`’`), **When** se analiza, **Then** el tipo,
   el número y el municipio son los mismos.
3. **Given** `"Avinguda Paral·lel 10, Barcelona"`, **When** se analiza, **Then** es una dirección con
   número «10» y municipio «Barcelona».
4. **Given** `"Carrer Vila-real 3, Reus"`, **When** se analiza, **Then** es una dirección con calle
   «Carrer Vila-real» y número «3».
5. **Given** `"Carrer Major 10 L'Hospitalet de Llobregat"` (sin coma), **When** se analiza, **Then**
   es una dirección con municipio «L'Hospitalet de Llobregat».

---

### User Story 3 - El portal con letra forma parte del número (Priority: P2)

Quien busca «Rambla Llibertat 1 B, Girona» o «Rambla Llibertat 1B, Girona» busca el portal 1 B.

**Why this priority**: es menos frecuente que los casos anteriores, pero la librería ya devuelve
portales con letra (`portal="1 B"`, 3.1.0) y no permite buscarlos.

**Independent Test**: tabla de textos, sin red, comprobando que las distintas formas de escribir el
portal dan el mismo número.

**Acceptance Scenarios**:

1. **Given** `"Rambla Llibertat 1 B, Girona"`, `"Rambla Llibertat 1B, Girona"` y
   `"Rambla Llibertat 1b, Girona"`, **When** se analizan, **Then** las tres son direcciones con
   número «1 B», la forma en que lo escribe el ICGC.
2. **Given** `"Rambla Llibertat, 1 B, Girona"`, **When** se analiza, **Then** el resultado es el
   mismo.
3. **Given** `"Carrer Aragó 50 a Barcelona"`, donde «a» es una preposición, **When** se analiza,
   **Then** el número sigue siendo «50».

---

### User Story 4 - El código postal no se mezcla con el municipio (Priority: P2)

Quien copia una dirección postal completa, «Passeig de Gràcia 92, 08008 Barcelona», obtiene el
municipio «Barcelona» y, aparte, el código postal «08008».

**Why this priority**: es el formato de un sobre o una factura. Hoy el municipio queda como «08008
Barcelona» y, si el código va entre comas, se toma como número de portal.

**Independent Test**: tabla de textos, sin red, con el código postal en distintas posiciones.

**Acceptance Scenarios**:

1. **Given** `"Passeig de Gràcia 92, 08008 Barcelona"`, **When** se analiza, **Then** el municipio es
   «Barcelona», el número «92» y el código postal «08008».
2. **Given** `"Passeig de Gràcia 92, 08008, Barcelona"`, **When** se analiza, **Then** el resultado es
   el mismo (hoy el número es «08008»).
3. **Given** `"Passeig de Gràcia 92, Barcelona 08008"` y `"08008 Barcelona, Passeig de Gràcia 92"`,
   **When** se analizan, **Then** el resultado es el mismo.
4. **Given** `"Carrer Aragó 50, 08015"`, sin municipio, **When** se analiza, **Then** el código postal
   es «08015» y el municipio queda vacío.
5. **Given** `"Passeig de Gràcia 92 08008 Barcelona"`, sin comas, **When** se analiza, **Then** el
   resultado es el mismo que en el escenario 1.
6. **Given** una dirección sin código postal, **When** se analiza, **Then** el código postal figura
   como ausente.

### Edge Cases

Textos que hoy no son direcciones y **no deben pasar a serlo**:

- Cotas y nombres con número, sin coma ni tipo de vía: `"Turó de l'Home 1706"`, `"Vila-real 3"`.
- Carreteras escritas sin «km»: `"N-II 5"`, `"N-II 5, Girona"`, `"C-17 23, Vic"`. Un código de
  carretera no es el nombre de una calle. `"C-32 km 10"` y `"C-17, 23"` siguen siendo carreteras.
- Topónimos con guion o apóstrofo sin número: `"Pic de l'Infern, Setcases"`.
- Calle sin número: `"Carrer Major, Reus"` sigue buscándose como topónimo.
- Calles con un número en el nombre y sin portal: `"Carrer 1 d'Octubre"`, `"Plaça de l'U d'Octubre de
  2017, Girona"`.
- Planta y puerta sin separar: en `"Carrer Aragó 50 2n 1a, Barcelona"`, «1a» no es el portal.

Direcciones que deben seguir igual:

- Calle con número en el nombre: `"Carrer 11 de Setembre 5, Reus"` → número «5».
- Rangos y sin número: `"Aragó 48-50, Barcelona"`, `"Carrer Major s/n, Reus"`.
- El tipo de vía es todo el nombre: `"Rambla 10, Barcelona"` se busca como «Rambla 10, Barcelona».
- Municipio delante con apóstrofo: `"L'Hospitalet de Llobregat, Carrer Major 10"`.

Otros:

- Un número de cinco cifras solo es código postal si es de Cataluña (empieza por 08, 17, 25 o 43) y,
  al quitarlo, el resto sigue siendo una dirección con portal. En `"Carrer Major 08015"` no se separa.
- Variantes tipográficas: apóstrofos `'` y `’`; punto volado `·` y su sustituto habitual `•`.
- Mayúsculas y minúsculas: `"RAMBLA LLIBERTAT 1, GIRONA"` reconoce el tipo de vía.

## Requirements *(mandatory)*

### Functional Requirements

**Tipo de vía**

- **FR-001**: Si la calle ya empieza por un tipo de vía, la búsqueda de dirección MUST NOT anteponer
  «Carrer» por su cuenta. Vale tanto para el texto libre como para la búsqueda estructurada. Un tipo de
  vía indicado aparte por el usuario se respeta siempre: «Carrer» y «Plaça del Pi» es una calle real.
- **FR-002**: MUST reconocer los tipos de vía en catalán y castellano y sus abreviaturas habituales,
  con punto o sin él, sin distinguir mayúsculas y solo como palabra completa. La lista MUST incluir
  todos los tipos de vía que use el ICGC en sus datos y vivir en un único punto.
- **FR-003**: Si la calle no trae tipo de vía, el texto enviado MUST ser el mismo que en la 3.1.0,
  salvo el código postal (FR-011).

**Reconocimiento**

- **FR-004**: Una calle o un municipio con apóstrofo, punto volado o guion MUST reconocerse igual que
  sin ellos, incluidas las variantes tipográficas de los casos límite.
- **FR-005**: Un texto sin coma que hoy es un topónimo solo MUST pasar a ser dirección si empieza por
  un tipo de vía.
- **FR-006**: Un texto que hoy no es una dirección MUST NOT pasar a serlo si su calle es un código de
  carretera (`N-II`, `C-17`, `AP-7`), aunque lleve coma, ni en los
  casos límite en que el número es parte del nombre de la calle o de la planta.

**Número**

- **FR-007**: El número MAY llevar una letra, junta o separada, en mayúscula o minúscula. Todas las
  formas MUST dar el mismo valor, «1 B».
- **FR-008**: Una letra separada del número solo forma parte de él si después hay una coma o termina
  el texto; así no se confunde con una preposición o una conjunción.

**Código postal**

- **FR-009**: El código postal MUST separarse del municipio en las posiciones de la US4 y ofrecerse
  en un dato propio y opcional del resultado del análisis.
- **FR-010**: En esas posiciones, el código postal MUST NOT tomarse como número de portal ni como
  municipio.
- **FR-011**: El código postal MUST NOT enviarse al ICGC como parte del municipio.

**Compatibilidad**

- **FR-012**: Todo texto que hoy se clasifica como rectángulo, coordenada, carretera o topónimo MUST
  conservar su tipo, salvo los que esta spec declara direcciones.
- **FR-013**: Todo texto que hoy se clasifica como dirección MUST conservar sus datos, salvo
  los que estaban mal repartidos por contener el código postal (US4). En particular, «Carrer Aragó 50»
  sigue dando la calle «Carrer Aragó», sin tipo de vía aparte.
- **FR-014**: Ninguna firma pública MUST perder ni cambiar parámetros o datos; los nuevos son
  opcionales.
- **FR-015**: `find` y `parse_query` MUST seguir clasificando igual.
- **FR-016**: Los cambios de resultados visibles MUST figurar en el `CHANGELOG`, y los formatos de
  dirección admitidos, en la documentación.
- **FR-017**: Cada caso MUST empezar con un test que falla (constitución III).

### Key Entities

- **Dirección interpretada**: municipio, tipo de vía, calle, número y, como dato nuevo, código postal.
- **Tipo de vía**: palabra o abreviatura con la que empieza el nombre completo de una calle
  («Carrer», «Rambla», «Avda»).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100 % de una tabla de al menos 40 direcciones, con todos los ejemplos de esta spec,
  se interpreta con el tipo y los datos esperados.
- **SC-002**: El 100 % de los textos de la tabla de las features 002 y 003 y de los que «no deben
  pasar a ser dirección» conserva su clasificación.
- **SC-003**: En ninguna búsqueda de la tabla la librería añade por su cuenta un tipo de vía a una calle
  que ya lo trae.
- **SC-004**: Con el servicio real y 50 direcciones existentes tomadas de los datos del ICGC (al menos
  10 con apóstrofo, 10 con guion o ela geminada, 10 con letra en el portal y 10 con código postal), el
  primer resultado es la calle y el municipio buscados en al menos el 95 % de los casos, y en ningún
  grupo peor que con la 3.1.0.
- **SC-005**: Los tests de contrato con el ICGC siguen pasando.
- **SC-006**: Sobre todas las calles con nombre de Cataluña, escritas como «calle número, municipio»,
  al menos el 99 % se interpreta con la calle, el número y el municipio correctos (3.1.0: 84,9 %), y
  ningún topónimo sin municipio pasa a ser dirección.

## Assumptions

- La versión de destino es la 3.2.0 y se construye sobre la 3.1.0 (pull request #4).
- La 3.1.0 trata como topónimo o interpreta mal estas direcciones, así que mejorar sus resultados es
  una funcionalidad compatible (MINOR), no un cambio incompatible.
- «Carrer» se mantiene por defecto cuando no hay tipo de vía, por compatibilidad. La documentación del
  ICGC usa ejemplos sin tipo («nou 10,girona»), así que quizá sobre; se mide con SC-004 y, si procede,
  se cambia en otra spec.
- El ICGC espera «calle portal, municipio» según su documentación; por eso no se le envía el código
  postal. No se ha podido comprobar cómo responde si lo recibe.
- La forma «1 B» es la que usa el ICGC en sus etiquetas. Falta comprobar que también es la mejor para
  buscar.
- El desarrollo y SC-001 a SC-003 no necesitan red. SC-006 usa los nombres de calles y topónimos de la
  API Territorial del ICGC, que es otro servicio. SC-004 y SC-005 dependen de que vuelva el
  geocodificador, que respondía HTTP 503 el 2026-12-26, y son condición para publicar.

### Fuera de alcance

- Filtros por municipio y comarca (B14): otra spec.
- Planta y puerta (`"Carrer Aragó 50, 2n 1a, Barcelona"`), sufijos como «bis» y «núm.».
- Números romanos, corrección ortográfica y búsqueda aproximada de nombres.
- Usar el código postal para filtrar u ordenar resultados.
- Respaldo con la API Territorial.
