# Quickstart: validar transporte inyectable y parser público

## Requisitos

```bash
uv sync --extra dev
```

## 1. Calidad completa (gate de la constitución IV)

```bash
uv run --no-sync ruff check .
uv run --no-sync mypy geofinder
uv run --no-sync pytest
```

Esperado: todo en verde; los 232 tests previos siguen pasando (SC-006).

## 2. Transporte inyectado sin red (US1, SC-001, SC-002)

```bash
uv run --no-sync pytest tests/unit/test_transport.py tests/unit/test_transport_geofinder.py -v
```

Esperado: `find`, `find_response`, `find_reverse`, `autocomplete`, `search_nearby`, lotes y `*_sync`
funcionan con un transporte de prueba y la red bloqueada; el adaptador tipo SafeHTTP tiene ≤ 30
líneas; el transporte no se cierra.

## 3. Errores, reintentos y presupuesto (US2, SC-003)

```bash
uv run --no-sync pytest tests/unit/test_transport_retries.py tests/unit/test_budget.py -v
```

Esperado: tabla de research R5 verificada fila a fila; con `total_timeout=0.3` y fallos transitorios
continuos la llamada dura ≤ 0,8 s y lanza `ServiceTimeoutError`, también en `search_nearby` y en
lotes (estos conservan los resultados ya obtenidos).

## 4. Parser público (US3, SC-004, SC-005)

```bash
uv run --no-sync pytest tests/unit/test_query_parser.py tests/mcp_server -v
grep -n "_parse_" geofinder/mcp_server.py   # sin resultados
```

## 5. Compatibilidad (US4)

```bash
uv run --no-sync pytest tests/unit/test_public_api.py tests/integration/test_dependency_injection.py -v
```

Esperado: solo adiciones en la API; `http_client=` igual que en 2.4.2; `http_client` + `transport`
→ `ConfigurationError`.

## 6. Contra el ICGC real (opcional)

```bash
uv run --no-sync pytest --integration -m contract -v --no-cov
```

Esperado: los 9 tests de contrato pasan con el transporte por defecto (FR-012).

## 7. Uso desde código

```python
from geofinder import GeoFinder, parse_query

q = parse_query("C-32 km 10")
assert q.kind == "road" and q.road == "C-32"

gf = GeoFinder(transport=mi_transporte, total_timeout=8, max_retries=1)
results = gf.find_sync("Barcelona")
```
