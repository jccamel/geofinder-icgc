# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),

## [Unreleased]

### Added
- `GeoResult` keeps the address parts returned by the ICGC: `tipusVia`, `nexeVia`, `nomVia`,
  `portal`, `codiPostal`, `codiViaIne` and `llogaret` (population centre). They are `None` when the
  result is not an address or the ICGC has no value (empty text, or a code with only zeros).
  Isolated buildings are addresses without a street.
- `GeoResult.distanciaKm`: distance in kilometres to the searched point, for addresses, toponyms and
  road points. Filled in by reverse searches, `find` with coordinates or a rectangle (distance to
  its centre) and `search_nearby` (distance to the named place); `None` in the other searches.

- `AddressQuery.postal_code`: `parse_query` returns the postal code apart from the municipality
  (`"Passeig de Gràcia 92, 08008 Barcelona"`), or `None` if the text has none. Before, the
  municipality was «08008 Barcelona» or the code was taken as the street number.

### Changed
- `find` and `parse_query` treat as addresses these texts, which were searched as toponyms:
  - streets or municipalities with apostrophe, middle dot or hyphen: `"Carrer de l'Església 1, Durro"`,
    `"Avinguda Paral·lel 10, Barcelona"`, `"Carrer Vila-real 3, Reus"`. Without a comma, only if the
    text starts with a street type;
  - street numbers with a letter: `"Rambla Llibertat 1B, Girona"`, `1 B` and `1b` give the number `1 B`,
    as the ICGC writes it.

  With every named street in Catalonia written as `"<street> 5, Girona"`, 99.75 % are now read
  correctly (84.90 % before). Texts already read as addresses keep their data, except for the
  postal code. `"Estació d'esquí de Vallter 2000, Setcases"` and a few other places whose name ends in
  a number are now addresses; search them without the municipality or with `find_placename`.
- The text sent to the ICGC no longer starts with "Carrer" when the street already has its type:
  `"Rambla Llibertat 1, Girona"` was sent as "Carrer Rambla Llibertat 1, Girona". It also applies to
  `find_address` without `street_type`. The postal code is not sent.

### Fixed
- `find` with coordinates or a rectangle and `search_nearby` returned only one of the street numbers
  that share label and point (the ICGC sends "Carrer de la Canuda 28-32" as numbers 32 and 30).
  `portal` now counts when detecting duplicates.
- Changing a returned result, or its list, changed the cached one, so the next equal search
  returned the modified data. The cache now stores and returns copies.
- The package ships `py.typed`, so type checkers use its annotations.
- `README-ARQ.md`: GDAL, not `pyproj`, is the backend used when both are installed.
- `COOKBOOK.md`: the address validator filled `street` with the street type instead of its name; it
  now returns the street, number and postal code. The nearby search recipe uses `distanciaKm`
  instead of a fixed `0.0`. The persistent cache recipes keep every field and return `GeoResult`
  objects also on a cache hit. The validator, pandas, nearby and search format recipes called
  async methods without waiting for them.

### Documentation
- Address parts and distance described in `README.md`, `README-ARQ.md` (table of `GeoResult` fields
  and ICGC properties) and `README-GIS.md` (glossary).

## [3.0.0] - 2026-11-28

### Migration
Search results change in 3.0.0. Each row has a test.

| Before (2.4.2) | Now | How to adapt |
|---|---|---|
| `find("Barcelona")` with `size=10` returned 10 addresses («Carretera de Barcelona», …) and `search_nearby` used the first one | Toponyms are ranked: municipality, other `topo1`, `topo2`, other layers; `find("Barcelona")[0]` is the city | To get a street, search it as an address (`"Carrer X 10, Municipi"`) or use `find_address` |
| `autocomplete` kept the ICGC order | Same ranking as toponyms | — |
| `autocomplete`, `find_placename`, `find_road`, `find_address`, `find_reverse` could return up to 3×`size` (the ICGC `size` is per layer) | At most `size` ICGC results (plus the `Coordenada`/`Rectangle` entry where it applies); `search_nearby` at most `max_results` | Ask for a larger `size` if you need more |
| `"430000,5 4580000,5"` → rectangle (430000, 5, 4580000, 5) | Point (430000.5, 4580000.5), also `"2,5 41,5 EPSG:4326"` and `"1,2 3,4"`. The comma is read as a decimal point only when numbers are space-separated, the text has no `.` and no comma has more digits after it than before; otherwise it separates numbers as in 2.4.2 (`"430000,4580000 431000,4581000"` and `"2.1,41.3 2.2,41.4"` stay rectangles) | Write decimals with `.` to avoid any ambiguity |
| `is_rectangle(find("x1 y1 x2 y2"))` → `False`; `find` trimmed to `size` and could drop the `Rectangle`/`Coordenada` entry | `True`; the own entry is always kept (up to `size` ICGC results + 1) | Code expecting exactly `size` items for coordinate or rectangle searches gets one more |
| `find(text, size=0)` → `[]`; `search_nearby(..., max_results=0)` → `[]` | `size <= 0` → `default_size` in every method, also `max_results` in `search_nearby` | To skip a search, don't call it |
| Searching after `close()` failed | Works (a new client is created) | — |
| `find_reverse(..., layers="topo1")` → no results | Translated to `tops` | — |
| `find_reverse_response` from cache had `time_ms=None` | Time of the cache hit | — |
| `pip install geofinder-icgc[mcp]` installed `fastmcp` | The `mcp` extra no longer exists (installers warn and install the library only) | Pin `geofinder-icgc<3` until the new MCP server (separate repository on `mcp-secure-core`) is released |
| The `geofinder-icgc` command started the MCP server | The command no longer exists | Pin `geofinder-icgc<3` until the new MCP server (separate repository on `mcp-secure-core`) is released |
| `geofinder.mcp_server` (`python -m geofinder.mcp_server`, `fastmcp run geofinder/mcp_server.py:mcp`) | The module no longer exists (`ModuleNotFoundError`) | Pin `geofinder-icgc<3` until the new MCP server (separate repository on `mcp-secure-core`) is released |

### Removed
- The bundled MCP server (`geofinder.mcp_server`, the `geofinder-icgc` command and the `mcp`
  extra): the package is now the library only. The MCP server moves to a separate repository
  built on `mcp-secure-core`, which uses this library as a dependency.

### Fixed
- `find_batch` passed `use_cache` into the `size` slot of `find_response`: every batch query
  returned a single result and `use_cache=False` was ignored.
- `*_sync` methods inside a running event loop now raise a clear `RuntimeError` (use `await`)
  instead of a confusing `asyncio.run()` error; without a loop they no longer use the deprecated
  `asyncio.get_event_loop()` and work on successive calls, also after a network failure. This
  does not hold with an injected `http_client=` or `transport=` bound to one event loop: use the
  async API in that case.
- `PeliasClient` recovers what 2.4.2 lost by accident: full type annotations, the `timeout=`
  argument (as in 2.4.0) and the `ServiceError` raised for responses without `features`.
- `geofinder.utils.logging` (and therefore the MCP server) failed to import on Python 3.10
  (`datetime.UTC`).
- `find()` caches exactly the list it returns. Duplicate results of a coordinate search are
  detected by layer, name, type and coordinates (the ICGC sends no `id`); results with the same
  name in different layers are both kept.
- A coordinate or rectangle search returned up to `size` results from each of its two requests
  (addresses and toponyms); now at most `size` in total, plus the own entry.
- `find_batch` and `find_reverse_batch` without `ignore_errors` cancel the pending queries when
  one fails, instead of leaving them running in the background.
- `get_rectangle([])` returns `(None, None, None, None, None)` instead of raising `IndexError`.
- A `ServiceHTTPError` without `status_code` raised by a transport is propagated as is, instead
  of becoming "Error HTTP 0".
- With `total_timeout`, a timer that fires slightly early (clock resolution, about 15 ms on
  Windows) could end the call with a bare `TimeoutError`; it is always `ServiceTimeoutError`.

### Added
- CI on push and pull request to `develop` and `master`: ruff, mypy and pytest on Python 3.10,
  3.11 and 3.12. Publishing to PyPI now requires those checks and a tag equal to `__version__`.
- Weekly contract tests against the ICGC service (`.github/workflows/contract.yml`) and real
  response fixtures captured with `scripts/capture_icgc_fixtures.py`.
- Injectable HTTP transport: `HTTPTransport` protocol (GET to a full URL returning
  `TransportResponse(status_code, text, url)`), default `HttpxTransport`, and `transport=` in
  `PeliasClient` and `GeoFinder`. Retries, status handling, JSON parsing and `features`
  validation behave the same with any transport. Passing `http_client=` and `transport=`
  together raises `ConfigurationError`.
- `total_timeout=` in `PeliasClient` and `GeoFinder`: a time budget for each public call, all its
  requests (serial or parallel), retries and backoff included; it ends with
  `ServiceTimeoutError`. Nested calls never extend it; batches keep the results obtained in time.
- Public query parser: `parse_query(text, default_epsg)` and `GeoFinder.parse_query`, returning
  `RectangleQuery`, `CoordinateQuery`, `RoadQuery`, `AddressQuery` or `PlacenameQuery`.
  `find()` now dispatches on it, so classification and search always agree.
- `find_sync` and `find_response_sync` accept `size=`; `find_batch_sync` and
  `find_reverse_batch_sync` accept `ignore_errors=` (keyword-only), like their async versions.

### Changed
- Tests without the `integration` marker can no longer reach the network; 36 offline tests in
  `tests/integration/` that were skipped by mistake now run by default.
- ruff targets Python 3.10, the minimum supported version.
- The `dev` and `docs` extras are now dependency groups (`[dependency-groups]`, PEP 735) and are
  no longer published as extras: use `uv sync` (`dev` is installed by default),
  `uv sync --group docs`, or `pip install -e . --group dev` with pip >= 25.1.
- `PeliasClient.client` is annotated `httpx.AsyncClient | None`: it is `None` only when a
  custom `transport=` is injected; otherwise it is the httpx client in use, as before.
- After a failed request, `PeliasClient.last_sent()` returns the URL actually sent, query
  included (2.4.2 returned the base URL without parameters). After a success it is unchanged.
- The `__cause__` of the final errors raised by `PeliasClient` is now the library exception
  reported by the transport (whose own cause is the httpx exception) instead of the httpx
  exception itself. Types, messages and `details` are unchanged.
- The bundled MCP tool `parse_search_query` uses `parse_query` instead of private methods. A
  text with an empty street, such as `", 10, Barcelona"`, is now reported as `placename`, which
  is how `find()` already searched it.

## [2.4.2] - 2026-02-17

### Changed
- Default ICGC URL is the root domain `https://eines.icgc.cat`, with the endpoints
  `/geocodificador/cerca`, `/geocodificador/invers` and `/geocodificador/autocompletar`.

### Known issues
- This release accidentally reverted `PeliasClient` to an older version: it lost its type
  annotations, the `timeout=` argument and the validation of the `features` key. Fixed in
  [Unreleased].

## [2.4.0] - 2026-01-12

### Added
- **Strict Static Typing**: Full type annotations across the entire codebase
  - Complete mypy strict mode compliance (0 errors)
  - Type hints in all public APIs, models, and utilities
  - Pydantic plugin enabled for enhanced model validation
- **Structured JSON Logging**: New logging utility for better observability
  - `StructuredJSONFormatter` with robust serialization
  - Context variable support for `correlation_id` (distributed tracing)
  - Dynamic detection of LogRecord reserved fields
  - Configurable via `GEOFINDER_LOG_FORMAT` environment variable
- **Enhanced MCP Server Tests**: Validation and error handling tests for all tools

### Changed
- **mypy Configuration**: Enabled strict settings in `pyproject.toml`
  - `disallow_untyped_defs`, `disallow_incomplete_defs`
  - `strict_optional`, `no_implicit_optional`
  - `warn_return_any`, `warn_unreachable`

### Fixed
- Pydantic v2.11 deprecation warning in models
- Type inference issues in cache return values
- Redundant casts and type annotations for cleaner code

## [2.3.0] - 2025-12-25

### Added
- **Extensive Documentation**: DIY persistent cache implementation guide
  - SQLite synchronous implementation with full example
  - SQLite asynchronous implementation with aiosqlite
  - Redis distributed cache implementation
  - Comparison table of cache solutions
  - Best practices guide for cache implementation
- **Project Roadmap**: MEJORAS.MD now tracked in git with prioritized improvements
  - High priority: Test coverage 70%+, E2E tests for MCP server
  - Medium priority: Strict static typing, structured JSON logging
  - Low priority: GIS glossary, deployment examples, benchmarks

### Changed
- **COOKBOOK.md**: Added 300+ lines of persistent cache documentation
  - When to use persistent cache vs in-memory
  - 3 complete reference implementations
  - Usage examples and best practices
- **MEJORAS.MD**: Updated with refined priorities (standalone philosophy preserved)
  - Removed internal persistent cache feature to maintain simplicity
  - Focus on code quality improvements (tests, typing)
  - Clear roadmap with Q1-Q3 2026 milestones

### Documentation
- Enhanced cache section with decision matrix for cache solutions
- Added architectural considerations for production deployments
- Improved examples for FastAPI integration with shared connection pools

## [2.2.0] - 2024-12-20

### Added
- **Dependency Injection**: Support for external `httpx.AsyncClient` injection
  - Allows sharing connection pools across multiple GeoFinder instances
  - Automatic ownership tracking (only closes clients it creates)
  - Ideal for high-performance web applications (FastAPI, etc.)
- **Custom Exception Hierarchy**: New `GeoFinderError` base class with specific subclasses
  - `ConfigurationError`: Configuration issues
  - `ParsingError`: Input parsing errors
  - `CoordinateError`: Coordinate validation errors
  - `ServiceError`: External service errors (with subclasses for connection, timeout, HTTP)
  - Backward-compatible aliases for legacy exceptions
- **Improved Address Parsing**: Enhanced parser supporting natural formats
  - Supports addresses without commas: "Gran Via 123 Barcelona"
  - Handles "s/n" (sin número) for unnumbered addresses
- **Response Metadata**: Added `time_ms` field to track request latency
- **Size Parameter Propagation**: `size` parameter now works across all methods

### Changed
- **Pydantic v2 Migration**: All models now use Pydantic v2 for validation
  - `GeoResult` and `GeoResponse` with strict validation
  - Dual access: by attribute (`r.nom`) and by key (`r['nom']`)
- **Enhanced Retry Strategy**: Exponential backoff with jitter
  - Configurable retry parameters
  - Smart retry logic (5xx errors, timeouts, connection issues)
- **MCP Server Improvements**: Added parameter validation and better error handling

### Fixed
- Coordinate validation edge cases
- SSL verification warnings
- Cache key robustness in concurrent scenarios

## [2.0.0] - 2024-12-16

### Changed
- **Full Async Migration**: Migrated entire codebase to asynchronous architecture
  - Replaced `requests` with `httpx` for async HTTP
  - All core methods now async by default
  - Added sync wrappers (`_sync` methods) for backward compatibility

### Added
- **Batch Processing**: New utilities for processing multiple queries
  - `find_batch()` and `find_reverse_batch()` with concurrency control
  - Automatic semaphore-based rate limiting
- **Thread-Safe Client Initialization**: Lazy loading with `asyncio.Lock`
- **Smart Caching**: LRU cache with TTL support
  - Configurable size and expiration
  - Async-safe implementation

### Removed
- Synchronous `requests` library dependency

## [1.4.0] - 2024-12-01

### Added
- Basic geocoding functionality for Catalonia
- Integration with ICGC Pelias service
- Support for multiple search types:
  - Place names and toponyms
  - Addresses
  - Coordinates (multiple EPSG systems)
  - Road kilometer points
- Reverse geocoding
- Autocomplete suggestions
- MCP server for AI integration
- Coordinate transformation support (optional with pyproj/GDAL)

---

[Unreleased]: https://github.com/jccamel/geofinder-icgc/compare/v3.0.0...HEAD
[3.0.0]: https://github.com/jccamel/geofinder-icgc/compare/v2.4.2...v3.0.0
[2.4.2]: https://github.com/jccamel/geofinder-icgc/compare/v2.4.0...v2.4.2
[2.4.0]: https://github.com/jccamel/geofinder-icgc/compare/v2.3.0...v2.4.0
[2.3.0]: https://github.com/jccamel/geofinder-icgc/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/jccamel/geofinder-icgc/compare/v2.0.0...v2.2.0
[2.0.0]: https://github.com/jccamel/geofinder-icgc/compare/v1.4.0...v2.0.0
[1.4.0]: https://github.com/jccamel/geofinder-icgc/releases/tag/v1.4.0
