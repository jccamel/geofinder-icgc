# Quickstart: validar que el paquete no trae servidor

## 1. Calidad completa

```bash
uv sync --extra dev
uv run --no-sync ruff check . && uv run --no-sync mypy geofinder && uv run --no-sync pytest
```

Esperado: todo en verde; `tests/unit/test_packaging.py` pasa; 0 tests saltados salvo los de
integración.

## 2. Metadatos y módulos (SC-001)

```bash
uv run --no-sync pytest tests/unit/test_packaging.py -v
uv run --no-sync python -c "import geofinder.mcp_server"   # ModuleNotFoundError
uv run --no-sync python -c "import fastmcp"                # ModuleNotFoundError
```

## 3. Wheel construido

```bash
uv build --wheel -o /tmp/geofinder-dist
unzip -l /tmp/geofinder-dist/geofinder_icgc-*.whl | grep -i mcp        # sin salida
unzip -p /tmp/geofinder-dist/geofinder_icgc-*.whl '*/entry_points.txt'  # no existe
```

## 4. Búsqueda en el repositorio (SC-002)

```bash
git grep -n -i -e mcp -e fastapi -- . ':!specs' ':!.specify' ':!.claude' ':!CHANGELOG.md'
```

Esperado: solo las referencias a `mcp-secure-core`/`SafeHTTP` en `geofinder/transport.py` y
`tests/unit/test_transport_geofinder.py`, y la nota de separación en `FORK.md`/README (repositorio
aparte). `uv.lock` no aparece. En CHANGELOG, solo historial y «Migración». `.claude/` se excluye:
son skills del agente (p. ej. «GitHub MCP server»), ajenas al paquete.
