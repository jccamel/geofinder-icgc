# GeoFinder ICGC Architecture

> **Technical documentation of how GeoFinder works internally**
> Describes the current `develop` branch; the version is `geofinder.__version__`.

---

## Table of Contents

- [Overview](#overview)
- [Layered Architecture](#layered-architecture)
- [Main Components](#main-components)
- [Data Flow](#data-flow)
- [Call Mapping](#call-mapping)
- [ICGC Endpoints](#icgc-endpoints)
- [Full Flow Examples](#full-flow-examples)
- [Key Points](#key-points)
- [References](#references)

---

## Overview

1. **Presentation Layer** - Public API (async + sync wrappers)
2. **Business Logic Layer** - GeoFinder (query classification, ranking, transformations)
3. **Cache Layer** - AsyncLRUCache (in-memory, LRU + TTL)
4. **Communication Layer** - PeliasClient (injectable HTTP transport, retries, errors)

> **Data models**: layers exchange **Pydantic** models (`GeoResult`, `GeoResponse` and the
> query models of `parse_query`), which keeps the data validated and typed.

> **Dual API**: the core is async; sync wrappers (`find_sync()`, etc.) are provided for simple
> scripts.

> **No server**: since 3.0.0 the package is the library only. The MCP server lives in a separate
> repository built on `mcp-secure-core` and uses this library through its public API.

---

## Layered Architecture

```
┌───────────────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                             │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              Public Python API (geofinder.py)               │  │
│  │  ASYNC (native)                 SYNC (wrappers)             │  │
│  │  - await find()                 - find_sync()               │  │
│  │  - await find_reverse()         - find_reverse_sync()       │  │
│  │  - await autocomplete()         - autocomplete_sync()       │  │
│  │  - await search_nearby()                                    │  │
│  │  - parse_query() (sync, CPU)                                │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 BUSINESS LOGIC LAYER (ASYNC)                      │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │               GeoFinder (geofinder.py), ASYNC               │  │
│  │                                                             │  │
│  │  Classification (query.py), ranking, orchestration          │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              │
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 CACHE LAYER (ASYNC)                               │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              AsyncLRUCache (utils/cache.py)                 │  │
│  │                                                             │  │
│  │  - In-memory storage (LRU)                                  │  │
│  │  - Time-based expiry (TTL)                                  │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              │
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 HTTP COMMUNICATION LAYER (ASYNC)                  │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │     PeliasClient (pelias.py) + HTTPTransport (transport.py) │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              ↓
              ┌───────────────────────────┐
              │   ICGC server             │
              │   Pelias API              │
              │                           │
              │  /geocodificador/cerca    │
              │  /geocodificador/invers   │
              │  /geocodificador/...      │
              └───────────────────────────┘
```

---

## Main Components

### 1. `pelias.py` - Async HTTP client

**Responsibility:** talk to the ICGC Pelias service: build the URL, send it through the
transport, retry transient failures and turn the response into a dict or a library error.

#### Class: `PeliasClient`

| Method | Description | Endpoint |
|--------|-------------|----------|
| `async geocode(query, **params)` | General search (text → coordinates) | `/geocodificador/cerca` |
| `async reverse(lat, lon, **params)` | Reverse geocoding (coordinates → place) | `/geocodificador/invers` |
| `async autocomplete(query, **params)` | Autocomplete suggestions | `/geocodificador/autocompletar` |
| `async call(endpoint, **params)` | Generic request | Any |
| `last_sent()` | Last URL sent (debugging) | - |
| `async close()` | Closes the httpx client it created (never an injected one) | - |

#### Technical details

- **Transport:** `HTTPTransport` protocol (`async get(url, *, timeout) -> TransportResponse`).
  The default is `HttpxTransport` over `httpx.AsyncClient`; `transport=` injects another one
  (for example an adapter over `SafeHTTP` of `mcp-secure-core`), and `http_client=` reuses an
  existing `httpx.AsyncClient`.
- **Retries:** `max_retries=3` by default with exponential backoff (`retry_base_delay`,
  `retry_max_delay`); timeouts, connection errors and 5xx responses (`retry_on_5xx`) are
  retried; 4xx responses are not.
- **Timeouts:** per request (`timeout`, default 5 seconds) and an optional budget for the whole
  public call (`total_timeout`), shared by every request, retry and backoff.
- **Errors:** always `ServiceError` or a subclass (`ServiceTimeoutError`,
  `ServiceConnectionError`, `ServiceHTTPError`). `PeliasError`, `PeliasTimeoutError` and
  `PeliasConnectionError` are legacy aliases of those classes.
- **Validation:** a response without `features` is a `ServiceError`.
- **Context manager:** `async with PeliasClient(...)`.

---

### 2. `geofinder.py` - Business logic (async)

**Responsibility:** classify the search text, call the right search, rank and trim the
results, transform coordinates and cache.

#### Class: `GeoFinder`

Public async methods:

| Method | Description |
|--------|-------------|
| `find(text, default_epsg, size)` | Search with automatic classification (`parse_query`) |
| `find_response(text, default_epsg, size)` | Same as `find`, as a `GeoResponse` with metadata |
| `find_reverse(x, y, epsg, layers, size)` | Reverse geocoding |
| `find_reverse_response(...)` | Same, as a `GeoResponse` |
| `autocomplete(text, size)` | Suggestions, ranked like place names |
| `find_placename(text, size)` | Place name search, ranked (municipality first) |
| `find_address(municipality, street_type, street, number, size)` | Address search; without `street_type`, "Carrer" is added unless `street` already starts with a type |
| `find_road(road, km, size)` | Road kilometre point |
| `find_point_coordinate_icgc(x, y, epsg, layers, search_radius_km, size)` | Reverse search with a radius |
| `search_nearby(place_name, radius_km, layers, max_results)` | Places around a named place |
| `find_batch(...)`, `find_reverse_batch(...)` | Several queries in parallel, bounded concurrency |

Sync wrappers: `find_sync`, `find_response_sync`, `find_reverse_sync`,
`find_reverse_response_sync`, `autocomplete_sync`, `find_batch_sync`,
`find_reverse_batch_sync`. Each one runs the async method in its own event loop
(`asyncio.run`) and raises `RuntimeError` if called from running async code.

Helpers: `parse_query`, `is_rectangle`, `get_rectangle`, `get_point`, `get_name`,
`clear_cache`, `close`.

#### Behaviour worth knowing

- `size` is a maximum (`None` or `<= 0` means `default_size`). The ICGC `size` is per layer,
  so each method trims its results; coordinate and rectangle searches add their own
  `Coordenada`/`Rectangle` entry on top.
- Place name results are ranked: municipality (`topo1` with `idTipus == 1`), other `topo1`,
  `topo2`, other layers; stable within each group.
- Results are always in WGS84 (`EPSG:4326`), whatever the input system.
- `distanciaKm` comes from the ICGC, not from a local calculation. In `search_nearby` the first
  result is the named place itself; when it was found by text it has no distance.
- `topo1`/`topo2` are sent as `tops` to the reverse endpoint, which only knows that name.

### 3. `query.py` - Query classification

`parse_query(text, default_epsg)` returns one of `RectangleQuery`, `CoordinateQuery`,
`RoadQuery`, `AddressQuery` or `PlacenameQuery` (frozen Pydantic models with a `kind` field).
`find()` dispatches on it, so classification and search always agree.

| Detector | Detects | Examples |
|----------|---------|----------|
| `_parse_rectangle` | Rectangle | `"X1 Y1 X2 Y2"`, `"X1 Y1 X2 Y2 EPSG:4326"` |
| `_parse_point` | Point | `"X Y"`, `"EPSG:4326 X Y"`, `"430000,5 4580000,5"` |
| `_parse_road` | Road + km | `"C-32 km 10"`, `"AP7 km 150"` |
| `_parse_address` | Address | `"Barcelona, Diagonal 100"` |
| `_parse_address_extended` | Address with apostrophe, middle dot, hyphen or lettered number | `"Carrer de l'Església 1, Durro"`, `"Rambla Llibertat 1B, Girona"` |

Addresses are detected in this order:

1. `_address_with_postal_code`: if the text has exactly one Catalan postal code (it starts with 08,
   17, 25 or 43) and is still an address without it, the code goes to `AddressQuery.postal_code`.
   `find()` does not send it to the ICGC.
2. `_parse_address`, unchanged since 2.4.2, so the texts it matches keep their data.
3. `_parse_address_extended`, only when the previous one does not match. It rejects road codes
   (`"N-II 5, Girona"`), numbers that belong to the name (`"Carrer 1 d'Octubre"`) and, without a
   comma, texts that do not start with a street type (`"Turó de l'Home 1706"`).

The number is returned as the ICGC writes it: `1B` and `1 b` become `1 B`.

`_street_types.py` holds the only list of street types: the 101 used by the ICGC, their Spanish
equivalents and common abbreviations. `find_address()` and `_parse_address_extended` use it through
`starts_with_street_type()`, which ignores case and accents and compares whole words.
`scripts/evaluate_addresses.py streets` measures the result with every street in Catalonia.

With space-separated numbers a comma between digits is a decimal separator; without spaces it
separates numbers (`"1,2,3,4"` is a rectangle).

### 4. `utils/cache.py` - Cache (async)

**Responsibility:** keep recent results to avoid repeated requests.

#### Class: `AsyncLRUCache`

| Method | Description |
|--------|-------------|
| `get(key)` | Returns the value if it has not expired |
| `set(key, value)` | Stores a value and updates its timestamp |
| `pop(key)` | Removes one entry |
| `clear()` | Empties the cache |

- **LRU (Least Recently Used):** evicts the oldest entry when full (`cache_size`).
- **TTL (Time To Live):** entries expire after `cache_ttl` seconds (default 1 h).
- **Standalone:** no external dependencies. `cache_size=0` disables the cache.
- **Isolated:** `GeoFinder` stores and returns copies, so changing the results never changes the
  cache.

### 5. `transformations.py` - Coordinate transformation

```python
transform_point(x, y, from_epsg, to_epsg) -> (dest_x, dest_y)
```

**Supported backends:** GDAL/OGR, used when it is installed, or else `pyproj`. Both are optional
extras and `pyproj` is the easier one to install (recommended). Without them the library works and
only coordinate transformation fails, with a clear error.

### 6. `models/` - Result models

`GeoResult.from_icgc_feature(feature, epsg)` is the only place that reads the ICGC property names.
`GeoResponse` wraps a list of results with the query, the count, the error and the time.

| `GeoResult` field | ICGC property | Filled in for |
|-------------------|---------------|---------------|
| `nom` | `etiqueta` (or `nom`) | All |
| `layer` | `layer` | All |
| `idTipus`, `nomTipus` | `addendum.id_tipus`, `addendum.tipus`; in addresses, `1000` and `tipus_via` | All but isolated buildings |
| `nomMunicipi`, `idMunicipi` | `municipi`, `id_municipi` | Addresses and place names |
| `nomComarca`, `idComarca` | `comarca`, `id_comarca` | Addresses and place names |
| `tipusVia`, `nexeVia`, `nomVia` | `tipus_via`, `nexe_via`, `nom_via` | Addresses with a street |
| `codiViaIne` | `codi_via_ine` | Addresses with a street |
| `portal` | `portal` | Addresses with a number |
| `codiPostal`, `llogaret` | `codi_postal`, `llogaret` | Addresses |
| `distanciaKm` | `distancia` | Any layer, in searches by coordinates |

In the address parts, empty text becomes `None`, and so do codes with only zeros: the ICGC sends
postal code `0` and street code `00000` when it has no value. A distance of `0` stays `0.0`.

---

## Data Flow

### Typical search flow

```
User
    ↓
[GeoFinder] find("Barcelona, Diagonal 100", default_epsg=25831)
    ↓
[query.py] parse_query() → AddressQuery(municipality="Barcelona", street="Diagonal", number="100")
    ↓
[GeoFinder] find_address() → builds the query "Carrer Diagonal 100, Barcelona"
    ↓
[PeliasClient] geocode("Carrer Diagonal 100, Barcelona", layers="address", size=10)
    ↓
[PeliasClient] call("/geocodificador/cerca", text=..., layers="address", size=10)
    ↓
[HTTPTransport] GET https://eines.icgc.cat/geocodificador/cerca?text=Carrer+Diagonal+100%2C+Barcelona&layers=address&size=10
    ↓
[ICGC server] GeoJSON response
    ↓
[PeliasClient] parses the JSON, checks `features`, returns a dict
    ↓
[GeoFinder] _parse_icgc_response() → list[GeoResult], trimmed to size
    ↓
[GeoFinder] returns list[GeoResult] to the user (and caches it)
```

---

## Call Mapping

| GeoFinder method | PeliasClient method | ICGC endpoint | Key parameters |
|------------------|---------------------|---------------|----------------|
| `find()` | `geocode()` / `reverse()` depending on the detected kind | `/geocodificador/cerca` or `/invers` | `text`, `layers` |
| `autocomplete()` | `autocomplete()` | `/geocodificador/autocompletar` | `text`, `size` |
| `find_reverse()` | `reverse()` | `/geocodificador/invers` | `lat`, `lon`, `layers`, `size` |
| `find_point_coordinate_icgc()` | `reverse()` | `/geocodificador/invers` | `lat`, `lon`, `boundary.circle.radius` |
| `find_address()` | `geocode()` | `/geocodificador/cerca` | `text="<type> <street> <number>, <municipality>"`, `layers="address"` |
| `find_road()` | `geocode()` | `/geocodificador/cerca` | `text="C-32 10"`, `layers="pk"` |
| `search_nearby()` | `geocode()` + `reverse()` | `/geocodificador/cerca` + `/geocodificador/invers` | Combined |
| `parse_query()` | Not used | - | Local parsing only (regex) |
| `transform_point()` (transformations.py) | Not used | - | Local transformation only |

---

## ICGC Endpoints

The ICGC Pelias service exposes **3 endpoints**:

### 1. `/geocodificador/cerca` - General search (geocoding)

**PeliasClient method:** `geocode(query, **params)`

**Common parameters:**
- `text` - Search text
- `layers` - Layers: `address`, `topo1`, `topo2`, `pk` (place names are `topo1`/`topo2` here)
- `size` - Number of results **per layer**

**Examples:**
```python
# Place name
await client.geocode("Barcelona")
# → GET /geocodificador/cerca?text=Barcelona

# Address
await client.geocode("Carrer Diagonal 100, Barcelona", layers="address")
# → GET /geocodificador/cerca?text=Carrer+Diagonal+100%2C+Barcelona&layers=address

# Road
await client.geocode("C-32 10", layers="pk")
# → GET /geocodificador/cerca?text=C-32+10&layers=pk
```

---

### 2. `/geocodificador/invers` - Reverse geocoding

**PeliasClient method:** `reverse(lat, lon, **params)`

**Common parameters:**
- `lat` - Latitude (WGS84)
- `lon` - Longitude (WGS84)
- `layers` - Layers: `address`, `tops`, `pk` (place names are `tops` here)
- `size` - Number of results
- `boundary.circle.radius` - Search radius in km

**Examples:**
```python
# Basic
await client.reverse(41.3851, 2.1734)
# → GET /geocodificador/invers?lat=41.3851&lon=2.1734

# With radius and layers
await client.reverse(41.3851, 2.1734, layers="address,tops", size=10, **{"boundary.circle.radius": 0.05})
# → GET /geocodificador/invers?lat=41.3851&lon=2.1734&layers=address%2Ctops&size=10&boundary.circle.radius=0.05
```

---

### 3. `/geocodificador/autocompletar` - Autocomplete

**PeliasClient method:** `autocomplete(query, **params)`

**Common parameters:**
- `text` - Partial text
- `size` - Number of suggestions per layer

**Examples:**
```python
await client.autocomplete("Barcel", size=10)
# → GET /geocodificador/autocompletar?text=Barcel&size=10
```

---

## Full Flow Examples

### Example 1: Address search

```python
# The user runs
await gf.find_address("Barcelona", "Carrer", "Aragó", "50")

# Internal flow:
# 1. GeoFinder.find_address builds the query text
query = "Carrer Aragó 50, Barcelona"

# 2. GeoFinder asks PeliasClient for addresses
res_dict = await client.geocode(query, layers="address", size=10)

# 3. PeliasClient.geocode delegates to call() with the search endpoint
await client.call("/geocodificador/cerca", text=query, layers="address", size=10)

# 4. call() builds the URL and sends it through the transport, with retries
await transport.get(
    "https://eines.icgc.cat/geocodificador/cerca?text=Carrer+Arag%C3%B3+50%2C+Barcelona&layers=address&size=10",
    timeout=5,
)

# 5. ICGC response (GeoJSON, abridged)
{
  "features": [
    {
      "properties": {
        "layer": "address",
        "etiqueta": "Carrer d'Aragó 48-50, Barcelona",
        "tipus_via": "Carrer",
        "nexe_via": "d'",
        "nom_via": "Aragó",
        "portal": "50",
        "codi_postal": "08015",
        "codi_via_ine": "00211",
        "llogaret": "Barcelona",
        "municipi": "Barcelona",
        "comarca": "Barcelonès",
        ...
      },
      "geometry": {"coordinates": [2.15087569, 41.38149497]}
    }
  ]
}

# 6. GeoFinder turns each feature into a GeoResult and trims to size
[
  GeoResult(
    nom="Carrer d'Aragó 48-50, Barcelona",
    nomTipus="Carrer",
    nomMunicipi="Barcelona",
    nomComarca="Barcelonès",
    layer="address",
    x=2.15087569,
    y=41.38149497,
    epsg=4326,
    tipusVia="Carrer",
    nexeVia="d'",
    nomVia="Aragó",
    portal="50",
    codiPostal="08015",
    codiViaIne="00211",
    llogaret="Barcelona",
    distanciaKm=None,  # text search
    ...
  )
]
```

---

### Example 2: Coordinate search

```python
# The user runs
await gf.find_point_coordinate_icgc(430000, 4580000, 25831, layers="address,tops,pk", search_radius_km=0.05, size=5)

# Internal flow:
# 1. Transform ETRS89 UTM 31N → WGS84 for the request
query_x, query_y = transform_point(430000, 4580000, 25831, 4326)

# 2. Reverse request with radius (topo1/topo2 would be sent as tops)
res_dict = await client.reverse(query_y, query_x, layers="address,tops,pk", size=5,
                                **{"boundary.circle.radius": 0.05})

# 3. HTTP request
# GET https://eines.icgc.cat/geocodificador/invers?lat=...&lon=...&layers=address%2Ctops%2Cpk&size=5&boundary.circle.radius=0.05

# 4. The response is parsed and trimmed to size; each result has its distance in distanciaKm
```

`find("430000 4580000")` does more: it runs two reverse requests in parallel (addresses and
road points within 50 m, and place names without a radius), removes duplicates (same layer, label,
type, street number and coordinates) and adds a `Coordenada` entry for the point itself.

---

### Example 3: Automatic classification

```python
# The user runs
await gf.find("C-32 km 10")

# Internal flow:
# 1. find() classifies the text
q = parse_query("C-32 km 10")
# RoadQuery(road="C-32", km="10")

# 2. and dispatches to the road search
await gf.find_road("C-32", "10", size=10)

# 3. which asks for the pk layer
res_dict = await client.geocode("C-32 10", layers="pk", size=10)

# 4. HTTP request
# GET https://eines.icgc.cat/geocodificador/cerca?text=C-32+10&layers=pk&size=10

# 5. Results come back with type "Punt quilomètric"
```

---

## Key Points

### Separation of concerns

- **`pelias.py`** → HTTP only: URL, transport, retries, errors
- **`transport.py`** → The network boundary: protocol and default httpx implementation
- **`query.py`** → Classification of the search text
- **`geofinder.py`** → Business logic: dispatch, ranking, trimming, cache, batches
- **`transformations.py`** → Coordinate conversion

### Only 3 real endpoints

Every public method uses only:
- `/geocodificador/cerca` (general search)
- `/geocodificador/invers` (reverse geocoding)
- `/geocodificador/autocompletar` (suggestions)

### Intelligence in the business layer

`GeoFinder` adds:
- Automatic classification of the search text
- Parsing of coordinates, rectangles, addresses and roads
- Coordinate transformation between EPSG systems
- Combination of several requests (coordinates, `search_nearby`)
- Ranking, trimming and normalisation of the results

### Robustness in the communication layer

`PeliasClient` provides:
- Automatic retries for transient failures
- Library errors for every HTTP, network and format problem
- Connection reuse
- Per-request timeouts and a total time budget
- Debugging with `last_sent()`

---

## References

- **Source code:**
  - [`geofinder/pelias.py`](geofinder/pelias.py) - HTTP client
  - [`geofinder/transport.py`](geofinder/transport.py) - HTTP transport
  - [`geofinder/query.py`](geofinder/query.py) - Query classification
  - [`geofinder/geofinder.py`](geofinder/geofinder.py) - Business logic
  - [`geofinder/models/result.py`](geofinder/models/result.py) - Result model
  - [`geofinder/transformations.py`](geofinder/transformations.py) - Transformations

- **Documentation:**
  - [`README.md`](README.md) - User guide
  - [`README-DEV.md`](README-DEV.md) - Development
  - [`README-GIS.md`](README-GIS.md) - GIS glossary

- **External services:**
  - [ICGC Geocoder](https://www.icgc.cat/es/Herramientas-y-visores/Herramientas/Geocodificador-ICGC)
  - [ICGC Geocoder API reference](https://openicgc.github.io/geocodificador-doc/) (Catalan)
  - [Pelias Documentation](https://github.com/pelias/documentation)

---

**License:** GPL-2.0-or-later
