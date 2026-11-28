# Constitución de geofinder-icgc

`geofinder-icgc` es una librería Python de geocodificación para Cataluña sobre el servicio Pelias
del ICGC (Institut Cartogràfic i Geològic de Catalunya), publicada en PyPI.

## Core Principles

### I. Solo librería

- El paquete `geofinder` MUST contener únicamente la librería: geocodificación, modelos,
  transformaciones de coordenadas y utilidades.
- MUST NOT incluir servidores (MCP, HTTP, CLI de servicio) ni depender de frameworks de servidor
  (`fastmcp`, FastAPI, etc.), ni como dependencia obligatoria ni como extra.
- El servidor MCP vive en un repositorio aparte, construido sobre `mcp-secure-core`, y consume esta
  librería como una dependencia más.

**Razón:** separar responsabilidades permite que el servidor cumpla las reglas de seguridad de su
núcleo sin cargar a los usuarios de la librería con dependencias que no usan.

### II. API pública estable y SemVer

- La API pública es exactamente lo exportado en `geofinder/__init__.py` (`__all__`) y los
  métodos públicos (sin prefijo `_`) de esas clases. Todo lo demás es interno.
- La versión sigue SemVer: un cambio incompatible en la API pública MUST subir MAJOR; una
  funcionalidad compatible, MINOR; una corrección, PATCH.
- Todo cambio MAJOR MUST incluir una sección «Migración» en `CHANGELOG.md` con el antes y el
  después de cada cambio incompatible.
- Una eliminación SHOULD pasar antes por un aviso de obsolescencia (`DeprecationWarning`) durante
  al menos una versión MINOR, salvo que la constitución exija la eliminación (p. ej. el principio I).
- Los consumidores (incluido el servidor MCP) MUST NOT depender de miembros privados; si los
  necesitan, se expone una API pública.

**Razón:** la librería se distribuye por PyPI y tiene consumidores que fijan rangos de versión.

### III. Test primero (NO NEGOCIABLE)

- Todo comportamiento nuevo y toda corrección de bug MUST empezar con un test que falla y que
  reproduce el caso; después se escribe el código que lo hace pasar.
- Si un test falla, se arregla el código, no el test. Un test solo se cambia cuando el
  comportamiento que fija ha cambiado de forma intencionada, y el cambio se justifica en el commit.
- Los tests unitarios MUST NOT acceder a red; el acceso real al ICGC queda bajo el marcador
  `integration` y fuera del pipeline por defecto.

**Razón:** varios bugs encontrados (p. ej. argumentos posicionales mal pasados en `find_batch`)
habrían quedado fijados por un test escrito antes del código.

### IV. Calidad obligatoria

- `ruff check`, `mypy` en modo estricto y `pytest` (sin integración) MUST estar en verde antes de
  cualquier merge a `master` y antes de cualquier tag de versión.
- El workflow de publicación MUST ejecutar esas mismas comprobaciones, en todas las versiones de
  Python soportadas, y MUST NOT publicar si alguna falla.
- No se añaden `# type: ignore` ni excepciones de lint sin un comentario que explique el motivo.

**Razón:** una regresión de tipado y lint llegó a `master` y a PyPI sin que nada la detuviera.

### V. Transporte HTTP inyectable

- El acceso a red MUST pasar por una abstracción de transporte de la librería (un protocolo
  pequeño, p. ej. «GET a una URL con parámetros → JSON»), no por `httpx` directamente en la
  lógica de negocio.
- La librería MUST ofrecer una implementación por defecto basada en `httpx` y MUST permitir
  inyectar otra (p. ej. un adaptador sobre `SafeHTTP` de `mcp-secure-core`).
- Los reintentos y el backoff MUST ser configurables y desactivables, para que el consumidor pueda
  delegarlos en su transporte o ajustarlos a sus propios límites de tiempo.
- Un transporte inyectado es propiedad de quien lo inyecta: la librería MUST NOT cerrarlo.
- Todo error de transporte MUST llegar al usuario como una excepción de la jerarquía `ServiceError`.

**Razón:** el servidor MCP debe salir a red solo a través de los validadores de su núcleo; la
librería no puede imponerle su propio cliente HTTP.

### VI. Compatibilidad Python >= 3.10

- `requires-python` MUST ser `>=3.10` mientras no se decida lo contrario con un cambio MAJOR.
- `ruff` (`target-version`) y `mypy` (`python_version`) MUST apuntar a la versión mínima soportada.
- El código MUST NOT usar sintaxis ni módulos de la biblioteca estándar posteriores a esa versión.

**Razón:** la versión mínima declarada en PyPI tiene que ser la que de verdad se comprueba.

### VII. Dependencias mínimas

- Dependencias obligatorias: solo `pydantic>=2` y `httpx`.
- Las transformaciones de coordenadas usan `pyproj` o `GDAL` como extras opcionales; la librería
  MUST funcionar sin ellos y fallar con un error claro solo al transformar.
- Toda dependencia nueva (obligatoria u opcional) MUST justificarse en el commit o en el plan de
  la feature, indicando por qué no basta con la biblioteca estándar o las ya existentes.
- Las herramientas de desarrollo van en grupos de desarrollo, nunca en las dependencias del paquete.

**Razón:** cada dependencia es superficie de ataque y de conflicto para quien instala la librería.

## Restricciones adicionales

- **Errores:** toda excepción que salga de la API pública MUST pertenecer a la jerarquía
  `GeoFinderError` (`ConfigurationError`, `ParsingError`, `CoordinateError`, `ServiceError` y sus
  subclases). Las excepciones de terceros se envuelven con `raise ... from e`.
- **Licencia:** el código deriva de `OpenICGC/QgisPlugin` (`geofinder3/`) y se distribuye bajo
  GPL-2.0-or-later. Toda contribución MUST ser compatible con esa licencia y `FORK.md` MUST
  reflejar con exactitud qué se deriva del original.
- **Servicio externo:** la URL por defecto es la del ICGC (`https://eines.icgc.cat`) y MUST ser
  configurable. La verificación TLS MUST estar activada por defecto.
- **Privacidad en logs:** los logs MUST NOT incluir credenciales ni cabeceras de autenticación.

## Flujo de desarrollo y publicación

- **Ramas:** el trabajo se integra en `develop`; `master` solo recibe merges de `develop` listos
  para publicar.
- **Versión:** la fuente única es `__version__` en `geofinder/__init__.py`. Ningún test ni
  documento MUST fijar la versión a mano.
- **Publicación:** se publica en PyPI al hacer push de un tag `vX.Y.Z` que coincide con
  `__version__`, mediante trusted publishing, y solo si pasan las comprobaciones del principio IV.
- **CHANGELOG:** formato Keep a Changelog; cada versión publicada MUST tener su entrada.
- **Pendientes:** los hallazgos y mejoras aún no abordados se registran en `MEJORAS.md` (local)
  y se marcan al resolverse.

## Governance

- Esta constitución prevalece sobre cualquier otra práctica del repositorio. Los planes de
  spec-kit MUST incluir una comprobación de cumplimiento contra cada principio y justificar
  cualquier excepción.
- **Enmiendas:** se proponen con un cambio a este fichero que incluya el motivo y, si afecta a
  código existente, el plan para ajustarlo.
- **Versionado de la constitución:** MAJOR al eliminar o redefinir un principio de forma
  incompatible; MINOR al añadir un principio o sección o ampliar materialmente una guía; PATCH en
  aclaraciones y redacción.
- **Revisión:** toda revisión de un cambio MUST verificar el cumplimiento de los principios I–VII.
  Los incumplimientos existentes al adoptar esta constitución están registrados en `MEJORAS.md`
  y se corrigen como trabajo pendiente, no como excepción permanente.

**Version**: 1.0.0 | **Ratified**: 2026-11-28 | **Last Amended**: 2026-11-28
