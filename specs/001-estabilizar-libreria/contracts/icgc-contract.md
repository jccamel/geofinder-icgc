# Contrato: casos de los tests de contrato del ICGC

Cada caso se llama con `PeliasClient` por defecto (`https://eines.icgc.cat`, endpoints
`/geocodificador/...`) y se valida contra el esquema de [data-model.md](../data-model.md). Las
fixtures de `tests/fixtures/icgc/` se capturan con estos mismos casos.

| Caso | Método del cliente | Parámetros | Debe haber | Capas a validar |
|---|---|---|---|---|
| `toponimo` | `geocode` | `text="Barcelona"`, `size=5` | ≥1 feature `topo1` | todas las devueltas |
| `toponimo_capas` | `geocode` | `text="Montserrat"`, `layers="topo1,topo2"`, `size=2` | ≥1 feature | `topo1`, `topo2` |
| `direccion` | `geocode` | `text="Carrer Aragó 50, Barcelona"`, `layers="address"`, `size=2` | ≥1 `address` | `address` |
| `punto_km` | `geocode` | `text="C-32 10"`, `layers="pk"`, `size=1` | ≥1 `pk` | `pk` |
| `inversa_direccion` | `reverse` | `lat=41.3851`, `lon=2.1734`, `layers="address,pk"`, `size=2`, `boundary.circle.radius=0.05` | ≥1 `address` | `address`, `pk` |
| `inversa_toponimo` | `reverse` | `lat=41.6`, `lon=1.8`, `layers="tops"`, `size=2` | ≥1 `tops` | `tops` |
| `autocompletado` | `autocomplete` | `text="Barcel"`, `size=2` | ≥1 feature | todas las devueltas |

Observaciones que se fijan (comportamiento actual, ver `MEJORAS.md` B8–B12):

| Caso | Aserción |
|---|---|
| `capas_cerca` | `geocode(text="Barcelona", layers="tops")` devuelve features. Cambio del servicio detectado el 2026-12-15: antes devolvía 0 (en `cerca` los topónimos eran solo `topo1`/`topo2`) |
| `size_por_capa` | `geocode(text="Barcelona", size=1)` devuelve como mucho 1 feature por capa |

Errores: conexión, timeout o HTTP 5xx → `ICGC_NO_DISPONIBLE: …`; HTTP 4xx → `CONTRATO: <endpoint> <caso>: HTTP <código>`;
campo ausente o de otro tipo → `CONTRATO: <endpoint> <caso> [<capa>]: <campo> …`.

No se fija: orden de los resultados, número exacto de resultados, valores concretos (nombres,
coordenadas exactas).

Ejecución: `uv run pytest --integration -m contract`. Calendario: workflow `contract.yml`, semanal y
bajo demanda.
