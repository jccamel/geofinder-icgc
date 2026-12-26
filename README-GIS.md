# GIS Terms Glossary

This document defines the GIS (Geographic Information Systems) terms and concepts used in
GeoFinder. It is meant for users who are new to geographic information systems.

---

## Coordinate Reference Systems

### EPSG
**European Petroleum Survey Group** - Organization that created and maintains a registry of
numerical codes for coordinate reference systems.

Each EPSG code identifies one coordinate system. For example:
- `EPSG:4326` for WGS84
- `EPSG:25831` for ETRS89 UTM 31N

**Usage in GeoFinder:**
```python
from geofinder import GeoFinder

gf = GeoFinder()

# In a search text
results = gf.find_sync("2.1734 41.3851 EPSG:4326")

# As an argument
results = gf.find_reverse_sync(2.1734, 41.3851, epsg=4326)
```

Texts without `EPSG:` use `default_epsg` (25831 unless you pass another one to `find`).

---

### WGS84 (EPSG:4326)
**World Geodetic System 1984** - Global geographic coordinate system used by GPS.

**Features:**
- Uses **latitude** and **longitude** in decimal degrees
- Latitude: `-90°` to `+90°` (South to North)
- Longitude: `-180°` to `+180°` (West to East)
- The most common system in web and mobile applications

**Example:**
```python
# Barcelona in WGS84: x is the longitude, y the latitude
lon = 2.1734
lat = 41.3851

results = gf.find_reverse_sync(lon, lat, epsg=4326)
```

**When to use WGS84:**
- GPS data
- Web APIs (Google Maps, OpenStreetMap)
- Mobile applications
- Global coordinates

---

### ETRS89 UTM 31N (EPSG:25831)
**European Terrestrial Reference System 1989 - Universal Transverse Mercator Zone 31 North**

**Features:**
- Official coordinate system in **Catalonia** and Spain
- Uses **metres** instead of degrees
- X coordinate (East): ~200,000 to ~900,000 metres
- Y coordinate (North): ~4,000,000 to ~5,000,000 metres
- More accurate for local measurements and distance calculations

**Example:**
```python
# Barcelona in ETRS89 UTM 31N
x = 431394   # East (metres)
y = 4582357  # North (metres)

results = gf.find_reverse_sync(x, y, epsg=25831)
# or as text: gf.find_sync("431394 4582357 EPSG:25831")
```

**When to use ETRS89 UTM 31N:**
- Projects in Catalonia or Spain
- Official Spanish cartography
- Accurate distance and area calculations
- Data from the Institut Cartogràfic i Geològic de Catalunya (ICGC)

---

## Geocoding Operations

### Geocoding
**Text → Coordinates**

Converts an address or place name into geographic coordinates.

**Example:**
```python
# Free text: GeoFinder detects that it is an address
results = gf.find_sync("Carrer de Balmes 1, Barcelona")
```

Structured address (`find_address` is async only):

```python
import asyncio

async def main():
    async with GeoFinder() as gf:
        results = await gf.find_address("Barcelona", "Carrer", "Balmes", "1")
        r = results[0]
        print(f"{r.nom}: {r.x}, {r.y} (EPSG:{r.epsg})")

asyncio.run(main())
```

**Use cases:**
- Locate addresses on a map
- Compute routes between addresses
- Store coordinates in a database
- Validate addresses entered by users

---

### Reverse Geocoding
**Coordinates → Text**

The inverse process: converts geographic coordinates into an address or place description.

**Example:**
```python
results = gf.find_reverse_sync(2.1734, 41.3851, epsg=4326)
r = results[0]
print(r.nom)          # nearest address, place name or road kilometre point
print(r.distanciaKm)  # distance to the point, in kilometres
```

**Use cases:**
- Show the address of the user's location
- Tag photos with a location
- Turn GPS points into readable addresses
- Geospatial data analysis

---

## Additional Terms

### Address parts
The ICGC splits each address into parts, and `GeoResult` keeps them:

| Term | Field | Example |
|------|-------|---------|
| Street type, connector and name | `tipusVia`, `nexeVia`, `nomVia` | `Carrer`, `d'`, `Aragó` |
| Street number (*portal*) | `portal` | `50`, `1 B` |
| Postal code | `codiPostal` | `08015` |
| INE street code | `codiViaIne` | `00211` |
| Population centre (*llogaret*) | `llogaret` | `Barcelona` |

- **INE street code:** the code that the Spanish statistics institute (Instituto Nacional de
  Estadística) gives to each street. It identifies the street within its municipality, so combine
  it with `idMunicipi`.
- **Llogaret:** a village, hamlet or other settlement within a municipality. In the municipality of la Vall de
  Boí, for example, Durro, Barruera and Taüll each have a Carrer de l'Església 1.
- **Isolated building:** a building outside the street network, such as a farmhouse. It is an
  address without a street: `tipusVia`, `nexeVia`, `nomVia` and `codiViaIne` are `None`.

---

### Bounding box (rectangle)
Rectangle defined by its corner coordinates.

**Format in GeoFinder:** `"west north east south"`, optionally followed by `EPSG:code`.

**Example:**
```python
results = gf.find_sync("2.0522 41.4694 2.2280 41.3201 EPSG:4326")
gf.is_rectangle(results)   # True
gf.get_rectangle(results)  # (west, north, east, south, epsg)
```

GeoFinder searches around the centre of the rectangle and adds an entry of type `Rectangle`
with its bounds.

---

### Proximity search
Finds places within a radius of a named place.

**Example:**
```python
import asyncio

async def main():
    async with GeoFinder() as gf:
        nearby = await gf.search_nearby("Sagrada Família, Barcelona", radius_km=1.0)
        for r in nearby[1:]:  # the first result is the named place
            print(f"{r.nom}: {r.distanciaKm} km")

asyncio.run(main())
```

---

### Autocomplete
Place suggestions while the user types.

**Example:**
```python
suggestions = gf.autocomplete_sync("barcel", size=5)
print([s.nom for s in suggestions])
```

---

## Conversion between Systems

GeoFinder transforms the input coordinates as needed (with `pyproj` or GDAL installed:
`pip install geofinder-icgc[pyproj]`). **Results are always returned in WGS84
(`EPSG:4326`)**, whatever the input system; each `GeoResult` carries its `epsg`.

```python
# Input in ETRS89 UTM 31N (metres)
results = gf.find_reverse_sync(431394, 4582357, epsg=25831)
results[0].epsg  # 4326
```

To convert a point yourself:

```python
from geofinder.transformations import transform_point

x, y = transform_point(431394, 4582357, 25831, 4326)
```

---

## Frequently Asked Questions

### Which coordinate system should I use?

| Situation | Recommended system |
|-----------|--------------------|
| Mobile app with GPS | WGS84 (EPSG:4326) |
| Project in Catalonia | ETRS89 UTM 31N (EPSG:25831) |
| Global web map | WGS84 (EPSG:4326) |
| Official Spanish data | ETRS89 UTM 31N (EPSG:25831) |
| Accurate distance calculations | ETRS89 UTM 31N (EPSG:25831) |

### How do I know which system my coordinates are in?

- **Values between -180 and 180:** probably WGS84 (degrees)
- **Values in the hundreds of thousands:** probably ETRS89 UTM (metres)

### Does GeoFinder convert between systems automatically?

It accepts input in any EPSG system that `pyproj` or GDAL can transform, and returns the
results in WGS84.

---

## Additional Resources

- [EPSG.io](https://epsg.io/) - EPSG code explorer
- [ICGC](https://www.icgc.cat/) - Institut Cartogràfic i Geològic de Catalunya
- [Pelias Geocoder](https://pelias.io/) - Geocoding engine behind the ICGC service

---

## Practical Examples

### Find a place by name
```python
from geofinder import GeoFinder

gf = GeoFinder()

results = gf.find_sync("Sagrada Família, Barcelona")
r = results[0]
print(f"{r.nom}: {r.y}, {r.x}")  # latitude, longitude
```

### Get the address of GPS coordinates
```python
results = gf.find_reverse_sync(2.1744, 41.4036, epsg=4326)
r = results[0]
print(f"You are at: {r.nom} ({r.distanciaKm} km away)")
```

### Find a full address
```python
results = gf.find_sync("Passeig de Gràcia 92, Barcelona")
r = results[0]
print(f"{r.nom} ({r.nomMunicipi}): {r.y}, {r.x}")
print(f"Street: {r.nomVia}, number: {r.portal}, postal code: {r.codiPostal}")
```

---

**Questions?** See the main [README.md](README.md) or the [COOKBOOK.md](COOKBOOK.md) for more
examples.
