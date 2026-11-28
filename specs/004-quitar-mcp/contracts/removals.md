# Contract: lo que desaparece en 3.0.0 (sección «Migración»)

| ID | Antes (2.4.2) | Después (3.0.0) | Cómo adaptarse |
|---|---|---|---|
| D1 | `pip install geofinder-icgc[mcp]` instalaba `fastmcp` | El extra no existe (el instalador avisa e instala solo la librería) | Fijar `geofinder-icgc<3` hasta que se publique el servidor MCP nuevo (repositorio aparte sobre `mcp-secure-core`) |
| D1 | Comando `geofinder-icgc` arrancaba el servidor MCP | No existe | Igual que la fila anterior |
| D2 | Módulo `geofinder.mcp_server` (`python -m geofinder.mcp_server`, `fastmcp run geofinder/mcp_server.py:mcp`) | No existe (`ModuleNotFoundError`) | Igual que la fila anterior |

## Sin cambios

- `geofinder.__all__` y toda la API pública de la librería.
- `geofinder.utils.logging`.
