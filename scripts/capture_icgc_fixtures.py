"""Captura respuestas reales del ICGC como fixtures de tests (research R10).

Uso: ``uv run python scripts/capture_icgc_fixtures.py [--only {contrato,municipis}]``

- ``contrato``: los casos de ``tests/contract/cases.py`` → ``tests/fixtures/icgc/<caso>.json``.
- ``municipis``: búsqueda de topónimo (``size=10``) de las capitales de ``MUNICIPIS`` →
  ``tests/fixtures/icgc/municipis/<nombre>.json`` (feature 003, research R11).

Cada respuesta se recorta a 2 features por capa y se valida contra el contrato. No escribe nada
si alguna respuesta incumple el contrato. Sin ``--only`` captura ambos conjuntos.
"""

import argparse
import asyncio
import datetime
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# `uv run python scripts/...` solo pone scripts/ en sys.path
sys.path.insert(0, str(ROOT))

from geofinder import PeliasClient  # noqa: E402
from tests.contract.cases import CASES, Case  # noqa: E402
from tests.contract.schema import validate_response  # noqa: E402

FIXTURES_DIR = ROOT / "tests" / "fixtures" / "icgc"
MUNICIPIS_DIR = FIXTURES_DIR / "municipis"
MAX_PER_LAYER = 2

# Capitales de comarca más pobladas (research R1/R11)
MUNICIPIS = [
    "Barcelona",
    "Terrassa",
    "Sabadell",
    "Mataró",
    "Reus",
    "Girona",
    "Tarragona",
    "Lleida",
    "Manresa",
    "Granollers",
]


def slug(name: str) -> str:
    """Nombre de fichero: minúsculas y sin acentos."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return ascii_name.lower().replace(" ", "_")


# En las búsquedas de municipio el ICGC devuelve a veces direcciones incompletas (p. ej.
# «Mataró»: nom_via vacío, sin tipus_via, bbox 0,0,0,0). Estas fixtures prueban el orden de los
# topónimos, así que el contrato completo se exige solo a estas capas; de las demás basta con
# que estén presentes.
MUNICIPI_CHECKED_LAYERS = {"topo1", "topo2"}


def municipi_cases() -> list[Case]:
    return [
        Case(slug(name), "geocode", (name,), {"size": 10}, frozenset({"address", "topo1", "topo2"}))
        for name in MUNICIPIS
    ]


def trim(data: dict[str, Any]) -> dict[str, Any]:
    """Conserva como mucho MAX_PER_LAYER features por capa, en su orden original."""
    kept: list[dict[str, Any]] = []
    per_layer: dict[str, int] = {}
    for feature in data.get("features", []):
        layer = feature.get("properties", {}).get("layer", "")
        if per_layer.get(layer, 0) < MAX_PER_LAYER:
            per_layer[layer] = per_layer.get(layer, 0) + 1
            kept.append(feature)
    return {**data, "features": kept}


def municipi_errors(case: Case, fixture: dict[str, Any]) -> list[str]:
    """Contrato completo para los topónimos; de las demás capas, solo que estén."""
    features = fixture.get("features", [])
    toponyms = [f for f in features if f["properties"].get("layer") in MUNICIPI_CHECKED_LAYERS]
    errors = validate_response(
        {**fixture, "features": toponyms},
        case.endpoint,
        case.name,
        frozenset(MUNICIPI_CHECKED_LAYERS),
    )
    present = {f["properties"].get("layer") for f in features}
    errors += [
        f"CONTRATO: {case.endpoint} {case.name}: falta la capa {layer}"
        for layer in sorted(case.required_layers - present)
    ]
    return errors


async def capture(client: PeliasClient, case: Case, today: str) -> dict[str, Any]:
    data = await getattr(client, case.method)(*case.args, **case.kwargs)
    return {
        "_captured": {"date": today, "endpoint": case.endpoint, "params": case.params},
        **trim(data),
    }


async def main(only: str | None = None) -> int:
    today = datetime.date.today().isoformat()
    sets: list[tuple[Path, list[Case]]] = []
    if only in (None, "contrato"):
        sets.append((FIXTURES_DIR, CASES))
    if only in (None, "municipis"):
        sets.append((MUNICIPIS_DIR, municipi_cases()))

    client = PeliasClient("https://eines.icgc.cat")
    try:
        results = [
            (directory, case, await capture(client, case, today))
            for directory, cases in sets
            for case in cases
        ]
    finally:
        await client.close()

    errors = [
        error
        for directory, case, fixture in results
        for error in (
            municipi_errors(case, fixture)
            if directory == MUNICIPIS_DIR
            else validate_response(fixture, case.endpoint, case.name, case.required_layers)
        )
    ]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print("No se ha escrito ninguna fixture.", file=sys.stderr)
        return 1

    for directory, case, fixture in results:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{case.name}.json"
        path.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        layers = sorted({f["properties"]["layer"] for f in fixture["features"]})
        print(f"{path.relative_to(ROOT)}: {len(fixture['features'])} features {layers}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", choices=["contrato", "municipis"])
    sys.exit(asyncio.run(main(parser.parse_args().only)))
