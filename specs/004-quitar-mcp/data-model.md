# Data Model: Quitar el servidor MCP del paquete

Sin entidades de datos. Los metadatos del paquete tras la feature:

| Campo | Después |
|---|---|
| `Provides-Extra` | `gdal`, `pyproj`, `all`, `dev`, `docs` |
| `Requires-Dist` | sin `fastmcp` ni `fastapi` en ningún extra |
| Entry points | ninguno |
| `Keywords` | `geocoding, catalonia, icgc, gis, coordinates, pelias, reverse-geocoding, async` |
| Classifiers | los actuales sin `Framework :: FastAPI` |
| Módulos | `geofinder` y subpaquetes, sin `geofinder.mcp_server` |
