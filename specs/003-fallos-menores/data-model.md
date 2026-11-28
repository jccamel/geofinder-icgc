# Data Model: Corrección de fallos menores de la librería

Sin entidades nuevas. Reglas sobre `GeoResult` (existente):

## Prioridad de un resultado de topónimo (research R2)

| Prioridad | Condición sobre `GeoResult` |
|---|---|
| 0 | `layer == "topo1"` y `idTipus == 1` («Cap de municipi») |
| 1 | `layer == "topo1"` |
| 2 | `layer == "topo2"` |
| 3 | cualquier otra capa (`address`, `pk`, `None`) |

Orden estable: a igual prioridad, el del ICGC. Se aplica en `find_placename` y `autocomplete`
antes de recortar a `size`.

## Entrada propia

| `nomTipus` | La añade | Cuenta para `size` |
|---|---|---|
| `"Coordenada"` | búsqueda por coordenadas (`find` con punto) | no (se añade a los `size` del ICGC) |
| `"Rectangle"` | búsqueda por rectángulo | no; `is_rectangle` la busca |

## Clave de deduplicación (research R10)

`(layer, nom, nomTipus, round(x, 6), round(y, 6))`.

## Capas por endpoint (research R9)

| Endpoint | Topónimos | Traducción aplicada |
|---|---|---|
| `cerca`, `autocompletar` | `topo1`, `topo2` | `tops` → `topo1,topo2` |
| `invers` | `tops` | `topo1`/`topo2` → `tops` |
