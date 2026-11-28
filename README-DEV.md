# Development Guide - GeoFinder

## 🚀 Initial Setup with uv

### 1. Install the project in development mode

```bash
# Install the package in editable mode with development dependencies
uv pip install -e ".[dev,pyproj]"

# Or install everything (dev + pyproj + http + docs)
uv pip install -e ".[dev,pyproj,http,docs]"
```

### 2. Verify installation

```bash
# Verify that pytest is installed
uv run pytest --version

# Verify that ruff is installed
uv run ruff --version

# Verify that mypy is installed
uv run mypy --version
```

## 🛠️ Development Commands

### Testing

```bash
# Run all tests
uv run pytest

# Run tests with coverage
uv run pytest --cov

# Run tests in watch mode (requires pytest-watch)
uv run pytest-watch

# Run a specific test
uv run pytest tests/unit/test_parsing.py::test_find_with_size

# Run on another supported Python version (3.10, 3.11, 3.12)
uv run --python 3.10 --isolated --extra dev pytest
```

**Network access in tests.** Tests without the `integration` marker cannot reach the
network: an autouse fixture in `tests/conftest.py` blocks sockets and raises
`RuntimeError("Acceso a red bloqueado…")`. Use the `pelias_mock` fixture or the real-response
fixtures in `tests/fixtures/icgc/` instead.

- `pelias_mock` (in `tests/conftest.py`) replaces the `get` of every `PeliasClient`'s httpx
  client. `add_pattern_response(pattern, ...)` matches `pattern` against the URL path or any
  decoded query value (query parameters travel in the URL, not in `params=`).
- `tests/fakes.py` has `RecordingTransport`, a transport double that records every URL and
  timeout, and `icgc_fixture_handler`, which answers with the real captures in
  `tests/fixtures/icgc/` according to the endpoint and layers. Use it with
  `GeoFinder(transport=RecordingTransport(icgc_fixture_handler))`.

```bash
# Tests against the real ICGC service (skipped unless --integration is given)
uv run pytest --integration

# Only the ICGC contract tests (also run weekly by .github/workflows/contract.yml)
uv run pytest --integration -m contract -v
```

A contract failure starts with `CONTRATO:` and names the endpoint, case, layer and field;
`ICGC_NO_DISPONIBLE:` means the service could not be reached. When the service changes its
responses on purpose, update `tests/contract/schema.py` and recapture the fixtures:

```bash
uv run python scripts/capture_icgc_fixtures.py
uv run pytest tests/unit/test_fixtures_conform.py tests/unit/test_models_real_fixtures.py
```

### Linting and Formatting

```bash
# Check code with ruff
uv run ruff check .

# Automatically format code
uv run ruff format .

# Check and auto-fix issues
uv run ruff check --fix .
```

### Type Checking

```bash
# Check types with mypy
uv run mypy geofinder/
```

### Run Everything (Local CI)

```bash
# Same checks as .github/workflows/ci.yml
uv run ruff check . && uv run mypy geofinder && uv run pytest
```

## 📦 Dependency Management

### Adding a dependency

```bash
# Production dependency (edit pyproject.toml manually)
# Then sync:
uv pip install -e .

# Development dependency
# Add to [project.optional-dependencies.dev] in pyproject.toml
# Then:
uv pip install -e ".[dev]"
```

### Update dependencies

```bash
# Update all dependencies
uv pip install --upgrade -e ".[dev,pyproj]"
```

### View installed dependencies

```bash
uv pip list
```

## 🧪 Test Structure

```
tests/
├── conftest.py          # Shared fixtures, pelias_mock, network block, --integration
├── unit/                # Offline unit tests
├── integration/         # Offline tests of retries, concurrency, DI (test_batch.py uses the network)
├── functional/          # Install/migration checks; test_integration_icgc.py uses the network
├── contract/            # ICGC contract: cases.py, schema.py, tests against the real service
├── mcp_server/          # MCP server tests
└── fixtures/
    ├── icgc/            # Real ICGC responses (scripts/capture_icgc_fixtures.py)
    └── public_api_2.4.2.json  # Public API reference for tests/unit/test_public_api.py
```

## 📝 Development Workflow

1. **Create a branch**
   ```bash
   git checkout -b feature/new-functionality
   ```

2. **Make changes and verify**
   ```bash
   # Format code
   uv run ruff format .
   
   # Check linting
   uv run ruff check .
   
   # Run tests
   uv run pytest
   ```

3. **Commit and push**
   ```bash
   git add .
   git commit -m "feat: change description"
   git push origin feature/new-functionality
   ```

## 🔧 IDE Configuration

### VS Code

Create `.vscode/settings.json`:

```json
{
  "python.defaultInterpreterPath": ".venv/bin/python",
  "python.testing.pytestEnabled": true,
  "python.testing.unittestEnabled": false,
  "python.linting.enabled": true,
  "python.formatting.provider": "none",
  "[python]": {
    "editor.defaultFormatter": "charliermarsh.ruff",
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
      "source.fixAll": true,
      "source.organizeImports": true
    }
  },
  "ruff.lint.args": ["--config=pyproject.toml"],
  "mypy.runUsingActiveInterpreter": true
}
```


### PyCharm

1. Settings → Project → Python Interpreter → Select `.venv`
2. Settings → Tools → Python Integrated Tools → Testing → pytest
3. Settings → Editor → Code Style → Python → Line length: 100

## 🌐 MCP Server Development

### Installation with MCP Dependencies

```bash
# Install with full MCP support
uv pip install -e ".[mcp,dev,pyproj]"

# Verify installation
geofinder-icgc --help
```

### Server Configuration

```bash
# Copy example configuration file
cp .env.example .env

# Edit configuration if necessary
# .env contains environment variables for the server
```

### Run the Server in Development

```bash
# STDIO mode (for integration with MCP clients)
python -m geofinder.mcp_server

# HTTP mode (for testing)
python -m geofinder.mcp_server --transport http --port 8000

# Con logging detallado
python -m geofinder.mcp_server --log-level DEBUG

# Usando el CLI de FastMCP
fastmcp run geofinder/mcp_server.py:mcp --transport http --port 8000
```

### Testing del Servidor MCP

```bash
# 1. Verificar que el servidor arranca sin errores
python -m geofinder.mcp_server --help

# 2. Probar servidor HTTP
python -m geofinder.mcp_server --transport http --port 8000 &
# Verificar que responde (en otra terminal)
curl http://localhost:8000/

# 3. Probar con el cliente de FastMCP (si está disponible)
fastmcp test geofinder/mcp_server.py:mcp
```

### Estructura del Código MCP

```
geofinder/
├── __init__.py            # Exports públicos
├── geofinder.py           # 🔄 Core async + wrappers sync
├── pelias.py              # 🔄 Cliente HTTP async (httpx)
├── transformations.py     # Transformaciones (sync, CPU-bound)
└── mcp_server.py          # ⭐ Servidor MCP (herramientas async)
```

### Verificar Compatibilidad

```bash
# Las pruebas existentes deben seguir pasando
uv run pytest

# El uso como biblioteca (API sync) debe funcionar
python -c "from geofinder import GeoFinder; gf = GeoFinder(); print(gf.find_sync('Barcelona')[:1])"

# El uso como biblioteca (API async)
python -c "import asyncio; from geofinder import GeoFinder; gf = GeoFinder(); print(asyncio.run(gf.find('Barcelona'))[:1])"
```

### API Dual: Async vs Sync

```python
# API Async (recomendada para batch processing)
import asyncio
from geofinder import GeoFinder

async def batch_geocode():
    gf = GeoFinder()
    # Procesar múltiples queries en paralelo
    results = await asyncio.gather(
        gf.find("Barcelona"),
        gf.find("Girona"),
        gf.find("Lleida")
    )
    await gf.close()
    return results

# API Sync (para scripts simples)
from geofinder import GeoFinder
gf = GeoFinder()
results = gf.find_sync("Barcelona")  # Usa asyncio.run() internamente
```

## 🔐 Manejo de SSL

La clase `PeliasClient` y por extensión `GeoFinder` permiten desactivar la verificación SSL mediante el parámetro `verify_ssl=False`.

Implementación técnica:
- Se pasa el parámetro `verify` al `httpx.AsyncClient`.
- Si se desactiva, se usa `warnings.filterwarnings('ignore', category=InsecureRequestWarning)` para evitar ruido en los logs.
- **Importante**: Debido a la naturaleza del módulo `warnings` de Python, esta supresión es **global** para el proceso actual.

## 📚 Recursos

- [uv Documentation](https://github.com/astral-sh/uv)
- [Ruff Documentation](https://docs.astral.sh/ruff/)
- [pytest Documentation](https://docs.pytest.org/)
- [mypy Documentation](https://mypy.readthedocs.io/)
- [FastMCP Documentation](https://gofastmcp.com)
- [Model Context Protocol](https://modelcontextprotocol.io)
