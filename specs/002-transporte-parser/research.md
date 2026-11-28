# Research: Transporte HTTP inyectable y parser público de consultas

Decisiones de diseño para `spec.md`. No quedan incógnitas abiertas.

## R1. Forma del protocolo de transporte

- **Decision**: `typing.Protocol` (`runtime_checkable`) llamado `HTTPTransport` con un único método
  `async def get(self, url: str, *, timeout: float) -> TransportResponse`. `TransportResponse` es una
  `dataclass(frozen=True)` con `status_code: int`, `text: str`, `url: str` (URL final).
- **Rationale**: `SafeHTTP.fetch_text(url)` recibe una URL completa y devuelve texto; un protocolo
  estructural permite adaptarlo sin heredar de nada de la librería (SC-002). Un `dataclass` evita
  dependencias y no necesita validación (los datos vienen del transporte, no del usuario).
- **Alternatives considered**: clase base abstracta (obliga a heredar, peor para adaptadores de
  terceros); recibir `url` + `params` por separado (SafeHTTP no acepta params, cada adaptador
  tendría que codificar la query); devolver `dict` JSON (el transporte tendría que saber de JSON y la
  librería perdería el control del parseo, FR-005); modelo pydantic (innecesario).

## R2. Construcción de la URL

- **Decision**: la librería construye la URL con `httpx.URL(base + endpoint, params=params)` tras
  filtrar los `None`, y pasa `str(url)` al transporte.
- **Rationale**: es exactamente la codificación que hoy aplica httpx al hacer `get(url, params=...)`,
  así que el ICGC recibe lo mismo (FR-012). `SafeHTTP` vuelve a «quotear» path y query conservando
  `%`, por lo que una URL ya codificada pasa intacta. httpx ya es dependencia obligatoria.
- **Alternatives considered**: `urllib.parse.urlencode` (difiere de httpx en espacios `+` vs `%20` y
  en la lista de caracteres seguros; riesgo de cambio sutil).

## R3. Transporte por defecto y compatibilidad con `client`

- **Decision**: `HttpxTransport(client: httpx.AsyncClient)` público. Llama a
  `client.get(url, timeout=timeout)` (URL posicional) en cada petición, devuelve
  `TransportResponse(response.status_code, response.text, str(response.url))` y traduce excepciones:
  `httpx.TimeoutException` → `ServiceTimeoutError`; `httpx.ConnectError`/`httpx.NetworkError` →
  `ServiceConnectionError`; `httpx.HTTPStatusError` → `ServiceHTTPError(status_code, response_text)`;
  cualquier otra excepción se deja pasar (la envuelve `PeliasClient`, R5). Todas con `from e`.
  `PeliasClient` sigue creando el `httpx.AsyncClient(verify=..., follow_redirects=True)` cuando no
  recibe nada, lo guarda en `self.client`, lo envuelve en `HttpxTransport` y lo cierra él
  (`_owns_client` igual que hoy).
- **Rationale**: los tests (y quizá usuarios) sustituyen `pelias.client.get`; como el transporte
  busca `client.get` en cada llamada, sustituirlo sigue funcionando (FR-010). La propiedad del
  cliente se queda en `PeliasClient`, así que `http_client=` y `_owns_client` no cambian (FR-009).
- **Alternatives considered**: que `HttpxTransport` cree y posea su cliente (duplica la lógica de
  propiedad y rompe los tests que comprueban `_owns_client`); eliminar `client` (incompatible).
- **Consecuencia**: con un transporte inyectado `client` vale `None`; el tipo del atributo pasa a
  `httpx.AsyncClient | None`. Es un cambio sólo de anotación: el valor sigue siendo el mismo en todos
  los casos que existían en 2.4.2.

## R4. Ayuda de test `pelias_mock`

- **Decision**: `MockResponseGenerator.mock_get` deja de leer `kwargs["params"]`; separa la URL en
  base y query con `urllib.parse.urlsplit`/`parse_qsl` y compara el patrón contra la base y contra
  los valores decodificados, como hoy.
- **Rationale**: los parámetros ya no viajan en `params=` sino en la URL. Se ajusta la ayuda de test
  sin cambiar lo que los tests comprueban (constitución III, Assumptions de la spec). Comparar contra
  la URL entera podría dar falsos positivos con patrones cortos (`"A"`, `"1.23"`).

## R5. Clasificación de fallos y reintentos

- **Decision**: `PeliasClient.call` hace un bucle sobre `transport.get` con esta tabla:

  | Señal del transporte | ¿Reintenta? | Error final |
  |---|---|---|
  | `ServiceTimeoutError` | sí | `ServiceTimeoutError("Timeout después de …")` |
  | `ServiceConnectionError` | sí | `ServiceConnectionError("Error de conexión (…) tras N intentos")` |
  | status ≥ 500 (devuelto o `ServiceHTTPError`) | si `retry_on_5xx` | `ServiceHTTPError` |
  | status 4xx (u otro ≠ 2xx) | no | `ServiceHTTPError` |
  | otra `ServiceError` | no | se propaga tal cual |
  | cualquier otra excepción | no | `ServiceError("Error en la petición: …") from e` |
  | cuerpo no JSON | no | `ServiceError("Error parseando JSON …")` |
  | JSON sin `features` | no | `ServiceError("Respuesta malformada …")` |

  Los mensajes, `details` y `status_code`/`response_text` son los de 2.4.2. Un status devuelto
  fuera de 2xx se trata igual que un `ServiceHTTPError` lanzado.
- **Rationale**: misma semántica para cualquier transporte (FR-006); `SafeHTTP` no da el status, así
  que su adaptador lanza `ServiceHTTPError` si lo extrae del motivo (`status:503`) o
  `ServiceConnectionError`; un `SecureError` de destino no permitido cae en «otra excepción» y no se
  reintenta. El `__cause__` del error final pasa a ser la excepción de la librería del transporte
  (cuyo `__cause__` es la de httpx); ningún test comprueba la causa de estos errores.
- **Alternatives considered**: reintentar cualquier excepción desconocida (reintentaría destinos
  prohibidos); un método `is_retryable` en el protocolo (complica el adaptador).

## R6. Presupuesto de tiempo total (alcance: método público)

- **Decision**: nuevo parámetro opcional `total_timeout: float | None = None` en `PeliasClient` y
  `GeoFinder`. El plazo se guarda en un `contextvars.ContextVar[float | None]` (módulo privado
  `geofinder/_deadline.py`) como instante absoluto (`loop.time()`):
  - `deadline_scope(seconds)` es un gestor de contexto que fija `min(plazo_actual, ahora + seconds)`
    y lo restaura al salir; si `seconds` es `None` no cambia nada. Así una llamada anidada
    (`search_nearby` → `find`) nunca amplía el plazo de la exterior.
  - `GeoFinder`: cada método público asíncrono de búsqueda (`find`, `find_response`, `find_reverse`,
    `find_reverse_response`, `autocomplete`, `search_nearby`, `find_road`, `find_address`,
    `find_placename`, `find_point_coordinate_icgc`, `find_batch`, `find_reverse_batch`) se decora con
    `_with_budget`, que abre el ámbito y ejecuta el cuerpo con `asyncio.wait_for(coro, restante)`;
    un `asyncio.TimeoutError` se convierte en `ServiceTimeoutError("Presupuesto de tiempo agotado
    (Ts)", details={"total_timeout": T})`. Los `*_sync` heredan el presupuesto al llamar a los
    asíncronos. Un lote cuenta como una llamada: `find_batch`/`find_reverse_batch` solo abren el
    ámbito (sin `wait_for` exterior), y cada consulta, al ser una llamada pública anidada, se corta
    con el plazo común; así las que no terminan a tiempo fallan con `ServiceTimeoutError` y se tratan
    como cualquier otro fallo del lote (`ignore_errors`), sin perder los resultados ya obtenidos. Una
    consulta que sale del semáforo con el plazo agotado falla de inmediato.
  - `PeliasClient.call`: abre su propio ámbito con su `total_timeout` (si se usa sin `GeoFinder`) y
    lee el plazo efectivo; cada intento usa `timeout=min(self.timeout, restante)` y va dentro de
    `asyncio.wait_for(..., restante)`; antes de esperar el backoff, si `delay >= restante` no espera.
    Agotado el plazo lanza `ServiceTimeoutError("Presupuesto de tiempo agotado tras N intentos",
    details={"attempts": N})` encadenado al último error.
  - Sin presupuesto en ningún nivel, el código hace lo de hoy.
- **Rationale**: el servidor MCP necesita acotar la herramienta entera, y `search_nearby` encadena
  `find` y una búsqueda por coordenadas (que a su vez lanza dos peticiones en paralelo). Un
  `ContextVar` se copia a las tareas de `asyncio.gather`, así que las peticiones en paralelo
  comparten el plazo sin pasarlo como argumento. `asyncio.timeout` no existe en 3.10
  (constitución VI); `wait_for` corta también transportes que ignoran el `timeout` recibido.
- **Alternatives considered**: presupuesto por petición HTTP (no acota los métodos que encadenan
  peticiones; obliga al consumidor a repartir el tiempo); pasar el plazo como argumento por todos
  los métodos internos (mucho cambio en firmas privadas); limitar solo `max_retries` (no acota el
  tiempo con timeouts largos).

## R7. Combinaciones de configuración

- **Decision**: `transport` y `http_client` a la vez → `ConfigurationError` en el constructor
  (`PeliasClient` y `GeoFinder`, este último sin esperar a la creación perezosa del cliente).
  `verify_ssl=False` con transporte → aviso en log, como hoy con `http_client`. `total_timeout <= 0`
  → `ConfigurationError`.
- **Rationale**: FR-009 y fallar pronto, antes de cualquier petición.

## R8. Modelo del parser

- **Decision**: unión discriminada de modelos pydantic congelados en `geofinder/query.py`:
  `RectangleQuery(kind="rectangle", west, north, east, south, epsg, epsg_explicit)`,
  `CoordinateQuery(kind="coordinate", x, y, epsg, epsg_explicit)`,
  `RoadQuery(kind="road", road, km)`,
  `AddressQuery(kind="address", municipality, street_type, street, number)`,
  `PlacenameQuery(kind="placename", text)`;
  `ParsedQuery = Annotated[Union[...], Field(discriminator="kind")]`. Función pública
  `parse_query(text: str, default_epsg: int = 25831) -> ParsedQuery` y método
  `GeoFinder.parse_query(text, default_epsg=25831)` que la llama.
- **Rationale**: los modelos de resultados ya son pydantic; la unión discriminada da a mypy el tipo
  exacto tras `match`/`isinstance` y es serializable (útil para la herramienta MCP). `kind` como
  literal coincide con `query_type` del MCP.
- **Alternatives considered**: un solo modelo con todos los campos opcionales (los consumidores
  tendrían que comprobar `None` en cada campo); `dataclass` (sin serialización ni validación);
  `Enum` para `kind` (los literales bastan y se serializan como texto).

## R9. Equivalencia exacta con la clasificación actual

- **Decision**: `parse_query` reutiliza los cuatro `_parse_*` estáticos (que se mantienen intactos,
  FR-017) en el mismo orden y con las mismas condiciones que `_find_data`:
  rectángulo si los cuatro valores no son `None`; punto si `x` e `y` no son `None`; carretera si
  `road` y `km` no son `None`; dirección si `street and number` (la condición actual
  `(municipality and street and number) or (street and number)` se reduce a eso); si no, topónimo
  con el texto original. `epsg = parsed or default_epsg` y `epsg_explicit = bool(parsed)` (igual que
  `epsg or default_epsg`). `municipality` se conserva tal cual (`""` o `None`) porque `find_address`
  ya lo trata. `_find_data` pasa a despachar sobre `parse_query`.
- **Rationale**: FR-015/FR-016 y SC-004; reutilizar las funciones evita reescribir expresiones
  regulares y garantiza que los métodos privados y el parser no diverjan.
- **Texto no `str`**: `parse_query` lanza `ParsingError` como `find()`. Texto vacío o en blanco →
  `PlacenameQuery(text=texto)`; `find()` sigue devolviendo `[]` antes de analizar.

## R10. MCP `parse_search_query`

- **Decision**: usa `parse_query(query)` y traduce cada variante a las mismas claves de respuesta
  que hoy (`query_type`, `confidence`, `details`, `suggestion`, `example`, `note`). Deja de llamar a
  `get_geofinder()` para esta herramienta.
- **Diferencia de comportamiento aceptada**: hoy el MCP considera dirección cualquier resultado con
  `municipality is not None`, aunque `street` sea vacío (p. ej. `", 10, Barcelona"`), y `find()` lo
  busca como topónimo. Con el parser público ambos dicen topónimo. Es la discrepancia que la feature
  elimina; se anotará en el CHANGELOG.
- **Tests**: `tests/mcp_server/test_mcp_tools.py` simula los `_parse_*` privados del `GeoFinder`
  simulado; esas simulaciones se quitan y los tests usan el parser real con los mismos textos y las
  mismas aserciones. Se ajusta el andamiaje, no lo comprobado.

## R11. Guarda de API pública

- **Decision**: `test_all_exports_unchanged` pasa a comprobar que `__all__` contiene todo lo de la
  referencia 2.4.2 (solo se permite añadir), y `ALLOWED_ADDITIONS` incluye `transport=None` y
  `total_timeout=None` en `PeliasClient.__init__` y `GeoFinder.__init__`.
- **Rationale**: la guarda existe para detectar cambios incompatibles (FR-020); exigir igualdad
  impediría cualquier adición, que SemVer permite. Los nuevos exports se listan en el test para que
  un export accidental también falle.

## R12. Adaptador de ejemplo para SafeHTTP

- **Decision**: un test define un adaptador de ≤ 30 líneas sobre un cliente falso con la misma
  interfaz que `SafeHTTP` (`fetch_text(url) -> objeto con final_url/text`, lanza su propia excepción
  con motivo `status:NNN`/`timeout`/`network`/`host_not_allowed`) y comprueba la tabla de R5. No se
  añade `mcp-secure-core` como dependencia (constitución I y VII).
