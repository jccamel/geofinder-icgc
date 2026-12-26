# Quickstart: validar la interpretación de direcciones

Casos esperados en [contracts/address-parser.md](contracts/address-parser.md).

## 1. Calidad completa

```bash
uv sync
uv run --no-sync ruff check . && uv run --no-sync mypy geofinder && uv run --no-sync pytest --no-cov
```

Esperado: todo en verde, sin haber cambiado ninguna fila de `test_query_parser.py`.

## 2. Tablas del contrato (SC-001, SC-002, SC-003)

```bash
uv run --no-sync pytest --no-cov tests/unit/test_address_parser.py tests/unit/test_street_types.py -v
```

## 3. Todas las calles y topónimos de Cataluña (SC-006)

Usa la API Territorial del ICGC, no el geocodificador. Tarda menos de un minuto.

```bash
uv run --no-sync python scripts/evaluate_addresses.py streets
```

Esperado: `<calle> 5, <municipio>` ≥ 99 % (3.1.0: 84,9 %) y 0 topónimos sin municipio convertidos en
dirección.

## 4. Con el geocodificador disponible (SC-004, SC-005)

Condición para publicar. Comprobar antes que
`https://eines.icgc.cat/geocodificador/cerca?text=Barcelona&size=1` responde 200.

```bash
uv run --no-sync python scripts/evaluate_addresses.py live --baseline 3.1.0
uv run --no-sync pytest --integration -m contract --no-cov -v
```

Esperado: primer resultado correcto en ≥ 95 % de 50 direcciones y ningún grupo peor que la 3.1.0.

## 5. A mano

```python
from geofinder import GeoFinder, parse_query

q = parse_query("Passeig de Gràcia 92, 08008 Barcelona")
q.street, q.number, q.municipality, q.postal_code
# ('Passeig de Gràcia', '92', 'Barcelona', '08008')

GeoFinder().find_sync("Carrer de l'Església 1, Durro")[0].llogaret  # 'Durro' (requiere red)
```
