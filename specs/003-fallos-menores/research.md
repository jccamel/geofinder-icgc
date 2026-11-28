# Research: Corrección de fallos menores de la librería

Decisiones de diseño para `spec.md`. No quedan incógnitas abiertas.

## R1. Cómo ordena hoy el ICGC (base de B9 y B8)

Comprobado el 2026-11-28 con `cerca?text=<municipio>&size=10` para 14 municipios (Barcelona,
Girona, Lleida, Tarragona, Manresa, Reus, Figueres, Vic, Igualada, Olot, Sabadell, Terrassa,
Mataró, Granollers): la respuesta trae 30 features, 10 por capa y en bloques: `address` (0–9),
`topo1` (10–19), `topo2` (20–29). En los 14 casos el municipio es el primer `topo1` (posición 10)
con `addendum.id_tipus == 1` («Cap de municipi»). Otros `topo1` también llevan `id_tipus == 1`
(«Artesa de Lleida», «Vic de Sòç»), siempre detrás del exacto.

Consecuencia: con `size=10`, `find("Barcelona")` hoy devuelve las 10 direcciones y ningún
topónimo; ordenar y luego recortar a `size` deja el municipio en primer lugar.

## R2. Orden de topónimos (Q1 = B)

- **Decision**: función privada `_rank_placenames(results)` con `sorted(..., key=prioridad)`
  (estable) y prioridad: 0 si `layer == "topo1"` e `idTipus == 1`; 1 si `layer == "topo1"`; 2 si
  `layer == "topo2"`; 3 en otro caso. Se aplica en `find_placename` y `autocomplete`, antes de
  recortar.
- **Rationale**: `idTipus` ya se rellena desde `addendum.id_tipus` (`GeoResult.from_icgc_feature`)
  y es más estable que comparar el texto «Cap de municipi». `sorted` es estable, así que dentro de
  cada grupo se conserva el orden del ICGC (US1 escenario 4).
- **Alternatives considered**: comparar `nomTipus` con texto (frágil ante cambios de literal);
  puntuar por coincidencia exacta del nombre (heurística nueva, fuera de lo decidido).

## R3. Recorte a `size` (B8)

- **Decision**: recortar en los métodos públicos que llaman al ICGC: `find_placename`,
  `autocomplete`, `find_road`, `find_address` y `find_point_coordinate_icgc` (de la que dependen
  `find_reverse`, `find_reverse_response` y la búsqueda por coordenadas). `search_nearby` recorta a
  `max_results` el resultado final (referencia incluida). `_find_point_coordinate` ya reparte
  `size` entre sus dos peticiones; cada una se recorta, y la entrada «Coordenada» o «Rectangle» se
  añade aparte (spec US2 escenario 4).
- **Rationale**: el recorte va donde está la respuesta del ICGC, y después del orden de R2.
  `find()` deja de recortar (hoy hace `results[:final_size]`, que se lleva la entrada
  «Coordenada»/«Rectangle» en cuanto el ICGC devuelve `size` resultados, y rompe B4 con el servicio
  real): cada búsqueda ya devuelve su recorte y `find` guarda en caché y devuelve eso.
  `size <= 0` o `None` → `default_size` en todos los métodos (un helper privado `_size(size)`).
- **Alternatives considered**: pedir `size / nº de capas` al ICGC (no sabemos cuántas capas
  responderán y perdería candidatos para ordenar).

## R4. Coma decimal (Q2 = A, con matiz)

- **Problema de la regla literal**: aplicada a cualquier texto, `"430000,4580000"` y
  `"2.17,41.38"` (sin espacios) serían un único número y dejarían de ser coordenadas, cuando hoy
  funcionan. No es lo que se quería arreglar.
- **Decision**: antes de los detectores de punto y rectángulo, una normalización privada
  `_decimal_commas(text)`: se quita el `EPSG:nnnn` y, **si lo que queda tiene espacios entre
  números**, cada coma entre dos dígitos (`(?<=\d),(?=\d)`) se convierte en punto. Sin espacios
  entre números no se toca nada. Los detectores y sus expresiones no cambian.
- **Resultado**: `"430000,5 4580000,5"` → punto (430000.5, 4580000.5); `"2,1734 41,3851
  EPSG:4326"` → punto; `"430000,5 4580000"` → punto; `"1.0, 42.0, 2.0, 41.0"` → rectángulo
  (las comas van seguidas de espacio); `"430000,4580000"`, `"2.17,41.38"`, `"1,2,3,4"`,
  `"2,17,41,38 EPSG:4326"` → igual que en 002. La carretera (`"C32, 10.5"`) y las direcciones no
  pasan por esta normalización.
- **Rationale**: respeta la decisión del usuario en el caso para el que se tomó (números separados
  por espacios) y no cambia ningún otro texto.
- **Alternatives considered**: regla literal (rompe los casos sin espacios); reescribir las
  expresiones regulares (más riesgo para el mismo resultado).

## R5. Caché y metadatos (B1, B3)

- **Decision**: `find` guarda en caché exactamente la lista que devuelve (ya recortada por cada
  búsqueda, R3, con su entrada propia); `find_reverse_response` mide el tiempo también en el acierto
  de caché y lo pone en `time_ms`.
- **Rationale**: FR-006 y FR-008; la clave de caché no cambia.

## R6. Firmas síncronas (B2)

- **Decision**: `find_sync(..., *, size=None)`, `find_response_sync(..., *, size=None)`,
  `find_batch_sync(..., *, ignore_errors=False)`, `find_reverse_batch_sync(..., *,
  ignore_errors=False)`. Parámetros solo con palabra clave, al final; se añaden a
  `ALLOWED_ADDITIONS` de la guarda de API.

## R7. `is_rectangle` / `get_rectangle` (B4)

- **Decision**: `is_rectangle(results)` = `any(r.nomTipus == "Rectangle" and r.west is not None
  for r in results)`. `get_rectangle` devuelve los límites de esa entrada; si no la hay, conserva el
  comportamiento actual (`results[0]`).
- **Rationale**: «Rectangle» es el `nomTipus` que solo pone `_find_rectangle` en su entrada propia.

## R8. `close()` (B5)

- **Decision**: `close()` delega en `_reset_client()` (cierra y pone `_icgc_client = None` bajo el
  lock). La siguiente búsqueda crea un cliente nuevo con la misma configuración. Idempotente.
- **Note**: con `http_client=` o `transport=`, el cliente o transporte inyectado tampoco se cierra
  ahora (`PeliasClient.close()` ya lo respeta), así que reutilizar es seguro.

## R9. Nombres de capa (B10)

- **Decision**: `find_point_coordinate_icgc` (la única puerta de `GeoFinder` a la búsqueda inversa)
  traduce `topo1`/`topo2` → `tops` (sin duplicar). Ningún método público de `GeoFinder` envía
  `layers` a la búsqueda directa salvo `find_road` (`pk`) y `find_address` (`address`), que no
  llevan topónimos; la traducción en sentido contrario (`tops` → `topo1,topo2`) vive en el mismo
  helper privado `_layers_for(endpoint, layers)` y solo se prueba en su test unitario (no hay método
  público que la use hoy).
  `PeliasClient` (cliente genérico de Pelias) no traduce.

## R10. Deduplicación (B11)

- **Decision**: clave `(layer, nom, nomTipus, round(x, 6), round(y, 6))`; se elimina la rama por
  `id`, que el ICGC nunca envía (comprobado en las capturas de `tests/fixtures/icgc/`).

## R11. Pruebas con datos reales (SC-001, FR-015)

- **Decision**: `scripts/capture_icgc_fixtures.py` gana un segundo conjunto, `MUNICIPIS`, con las 10
  capitales de comarca más pobladas de la tabla de R1 (Barcelona, Terrassa, Sabadell, Mataró, Reus, Girona,
  Tarragona, Lleida, Manresa, Granollers), capturados con `size=10` y recortados a 2 features por
  capa en `tests/fixtures/icgc/municipis/<nombre>.json` (opción `--only municipis`: las 7 fixtures
  existentes no se regeneran en esta feature, para no mover tests ajenos). Además, un test de contrato semanal (marca
  `contract`) comprueba contra el ICGC real que `find("Barcelona")[0]` es el municipio.
- **Rationale**: 2 por capa conserva el orden por bloques y el primer `topo1`, que es lo que se
  prueba; el test de contrato avisa si el ICGC cambia el orden o los tipos.

## R12. Tests existentes que cambian a propósito (constitución III)

- `tests/unit/test_query_parser.py`: la fila `"430000,5 4580000,5"` pasa de `rectangle` a
  `coordinate`, y la referencia `_kind_2_4_2` deja de aplicarse a esa fila (el comportamiento se
  cambia a propósito en esta feature). Justificar en el commit.
- Cualquier test que dependa del orden o del número de resultados devueltos por los métodos
  públicos se revisa: si el cambio es el de esta feature, se ajusta y se justifica; si no, se
  arregla el código.
