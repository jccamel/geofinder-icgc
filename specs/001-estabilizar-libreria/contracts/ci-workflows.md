# Contrato: workflows de GitHub Actions

| Workflow | Disparadores | Qué ejecuta | Bloquea |
|---|---|---|---|
| `ci.yml` | `push` y `pull_request` a `develop`/`master`; `workflow_call` | matriz 3.10/3.11/3.12: `uv sync --extra dev`, `ruff check .`, `mypy geofinder`, `pytest` (sin `--integration`) | merges (si se activa protección de rama) y publicación |
| `publish.yml` | `push` de tag `v*` | `checks` (= `ci.yml`) → comprobación tag == `__version__` → `build` → `publish-to-pypi` | — |
| `contract.yml` | `schedule` semanal (lunes 06:00 UTC), `workflow_dispatch` | `uv sync --extra dev`, `pytest --integration -m contract` (Python 3.12) | nada |

Reglas:

- `build` declara `needs: checks`; si `checks` falla, no hay artefacto ni publicación.
- El tag sin prefijo `v` debe ser igual a `geofinder.__version__`; si no, falla antes de construir.
- Sin secretos nuevos: la publicación sigue con trusted publishing (`id-token: write`, entorno `pypi`).
- Permisos mínimos: `contents: read` por defecto en los tres workflows.
