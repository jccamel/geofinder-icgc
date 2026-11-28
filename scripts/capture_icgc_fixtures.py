"""Captura respuestas reales del ICGC como fixtures de tests (research R10).

Uso: ``uv run python scripts/capture_icgc_fixtures.py``

Ejecuta los casos de ``tests/contract/cases.py``, recorta cada respuesta a 2 features por
capa, la valida contra el contrato y la guarda en ``tests/fixtures/icgc/<caso>.json``.
No escribe nada si alguna respuesta incumple el contrato.
"""

import asyncio
import datetime
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# `uv run python scripts/...` solo pone scripts/ en sys.path
sys.path.insert(0, str(ROOT))

from geofinder import PeliasClient  # noqa: E402
from tests.contract.cases import CASES, Case  # noqa: E402
from tests.contract.schema import validate_response  # noqa: E402

FIXTURES_DIR = ROOT / "tests" / "fixtures" / "icgc"
MAX_PER_LAYER = 2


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


async def capture(client: PeliasClient, case: Case, today: str) -> dict[str, Any]:
    data = await getattr(client, case.method)(*case.args, **case.kwargs)
    return {
        "_captured": {"date": today, "endpoint": case.endpoint, "params": case.params},
        **trim(data),
    }


async def main() -> int:
    today = datetime.date.today().isoformat()
    client = PeliasClient("https://eines.icgc.cat")
    try:
        results = {case.name: await capture(client, case, today) for case in CASES}
    finally:
        await client.close()

    by_name = {case.name: case for case in CASES}
    errors = [
        error
        for name, fixture in results.items()
        for error in validate_response(
            fixture, by_name[name].endpoint, name, by_name[name].required_layers
        )
    ]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print("No se ha escrito ninguna fixture.", file=sys.stderr)
        return 1

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    for name, fixture in results.items():
        path = FIXTURES_DIR / f"{name}.json"
        path.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        layers = sorted({f["properties"]["layer"] for f in fixture["features"]})
        print(f"{path.relative_to(ROOT)}: {len(fixture['features'])} features {layers}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
