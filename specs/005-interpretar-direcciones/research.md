# Research: Interpretación de direcciones catalanas

Datos consultados el 2026-12-26 en la API Territorial del ICGC (`noms-carrer`: 109.417 vías, 106.882
con nombre; `noms-geografics`: 299.125 registros, 210.242 nombres distintos; `municipis`: 947; muestras de
`adreces`). El geocodificador respondía HTTP 503, así que lo que depende de él queda en R8.

## R1. Alcance real del problema

Signos en los nombres de vía: apóstrofo 14.586, guion 1.160, punto volado 385, punto 323, paréntesis 127,
comillas 60. Las formas `’` y `‘` son anecdóticas en los datos (3), pero son las que escriben los
teclados de móvil y los procesadores de texto.

Medido con el código final el 2026-12-27 (`scripts/evaluate_addresses.py streets`):

| Texto (106.882 calles) | 3.1.0 | Prototipo | Código final |
|---|---|---|---|
| `<calle> 5, Girona` | 84,90 % | 99,8 % | 99,75 % |
| `Girona, <calle> 5` | 84,90 % | 99,8 % | 99,75 % |
| `<calle> 5 Girona` | 84,62 % | 99,7 % | 99,39 % |
| `<calle> 5 B, Girona` | 0 % | 99,4 % | 99,41 % |
| `<calle> 92, 17001 Girona` | 0 % | 99,7 % | 99,75 % |
| `<calle> 92 17001 Girona` | 0 % | 99,7 % | 99,39 % |

«Bien» es calle, número, municipio y código postal exactos. Lo que falta son sobre todo nombres con
comillas, paréntesis o comas, y nombres con signos acabados en cifra. Sin coma faltan además los que llevan
punto (`Carrer de Josep M. Folch 5 Girona`), que siguen como en la 3.1.0, y los que no tienen tipo de vía.

## R2. Patrón actual primero, ampliado después

- **Decision**: `parse_query` prueba `_parse_address` sin cambios; si no da calle y número, prueba un
  patrón ampliado privado.
- **Rationale**: garantiza FR-012 y FR-013 por construcción. `GeoFinder._parse_address` conserva el
  retorno de 2.4.2 y sigue sirviendo de referencia independiente en `test_query_parser.py`.
- **Alternatives considered**: ampliar los patrones existentes (más corto, pero cambia datos de textos que
  hoy funcionan, como `"Carrer Aragó 50 a Barcelona"`); un analizador por palabras (más código y
  comportamiento nuevo en todos los casos).

## R3. Tipos de vía

- **Decision**: una lista en `geofinder/_street_types.py` con los 101 tipos del ICGC (incluidos los
  araneses: Carrèr, Camin, Avenguda), sus equivalentes en castellano y abreviaturas (`av`, `avda`, `avgda`,
  `pg`, `pl`, `pça`, `pza`, `ptge`, `ctra`, `rda`, `rbla`, `trav`, `urb`, `c/`, `c.`), con punto o sin él.
  Se compara por palabra completa, sin mayúsculas ni acentos.
- **Rationale**: cubre 106.528 de las 106.882 calles; las 354 restantes tienen tipos que el ICGC deja en
  blanco («Cantó», «Sender»). Ignorar acentos admite «Cami Ral» o «Placa Major».
- La «C» suelta no es tipo: hay calles llamadas «A», «B» o «C» en polígonos.
- **Ambigüedad aceptada**: 5.372 nombres empiezan por una palabra que también es tipo («Carrer del Pont»,
  «Carrer Raval de Puigverd»). Si el usuario escribe «Pont 3, Girona» se enviará tal cual, sin «Carrer». La
  documentación del ICGC usa ejemplos sin tipo («nou 10,girona»), así que debería encontrarla (R8).
- Por lo mismo, un `street_type` explícito en `find_address` se respeta aunque la calle empiece por otro
  tipo («Carrer» + «Plaça del Pi»).
- **Alternatives considered**: enviar siempre el texto original (cambia también las calles sin tipo, FR-003);
  rellenar `street_type` en `parse_query` (cambia datos de textos que hoy funcionan, FR-013).

## R4. Guardas del patrón ampliado

El prototipo sin guardas convertía en direcciones textos que no lo son. Se descarta el resultado si:

| Guarda | Ejemplo que evita |
|---|---|
| La calle empieza por un código de carretera | `N-II 5, Girona` |
| La calle acaba en nexo (`de`, `del`, `d'`…) o en «núm.» | `Plaça de l'U d'Octubre de 2017, Girona` |
| La última palabra de la calle empieza por una cifra | `Carrer Aragó 50 2n 1a, Barcelona` |
| El municipio empieza por nexo | `Carrer 1 d'Octubre` |
| Sin coma y sin tipo de vía al principio | `Turó de l'Home 1706` |
| La calle acaba en «km» o «pk» (añadida al implementar) | `Carretera N-340 km 1150, Vila-seca` |
| La última palabra de la calle no tiene letras (añadida) | `Carrer Aragó 48 - 50, Barcelona` |
| El municipio no empieza por letra (añadida) | `Carrer de l'Església 1, 2n 1a, Durro` |

Una calle con tipo «Carretera» sí es válida: `Carretera N-340 15, Vila-seca` (unas 230 vías se llaman como una carretera).

Regresiones medidas con el código final: 0 de 210.229 topónimos y 8 de 284.292 pares «topónimo,
municipio» (p. ej. `Estació d'esquí de Vallter 2000, Setcases`). También 19 calles sin portal cuyo nombre
acaba en número (`Carrer de l'Any 1828`) o en portal con letra (`Pont 32B`). Se aceptan: son indistinguibles de una dirección, y la 3.1.0 ya
se comporta así con los nombres sin signos.

El prototipo cumple todas las filas de [contracts/address-parser.md](contracts/address-parser.md), salvo
las de llamadas directas a `find_address`, que no cubre. Era desechable; las cifras de arriba son del código
final. Ninguna dirección de la 3.1.0 cambia de datos (FR-013) entre esos topónimos, pares y calles.

Con textos muy largos no hay retroceso exponencial. El peor caso medido, 5.000 espacios seguidos, tarda
0,2 s, como el patrón actual (0,17 s); se evita juntando los espacios antes de aplicar el patrón ampliado.

## R5. Portal con letra

- **Decision**: número, rango opcional y **una** letra, junta o separada por un espacio; se normaliza a
  «1 B». Separada, solo cuenta ante coma o final de texto.
- **Rationale**: 156.062 direcciones llevan complemento. En una muestra de 5.000, «B» y «A» son los más
  frecuentes, con diferencia. La etiqueta del ICGC es «1 B».
- **Fuera**: «bis» (121 de 5.000 en la muestra) y combinaciones como «6C».

## R6. Código postal

- **Decision**: antes de analizar, si hay exactamente un número de cinco cifras que empiece por 08, 17, 25 o
  43, se quita y se analiza el resto. Si es una dirección, se devuelve con `postal_code`; si no, se analiza
  el texto original.
- **Rationale**: una sola regla cubre todas las posiciones de la US4, con comas o sin ellas, y
  `"Carrer Major 08015"` no cambia porque sin el número no queda portal.
- **Alternatives considered**: un patrón por posición (más casos y mismos resultados). Enviarlo al ICGC: su
  documentación solo describe «calle portal, municipio».

## R7. Cómo se comprueba

- **Decision**: en CI, la tabla del contrato y una fixture pequeña (todos los tipos y unas 200 calles con
  signos). La medición completa (SC-006) y las 50 direcciones reales (SC-004) van en un script manual.
- **Rationale**: los tests unitarios no usan red (constitución III) y 100.000 calles no aportan más que la
  muestra en cada ejecución. La fixture debe citar su origen, como las demás capturas del ICGC.

## R8. Pendiente del servicio real

No bloquea el desarrollo, pero sí la publicación (SC-004):

1. Que sin «Carrer» delante no se pierdan resultados, en especial con los nombres ambiguos de R3.
2. Si «1 B» encuentra el portal mejor o peor que «1B».
3. Si anteponer «Carrer» a una calle sin tipo ayuda o estorba (decidiría otra spec).
