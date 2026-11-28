# Contract: parser público de consultas

`parse_query(text, default_epsg=25831) -> ParsedQuery` (modelo en [../data-model.md](../data-model.md)).

## Tabla de ejemplos (fuente de SC-004)

Se usa en `tests/unit/test_query_parser.py` para tres comprobaciones por fila: el `kind` esperado,
que `find()` invoca el método de búsqueda correspondiente, y que coincide con lo que decidían los
`_parse_*` en el orden de 2.4.2.

| Texto | `kind` | Datos clave |
|---|---|---|
| `430000 4580000 EPSG:25831` | coordinate | x=430000, y=4580000, epsg=25831, explícito |
| `2.1734 41.3851 EPSG:4326` | coordinate | epsg=4326 |
| `EPSG:4326 2.1 41.3` | coordinate | EPSG delante |
| `430000 4580000` | coordinate | epsg=default, no explícito |
| `430000,5 4580000,5` | rectangle | en 2.4.2 la coma separa números: west=430000, north=5, east=4580000, south=5 (hallazgo en MEJORAS) |
| `200 100 EPSG:4326` | placename | WGS84 fuera de rango |
| `1.0 42.0 2.0 41.0` | rectangle | west=1, north=42, east=2, south=41 |
| `1.0 42.0 2.0 41.0 EPSG:4326` | rectangle | epsg=4326 |
| `C-32 km 10` | road | road=C-32, km=10 |
| `C32, 10.5` | road | km=10.5 |
| `AP7 km 150` | road | road=AP-7 |
| `Barcelona, Diagonal 100` | address | municipality=Barcelona, street=Diagonal, number=100 |
| `C/ Aragó 50, Barcelona` | address | street_type=`C/` |
| `Gran Via 123` | address | sin municipio |
| `Passeig de Gràcia s/n, Barcelona` | address | number=s/n |
| `Balmes, 123, Barcelona` | address | formato calle, número, municipio |
| `, 10, Barcelona` | placename | calle vacía |
| `Montserrat` | placename | text=Montserrat |
| `Sant Cugat del Vallès` | placename | |
| `   ` | placename | texto en blanco |

Las filas finales se ajustan al comportamiento real de los `_parse_*` de 2.4.2 al escribir el test:
la referencia es lo que hace hoy el código, no esta tabla (FR-016).

## Errores

- `text` no `str` → `ParsingError` (mismo mensaje y `details` que `find()`).
- Nunca lanza para un `str`.
