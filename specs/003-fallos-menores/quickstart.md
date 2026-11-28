# Quickstart: validar la corrección de fallos menores

## Requisitos

```bash
uv sync --extra dev
```

## 1. Calidad completa

```bash
uv run --no-sync ruff check . && uv run --no-sync mypy geofinder && uv run --no-sync pytest
```

Esperado: todo en verde (los 370 tests previos, con los ajustes justificados de research R12).

## 2. Orden y recorte con datos reales (US1, US2, SC-001, SC-002)

```bash
uv run --no-sync pytest tests/unit/test_ranking.py tests/unit/test_size_limit.py -v
```

Esperado: para los 10 municipios de `tests/fixtures/icgc/municipis/`, `find(nombre)[0]` es el
municipio; ningún método público devuelve más de `size` resultados del ICGC.

## 3. Coma decimal (US3, SC-003)

```bash
uv run --no-sync pytest tests/unit/test_query_parser.py -v
```

Esperado: `"430000,5 4580000,5"` es coordenada; el resto de la tabla de 002 sin cambios.

## 4. Coherencia de la API (US4, SC-004)

```bash
uv run --no-sync pytest tests/unit/test_api_consistency.py tests/unit/test_public_api.py -v
```

## 5. Contra el ICGC real

```bash
uv run --no-sync pytest --integration -m contract -v --no-cov
```

Esperado: los 9 tests de contrato previos y el nuevo («Barcelona» primero) pasan.

```python
from geofinder import GeoFinder
gf = GeoFinder()
r = gf.find_sync("Barcelona")
assert r[0].nom == "Barcelona" and r[0].nomTipus == "Cap de municipi"
assert len(gf.autocomplete_sync("Barc", size=5)) <= 5
```
