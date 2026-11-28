# Feature Specification: Quitar el servidor MCP del paquete

**Feature Branch**: `develop` (feature `004-quitar-mcp`)

**Created**: 2026-11-28

**Status**: Draft

**Input**: User description: "Quitar el MCP del paquete (MEJORAS.md D1, D2, D10) para la 3.0.0:
el servidor MCP pasará a un repositorio aparte sobre mcp-secure-core."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Instalar la librería sin nada de servidor (Priority: P1)

Quien instala `geofinder-icgc` obtiene solo la librería de geocodificación: ni el servidor MCP, ni
el comando de consola que lo arranca, ni dependencias de servidor, tampoco como extra opcional ni
como dependencia de desarrollo.

**Why this priority**: es lo que exige el principio I de la constitución y el motivo de la 3.0.0;
sin esto el resto no tiene sentido.

**Independent Test**: construir el paquete e instalarlo en un entorno limpio; comprobar qué
módulos, comandos y dependencias trae.

**Acceptance Scenarios**:

1. **Given** el paquete construido, **When** se inspecciona su contenido, **Then** no contiene el
   módulo del servidor MCP.
2. **Given** la librería instalada, **When** se busca el comando `geofinder-icgc`, **Then** no
   existe.
3. **Given** los metadatos del paquete, **When** se leen sus extras y dependencias, **Then** no
   hay extra `mcp` ni ninguna dependencia de servidor (tampoco en las de desarrollo), y las
   palabras clave y clasificadores no anuncian MCP ni FastAPI.
4. **Given** la librería instalada sin dependencias de servidor, **When** se usa toda la API
   pública, **Then** funciona igual que antes.

---

### User Story 2 - Saber qué hacer si usaba el MCP de este paquete (Priority: P1)

Quien usaba el servidor MCP incluido (`geofinder-icgc[mcp]`, el comando `geofinder-icgc` o
`python -m geofinder.mcp_server`) encuentra en el CHANGELOG, dentro de la sección «Migración» de la
3.0.0, qué ha desaparecido y qué puede hacer: fijar la versión 2.x mientras no esté publicado el
servidor nuevo, que vivirá en un repositorio aparte.

**Why this priority**: es un cambio incompatible; la constitución (principio II) exige
documentarlo en la migración.

**Independent Test**: leer la sección «Migración» del CHANGELOG.

**Acceptance Scenarios**:

1. **Given** el CHANGELOG, **When** se lee la sección «Migración», **Then** hay una fila por cada
   cosa que desaparece (extra `mcp`, comando `geofinder-icgc`, módulo `geofinder.mcp_server`) con
   qué hacer en su lugar.
2. **Given** alguien que instala `geofinder-icgc[mcp]` en 3.0.0, **When** el instalador avisa de
   que el extra no existe, **Then** la librería se instala igualmente (comportamiento estándar del
   instalador, ver Assumptions) y el CHANGELOG explica el cambio.

---

### User Story 3 - Documentación y tests sin rastro del MCP (Priority: P2)

La documentación del proyecto (README, guía de desarrollo, arquitectura, recetario, notas del
fork) describe solo la librería; los tests y ficheros que solo servían al MCP desaparecen, y los
que verificaban el MCP de forma indirecta se quitan o pasan a verificar la librería.

**Why this priority**: sin esto la documentación promete algo que ya no existe; no bloquea el uso
de la librería.

**Independent Test**: buscar «MCP», `mcp_server`, `fastmcp` y FastAPI en la documentación, los
tests y la configuración del proyecto.

**Acceptance Scenarios**:

1. **Given** el repositorio, **When** se buscan esas palabras fuera del CHANGELOG histórico, las
   specs y la constitución, **Then** solo aparecen en la sección «Migración» y en referencias
   explícitas al servidor nuevo en otro repositorio (p. ej. el ejemplo de transporte sobre
   `SafeHTTP`).
2. **Given** la suite de tests, **When** se ejecuta sin dependencias de servidor instaladas,
   **Then** pasa entera y ningún test se salta por falta de ellas.
3. **Given** la guía de un recurso que solo servía al MCP (la guía del servidor, su vídeo de
   ejemplo), **When** se busca en el repositorio, **Then** ya no está.

### Edge Cases

- Código o documentación que usa la librería con un ejemplo del MCP (p. ej. el recetario): el
  ejemplo se reescribe con la API de la librería o se quita; no queda un ejemplo roto.
- Un módulo de utilidades que hoy solo usa el servidor (registro estructurado en JSON) no forma
  parte de la API exportada y no depende de nada de servidor: se queda en la librería.
- La guarda de API pública: el módulo del servidor no estaba exportado, así que la lista de
  exportaciones no cambia; si la guarda registra el módulo, se actualiza y se justifica.
- La herramienta del MCP que clasificaba consultas ya usa el parser público; con el MCP fuera no
  queda ningún consumidor interno de miembros privados.
- El fichero de bloqueo de dependencias deja de incluir las del servidor.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El paquete distribuido MUST NOT incluir el módulo del servidor MCP.
- **FR-002**: El paquete MUST NOT declarar el comando de consola `geofinder-icgc`.
- **FR-003**: Los metadatos MUST NOT declarar el extra `mcp` ni dependencias de servidor en ningún
  extra, incluido el de desarrollo; las palabras clave MUST NOT incluir `mcp` ni `fastapi` y los
  clasificadores MUST NOT incluir `Framework :: FastAPI`.
- **FR-004**: La API pública exportada MUST quedar igual que antes de esta feature.
- **FR-005**: Los tests que solo prueban el servidor MCP MUST eliminarse; los que comprueban la
  instalación o la ejecución como módulo MUST quitarse o reescribirse para verificar solo la
  librería.
- **FR-006**: Un test MUST comprobar en los metadatos del paquete instalado que no hay módulo del
  servidor, comando ni dependencias de servidor (FR-001–FR-003); el paquete construido se revisa
  además en la comprobación final antes de cerrar la feature.
- **FR-007**: `README-MCP.md` y los recursos que solo usa (`assets/media/reverse.mp4`) MUST
  eliminarse.
- **FR-008**: `README.md`, `README-DEV.md`, `README-ARQ.md`, `COOKBOOK.md` y `FORK.md` MUST dejar
  de describir el servidor MCP como parte del paquete; pueden mencionar que existe un servidor
  aparte.
- **FR-009**: El CHANGELOG MUST añadir a la sección «Migración» de [Unreleased] una fila por cada
  elemento eliminado (extra `mcp`, comando `geofinder-icgc`, módulo `geofinder.mcp_server`) con
  cómo adaptarse.
- **FR-010**: La suite completa, ruff y mypy MUST pasar en Python 3.10, 3.11 y 3.12 sin
  dependencias de servidor instaladas.
- **FR-011**: MEJORAS.md (local) MUST marcar D1, D2 y D10 como hechos.

### Key Entities

- **Paquete distribuido**: lo que se publica en PyPI (módulos, comandos, extras, metadatos).
- **Sección «Migración»**: tabla del CHANGELOG con antes, después y cómo adaptarse.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El paquete construido contiene 0 módulos de servidor, 0 comandos de consola y 0
  dependencias de servidor en cualquier extra.
- **SC-002**: Una búsqueda de «mcp», «fastmcp» y «fastapi» en el código, los tests, la
  configuración y la documentación devuelve solo las menciones permitidas (sección «Migración»,
  historial del CHANGELOG, specs, constitución y referencias al servidor en otro repositorio).
- **SC-003**: La suite pasa en las tres versiones de Python con 0 tests saltados por falta de
  dependencias de servidor.
- **SC-004**: Cada elemento eliminado tiene su fila en la sección «Migración».

## Assumptions

- El servidor nuevo se construye en otro repositorio sobre `mcp-secure-core`; su diseño queda fuera
  de esta feature. Mientras no se publique, la recomendación de migración es fijar
  `geofinder-icgc<3`.
- El código del servidor actual queda en el historial de git (y en la versión 2.4.2 de PyPI) como
  referencia para el servidor nuevo; no se mueve a ningún otro sitio en esta feature.
- Se elimina sin aviso de obsolescencia previo: la constitución (principio I) exige la eliminación
  y se decidió publicar una sola 3.0.0 sin versiones intermedias.
- Pedir un extra que no existe no es un error para los instaladores habituales (`pip`, `uv`):
  avisan e instalan el paquete. No se prueba en esta feature.
- `geofinder.utils.logging` se mantiene: es una utilidad genérica sin dependencias de servidor.
- El resto de la sección D de MEJORAS.md (D5, D8, D9) queda fuera, salvo la corrección de
  `FORK.md` en lo que toca al MCP.
