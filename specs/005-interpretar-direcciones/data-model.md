# Data Model: Interpretación de direcciones catalanas

## `AddressQuery` (público, `geofinder/query.py`)

| Campo | Tipo | Cambio | Regla |
|---|---|---|---|
| `kind` | `"address"` | No | |
| `municipality` | `str \| None` | No | Nunca contiene el código postal; `""` si no hay |
| `street_type` | `str \| None` | No | Solo abreviaturas con punto o barra, como hoy (`C/`, `Avda.`) |
| `street` | `str` | No | Tal como la escribió el usuario, con su tipo de vía si lo lleva |
| `number` | `str` | Nuevos valores | «1 B» para `1B`, `1 B` y `1b` |
| `postal_code` | `str \| None` | **Nuevo**, `None` por defecto | Cinco cifras; empieza por 08, 17, 25 o 43 |

Sigue siendo inmutable. Código que construya `AddressQuery` sin `postal_code` funciona igual.
`model_dump()` incluye una clave más.

## Tipos de vía (privado, `geofinder/_street_types.py`)

- `STREET_TYPES: frozenset[str]`: tipos y abreviaturas, en minúscula y sin acentos.
- `starts_with_street_type(street: str) -> bool`: palabra completa al principio, con punto opcional.

Invariante: todo tipo de vía de `tests/fixtures/icgc/carrers.json` está en `STREET_TYPES`.

## Flujo

```text
texto
  → rectángulo → coordenada → carretera        (sin cambios)
  → separar código postal (si el resto es dirección)
  → patrón actual → patrón ampliado con guardas
  → AddressQuery o PlacenameQuery

AddressQuery → find_address
  tipo explícito            → "<tipo> <calle> <número>, <municipio>"
  la calle trae tipo        → "<calle> <número>, <municipio>"
  la calle no trae tipo     → "Carrer <calle> <número>, <municipio>"   (como hoy)
```

`find` no pasa `postal_code` a `find_address`: es un dato para quien usa `parse_query`.
