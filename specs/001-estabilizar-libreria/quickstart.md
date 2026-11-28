# Quickstart: validar la estabilización

Requisitos: `uv` y red (solo para el paso 4). Desde la raíz del repo, en `develop`.

## 1. Comprobaciones en local (SC-001)

```bash
uv sync --extra dev
uv run ruff check .                 # esperado: All checks passed!
uv run mypy geofinder               # esperado: Success: no issues found
uv run pytest                       # esperado: 0 failed; solo se saltan los marcados integration
```

En las otras versiones soportadas:

```bash
for v in 3.10 3.11; do uv run --python $v --isolated --extra dev pytest -q --no-cov; done
```

Esperado: 0 fallos y ningún `ImportError` (en particular `tests/mcp_server/` en 3.10).

## 2. Bugs corregidos (US1, US2)

```bash
uv run pytest -k "batch or sync" -W error::DeprecationWarning -W error::RuntimeWarning
```

Esperado: pasan los tests nuevos de `find_batch` (tamaño y `use_cache`) y de `_sync` (error con loop
activo, dos llamadas seguidas sin loop), sin avisos convertidos en error.

## 3. Sin red en la suite por defecto (FR-014, FR-020)

Desconecta la red (o confía en el bloqueo `autouse` de sockets) y repite `uv run pytest`: el
resultado debe ser el mismo que con red.

## 4. Contrato del ICGC (US5)

```bash
uv run pytest --integration -m contract -v
```

Esperado: pasan los casos de [contracts/icgc-contract.md](contracts/icgc-contract.md). Para ver el
formato de fallo, cambia temporalmente un campo exigido en `tests/contract/schema.py`: el mensaje
debe empezar por `CONTRATO:` y nombrar endpoint, caso, capa y campo.

Recapturar fixtures tras un cambio del servicio:

```bash
uv run python scripts/capture_icgc_fixtures.py
uv run pytest tests/unit -k fixtures
```

## 5. CI y publicación (US3)

- Push a una rama con un error de lint → `ci.yml` en rojo.
- Revisar `publish.yml`: `build` tiene `needs: checks` y hay paso de tag == `__version__`.
- Lanzar `contract.yml` a mano desde la pestaña Actions (`workflow_dispatch`) → verde.
