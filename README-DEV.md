# Development Guide - GeoFinder

## Initial Setup with uv

### 1. Install the project in development mode

```bash
# Editable install plus the `dev` dependency group (pytest, ruff, mypy, pyproj)
uv sync

# Also the documentation tools (`docs` group)
uv sync --group docs

# With pip >= 25.1 instead of uv
pip install -e . --group dev
```

Development and documentation tools are [dependency groups](https://peps.python.org/pep-0735/)
(`[dependency-groups]` in `pyproject.toml`), not extras: they are not published with the package.

### 2. Verify installation

```bash
# Verify that pytest is installed
uv run pytest --version

# Verify that ruff is installed
uv run ruff --version

# Verify that mypy is installed
uv run mypy --version
```

## Development Commands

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
uv run --python 3.10 --isolated pytest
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

## Dependency Management

### Adding a dependency

```bash
# Production dependency (edit pyproject.toml manually)
# Then sync:
uv pip install -e .

# Development dependency (goes to the `dev` group)
uv add --group dev <package>
```

### Update dependencies

```bash
# Update all dependencies
uv lock --upgrade && uv sync
```

### View installed dependencies

```bash
uv pip list
```

## Test Structure

```
tests/
├── conftest.py          # Shared fixtures, pelias_mock, network block, --integration
├── unit/                # Offline unit tests
├── integration/         # Offline tests of retries, concurrency, DI (test_batch.py uses the network)
├── functional/          # Install/migration checks; test_integration_icgc.py uses the network
├── contract/            # ICGC contract: cases.py, schema.py, tests against the real service
└── fixtures/
    ├── icgc/            # Real ICGC responses (scripts/capture_icgc_fixtures.py)
    └── public_api_2.4.2.json  # Public API reference for tests/unit/test_public_api.py
```

## Development Workflow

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

## IDE Configuration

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

## Async and Sync APIs

### Check compatibility

```bash
# The existing tests must keep passing
uv run pytest

# Library usage (sync API) must work
python -c "from geofinder import GeoFinder; gf = GeoFinder(); print(gf.find_sync('Barcelona')[:1])"

# Library usage (async API)
python -c "import asyncio; from geofinder import GeoFinder; gf = GeoFinder(); print(asyncio.run(gf.find('Barcelona'))[:1])"
```

### Dual API: async vs sync

```python
# Async API (recommended for batch processing)
import asyncio
from geofinder import GeoFinder

async def batch_geocode():
    gf = GeoFinder()
    # Run several queries in parallel
    results = await asyncio.gather(
        gf.find("Barcelona"),
        gf.find("Girona"),
        gf.find("Lleida")
    )
    await gf.close()
    return results

# Sync API (for simple scripts)
from geofinder import GeoFinder
gf = GeoFinder()
results = gf.find_sync("Barcelona")  # uses asyncio.run() internally
```

## SSL handling

`PeliasClient`, and therefore `GeoFinder`, accept `verify_ssl=False` to disable TLS certificate
verification (it is enabled by default).

How it works:
- The value is passed as `verify` to the `httpx.AsyncClient` that the client creates.
- When verification is disabled, a warning is logged on the `geofinder.pelias` logger.
- With an injected `http_client=` or `transport=`, `verify_ssl` is ignored (with a logged
  warning): TLS is whatever the injected client or transport does.

## Resources

- [uv Documentation](https://github.com/astral-sh/uv)
- [Ruff Documentation](https://docs.astral.sh/ruff/)
- [pytest Documentation](https://docs.pytest.org/)
- [mypy Documentation](https://mypy.readthedocs.io/)
