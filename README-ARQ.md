# GeoFinder ICGC Architecture

> **Technical documentation of the internal operation of the GeoFinder project**  
> Describes the current `develop` branch; the version is `geofinder.__version__`.

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Layered Architecture](#-layered-architecture)
- [Main Components](#-main-components)
- [Data Flow](#-data-flow)
- [Call Mapping](#-mapeo-de-llamadas)
- [ICGC Endpoints](#-icgc-endpoints)
- [Full Flow Examples](#-full-flow-examples)

---

## 🎯 Overview

1. **Presentation Layer** - Public API (async + sync wrappers)
2. **Business Logic Layer** - GeoFinder (async, parsing, detection, transformations)
3. **Cache Layer** - AsyncLRUCache (in-memory, LRU + TTL)
4. **Communication Layer** - PeliasClient (httpx.AsyncClient, retries, errors)

> **Data Models**: Inter-layer communication is performed using **Pydantic** (`GeoResult`, `GeoResponse`), ensuring integrity and strong typing.

> **Dual API**: The core is async for maximum performance, but offers sync wrappers (`find_sync()`, etc.) for simple scripts.

> **No server**: since 3.0.0 the package is the library only. The MCP server lives in a separate
> repository built on `mcp-secure-core` and uses this library through its public API.

---

## 🏗️ Layered Architecture

```
┌───────────────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                             │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              Public Python API (geofinder.py)               │  │
│  │  🔄 ASYNC (native)              🔁 SYNC (wrappers)           │  │
│  │  - await find()                 - find_sync()               │  │
│  │  - await find_reverse()         - find_reverse_sync()       │  │
│  │  - await autocomplete()         - autocomplete_sync()       │  │
│  │  - await search_nearby()                                    │  │
│  │  - parse_query() (sync, CPU)                                │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 CAPA DE LÓGICA DE NEGOCIO (ASYNC)                 │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              GeoFinder (geofinder.py) 🔄 ASYNC              │  │
│  │                                                             │  │
│  │  Lógica principal y orquestación                            │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              │
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 CAPA DE CACHÉ (ASYNC)                             │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │              AsyncLRUCache (utils/cache.py)                 │  │
│  │                                                             │  │
│  │  - Almacenamiento en memoria (LRU)                          │  │
│  │  - Expiración por tiempo (TTL)                              │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              │
                              ↓
┌───────────────────────────────────────────────────────────────────┐
│                 CAPA DE COMUNICACIÓN HTTP (ASYNC)                 │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │         PeliasClient (pelias.py) 🔄 httpx.AsyncClient       │  │
│  └──────────────────────────┬──────────────────────────────────┘  │
└─────────────────────────────┼─────────────────────────────────────┘
                              ↓
              ┌───────────────────────────┐
              │   Servidor ICGC           │
              │   Pelias API              │
              │                           │
              │   Pelias API              │
              │                           │
              │  /geocodificador/cerca    │
              │  /geocodificador/invers   │
              │  /geocodificador/...      │
              └───────────────────────────┘
```

---

## 🔧 Componentes Principales

### 1. `pelias.py` - Cliente HTTP Async

**Responsabilidad:** Comunicación asíncrona con el servidor Pelias del ICGC.

#### Clases:

- **`PeliasClient`** - Cliente async principal (httpx.AsyncClient)
- **`PeliasError`** - Excepción base
- **`PeliasConnectionError`** - Error de conexión
- **`PeliasTimeoutError`** - Error de timeout

#### Métodos Async:

| Método | Descripción | Endpoint |
|--------|-------------|----------|
| `async geocode(query, **params)` | Búsqueda general (texto → coordenadas) | `/geocodificador/cerca` |
| `async reverse(lat, lon, **params)` | Geocodificación inversa (coords → lugar) | `/geocodificador/invers` |
| `async autocomplete(query, **params)` | Sugerencias de autocompletado | `/geocodificador/autocompletar` |
| `async call(endpoint, **params)` | Ejecuta petición HTTP genérica | Variable |
| `last_sent()` | Retorna última URL ejecutada (debug) | - |
| `async close()` | Cierra cliente httpx | - |

#### Características Técnicas:

- **Cliente HTTP:** `httpx.AsyncClient` por defecto (no bloquea el event loop), detrás de un
  transporte inyectable (`transport=`)
- **Reintentos:** `max_retries=3` por defecto, con backoff exponencial; se reintentan timeouts,
  errores de conexión y respuestas 5xx (`retry_on_5xx`); los 4xx no se reintentan
- **Timeout:** por petición configurable (default: 5 segundos) y presupuesto total opcional
  (`total_timeout`)
- **Context Manager:** Soporte para `async with`

---

### 2. `geofinder.py` - Lógica de Negocio (Async)

**Responsabilidad:** Detección de tipos de búsqueda, parsing, transformaciones y orquestación asíncrona.

#### Clase Principal: `GeoFinder`

#### Métodos Públicos Async (API Principal):

| Método | Descripción | Usa PeliasClient |
|--------|-------------|------------------|
| `async find(text, default_epsg, size)` | Búsqueda inteligente con detección automática | ✅ Sí |
| `async find_reverse(x, y, epsg, layers, size)` | Geocodificación inversa | ✅ Sí |
| `async autocomplete(text, size)` | Autocompletado | ✅ Sí |
| `async find_response(text, epsg, size)`| Igual que find pero con metadatos | ✅ Sí |

#### Wrappers Sync (para scripts simples):

| Método | Descripción | Implementación |
|--------|-------------|----------------|
| `find_sync(text, epsg)` | Versión síncrona de find() | `asyncio.run(find())` |
| `find_reverse_sync(x, y, ...)` | Versión síncrona de find_reverse() | `asyncio.run(find_reverse())` |
| `autocomplete_sync(text, size)` | Versión síncrona de autocomplete() | `asyncio.run(autocomplete())` |

#### Métodos Internos de Parsing (Sync - CPU puro):

| Método | Descripción | Formato Detectado |
|--------|-------------|-------------------|
| `_parse_point(text)` | Detecta coordenadas de punto | `"X Y"`, `"X Y EPSG:código"` |
| `_parse_rectangle(text)` | Detecta rectángulo | `"X1 Y1 X2 Y2"`, `"X1 Y1 X2 Y2 EPSG:código"` |
| `_parse_road(text)` | Detecta carretera + km | `"C-32 km 10"`, `"AP7 km 150"` |
| `_parse_address(text)` | Detecta dirección | `"Barcelona, Diagonal 100"` |

#### Métodos Internos de Búsqueda (Async):

| Método | Descripción | Llama a PeliasClient |
|--------|-------------|----------------------|
| `async _find_placename(text)` | Busca topónimos | `await geocode(text)` |
| `async _find_address(municipality, street_type, street, number)` | Busca direcciones | `await geocode(query, layers="address")` |
| `async _find_road(road, km)` | Busca puntos kilométricos | `await geocode(f"{road} {km}", layers="pk")` |
| `async _find_point_coordinate(x, y, epsg)` | Busca en coordenadas | `await reverse()` + lógica combinada |
| `async _find_point_coordinate_icgc(...)` | Búsqueda avanzada por coords | `await reverse(lat, lon, ...)` |
| `async _find_rectangle(west, north, east, south, epsg)` | Busca en rectángulo | Usa `await _find_point_coordinate()` |

| `get_name(results, index)` | Extrae nombre de resultado |

### 3. `utils/cache.py` - Sistema de Caché (Async)

**Responsabilidad:** Almacenamiento temporal de resultados para evitar peticiones redundantes.

#### Clase: `AsyncLRUCache`

| Método | Descripción |
|--------|-------------|
| `get(key)` | Recupera un valor si no ha expirado |
| `set(key, value)` | Guarda un valor y actualiza timestamp |
| `pop(key)` | Elimina una entrada específica |
| `clear()` | Vacía toda la caché |

#### Características:
- **LRU (Least Recently Used)**: Expulsa el elemento más antiguo cuando se llena.
- **TTL (Time To Live)**: Los elementos expiren tras N segundos (default 1h).
- **Standalone**: Sin dependencias externas.

---

### 4. `transformations.py` - Transformación de Coordenadas

**Responsabilidad:** Conversión entre sistemas de referencia (EPSG).

#### Función Principal:

```python
transform_point(x, y, from_epsg, to_epsg) -> (dest_x, dest_y)
```

**Backends soportados:**
- `pyproj` (preferido)
- `GDAL/OGR` (alternativo)

**Uso:** Convierte coordenadas entre sistemas EPSG (ej: UTM 31N ↔ WGS84).

---

## 🔄 Flujo de Datos

### Flujo Típico de una Búsqueda:

```
Usuario
    ↓
[GeoFinder] find("Barcelona, Diagonal 100", epsg=25831)
    ↓
[GeoFinder] _find_data() → Detecta tipo: DIRECCIÓN
    ↓
[GeoFinder] _parse_address() → Extrae: municipality="Barcelona", street="Diagonal", number="100"
    ↓
[GeoFinder] _find_address() → Construye query: "Carrer Diagonal 100, Barcelona"
    ↓
[PeliasClient] geocode("Carrer Diagonal 100, Barcelona", layers="address")
    ↓
[PeliasClient] call("/geocodificador/cerca", text="...", layers="address")
    ↓
[HTTP GET] https://eines.icgc.cat/geocodificador/cerca?text=Carrer+Diagonal+100,+Barcelona&layers=address
    ↓
[Servidor ICGC] Responde con GeoJSON
    ↓
[PeliasClient] Parsea JSON y retorna dict
    ↓
[GeoFinder] _parse_icgc_response() → Normaliza formato
    ↓
[GeoFinder] Retorna list[GeoResult] al usuario
```

---

## 📊 Mapeo de Llamadas

### Tabla Completa de Flujo de Llamadas:

| Método GeoFinder | Método PeliasClient | Endpoint ICGC | Parámetros Clave |
|------------------|---------------------|---------------|------------------|
| `find()` | `geocode()` / `reverse()` según el tipo detectado | `/geocodificador/cerca` o `/invers` | `text`, `layers` |
| `autocomplete()` | `autocomplete()` | `/geocodificador/autocompletar` | `text`, `size` |
| `find_reverse()` | `reverse()` | `/geocodificador/invers` | `lat`, `lon`, `layers`, `size` |
| `find_point_coordinate_icgc()` | `reverse()` | `/geocodificador/invers` | `lat`, `lon`, `boundary.circle.radius` |
| `find_address()` | `geocode()` | `/geocodificador/cerca` | `text="Carrer..."`, `layers="address"` |
| `find_road()` | `geocode()` | `/geocodificador/cerca` | `text="C-32 10"`, `layers="pk"` |
| `search_nearby()` | `geocode()` + `reverse()` | `/geocodificador/cerca` + `/geocodificador/invers` | Combinado |
| `parse_query()` | ❌ NO USA | - | Solo parsing con regex |
| `transform_point()` (transformations.py) | ❌ NO USA | - | Solo transformación local |

---

## 🌐 Endpoints del ICGC

El servidor Pelias del ICGC expone **3 endpoints principales**:

### 1. `/geocodificador/cerca` - Búsqueda General (Geocodificación)

**Método PeliasClient:** `geocode(query, **params)`

**Parámetros comunes:**
- `text` - Texto de búsqueda
- `layers` - Capas a buscar: `address`, `tops`, `pk`
- `size` - Número de resultados

**Ejemplos de uso:**
```python
# Topónimo
client.geocode("Barcelona")
# → GET /geocodificador/cerca?text=Barcelona

# Dirección
client.geocode("Carrer Diagonal 100, Barcelona", layers="address")
# → GET /geocodificador/cerca?text=Carrer+Diagonal+100,+Barcelona&layers=address

# Carretera
client.geocode("C-32 10", layers="pk")
# → GET /geocodificador/cerca?text=C-32+10&layers=pk
```

---

### 2. `/geocodificador/invers` - Geocodificación Inversa

**Método PeliasClient:** `reverse(lat, lon, **params)`

**Parámetros comunes:**
- `lat` - Latitud (WGS84)
- `lon` - Longitud (WGS84)
- `layers` - Capas a buscar
- `size` - Número de resultados
- `boundary.circle.radius` - Radio de búsqueda en km

**Ejemplos de uso:**
```python
# Básico
client.reverse(41.3851, 2.1734)
# → GET /geocodificador/invers?lat=41.3851&lon=2.1734

# Con radio y capas
client.reverse(41.3851, 2.1734, layers="address,tops", size=10, **{"boundary.circle.radius": 0.05})
# → GET /geocodificador/invers?lat=41.3851&lon=2.1734&layers=address,tops&size=10&boundary.circle.radius=0.05
```

---

### 3. `/geocodificador/autocompletar` - Autocompletado

**Método PeliasClient:** `autocomplete(query, **params)`

**Parámetros comunes:**
- `text` - Texto parcial
- `size` - Número de sugerencias

**Ejemplos de uso:**
```python
# Autocompletado básico
client.autocomplete("Barcel", size=10)
# → GET /geocodificador/autocompletar?text=Barcel&size=10
```

---

## 💡 Ejemplos de Flujo Completo

### Ejemplo 1: Búsqueda de Dirección

```python
# Usuario ejecuta
await gf.find_address("Barcelona", "Carrer", "Diagonal", "100")

# Flujo interno:

# 1. geofinder.py línea 380-382
query = "Carrer Diagonal 100, Barcelona"

# 2. geofinder.py línea 385
res_dict = self.icgc_client.geocode(query, layers="address")

# 3. pelias.py línea 95-97
params_dict = {"text": "Carrer Diagonal 100, Barcelona", "layers": "address"}
return self.call(self.search_call, **params_dict)

# 4. pelias.py línea 153-157
url = "https://eines.icgc.cat/geocodificador/cerca"
response = self.session.get(url, params=params, timeout=5)

# 5. HTTP Request
GET https://eines.icgc.cat/geocodificador/cerca?text=Carrer+Diagonal+100,+Barcelona&layers=address

# 6. Respuesta ICGC (GeoJSON)
{
  "features": [
    {
      "properties": {
        "etiqueta": "Avinguda Diagonal 100, Barcelona",
        "municipi": "Barcelona",
        "comarca": "Barcelonès",
        ...
      },
      "geometry": {
        "coordinates": [2.1734, 41.3851]
      }
    }
  ]
}

# 7. geofinder.py línea 408-445
# Parsea respuesta y normaliza formato

# 8. Resultado final
[
  {
    "nom": "Avinguda Diagonal 100, Barcelona",
    "nomTipus": "Adreça",
    "nomMunicipi": "Barcelona",
    "nomComarca": "Barcelonès",
    "x": 2.1734,
    "y": 41.3851,
    "epsg": 4326
  }
]
```

---

### Ejemplo 2: Búsqueda de Coordenadas

```python
# Usuario ejecuta
await gf.find_point_coordinate_icgc(430000, 4580000, 25831, layers="address,tops,pk", search_radius_km=0.05, size=5)

# Flujo interno:

# 1. geofinder.py línea 344
# Transforma UTM 31N → WGS84
query_x, query_y = transform_point(430000, 4580000, 25831, 4326)
# Resultado: (2.1734, 41.3851)

# 2. geofinder.py línea 355-356
extra_params = {"boundary.circle.radius": 0.05}
res_dict = self.icgc_client.reverse(41.3851, 2.1734, layers="address,tops,pk", size=5, **extra_params)

# 3. pelias.py línea 130-132
params_dict = {"lon": 2.1734, "lat": 41.3851, "layers": "address,tops,pk", "size": 5, "boundary.circle.radius": 0.05}
return self.call(self.reverse_call, **params_dict)

# 4. HTTP Request
GET https://eines.icgc.cat/geocodificador/invers?lat=41.3851&lon=2.1734&layers=address,tops,pk&size=5&boundary.circle.radius=0.05

# 5. Respuesta parseada y retornada
```

---

### Ejemplo 3: Búsqueda Inteligente (Detección Automática)

```python
# Usuario ejecuta
await gf.find("C-32 km 10")

# Flujo interno:
# 1. geofinder.py línea 120
results = self._find_data("C-32 km 10", default_epsg=25831)

# 2. geofinder.py línea 174-176
# Intenta detectar tipo
road, km = self._parse_road("C-32 km 10")
# Resultado: road="C-32", km="10"

# 3. geofinder.py línea 176
return self._find_road("C-32", "10")

# 4. geofinder.py línea 369
res_dict = self.icgc_client.geocode("C-32 10", layers="pk")

# 5. HTTP Request
GET https://eines.icgc.cat/geocodificador/cerca?text=C-32+10&layers=pk

# 6. Resultado retornado con tipo "Punt quilomètric"
```

---

## 🔑 Puntos Clave

### ✅ Separación de Responsabilidades

- **`pelias.py`** → Solo HTTP, reintentos, errores
- **`geofinder.py`** → Lógica de negocio, parsing, detección
- **`transformations.py`** → Conversión de coordenadas

### ✅ Solo 3 Endpoints Reales

Todos los métodos públicos usan solo:
- `/geocodificador/cerca` (búsqueda general)
- `/geocodificador/invers` (geocodificación inversa)
- `/geocodificador/autocompletar` (sugerencias)

### ✅ Inteligencia en la Capa de Negocio

`GeoFinder` añade:
- Detección automática de tipos de búsqueda
- Parsing de formatos complejos (coordenadas, direcciones, carreteras)
- Transformación de coordenadas entre sistemas EPSG
- Combinación de múltiples consultas
- Normalización de respuestas

### ✅ Robustez en la Capa de Comunicación

`PeliasClient` proporciona:
- Reintentos automáticos ante fallos temporales
- Manejo elegante de errores HTTP
- Reutilización de conexiones
- Timeouts configurables
- Debug con `last_sent()`

---

## 📚 Referencias

- **Código fuente:**
  - [`geofinder/pelias.py`](geofinder/pelias.py) - Cliente HTTP
  - [`geofinder/geofinder.py`](geofinder/geofinder.py) - Lógica de negocio
  - [`geofinder/transformations.py`](geofinder/transformations.py) - Transformaciones

- **Documentación:**
  - [`README.md`](README.md) - Guía de usuario
  - [`README-DEV.md`](README-DEV.md) - Desarrollo

- **Servicios externos:**
  - [ICGC Geocodificador](https://www.icgc.cat/es/Herramientas-y-visores/Herramientas/Geocodificador-ICGC)
  - [Pelias Documentation](https://github.com/pelias/documentation)

---

**Autor:** Documentación generada para el proyecto GeoFinder ICGC  
**Licencia:** GPL-2.0-or-later
