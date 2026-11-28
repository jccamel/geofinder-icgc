"""Las fixtures reales cumplen el contrato y cubren todas las capas (FR-019, SC-008)."""

import json
from pathlib import Path

import pytest

from tests.contract.schema import validate_response

FIXTURES = sorted((Path(__file__).parents[1] / "fixtures" / "icgc").glob("*.json"))
LAYERS = {"address", "topo1", "topo2", "tops", "pk"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_fixtures_exist():
    assert FIXTURES, "No hay fixtures: ejecuta scripts/capture_icgc_fixtures.py"


@pytest.mark.parametrize("path", FIXTURES, ids=[p.stem for p in FIXTURES])
def test_fixture_conforms_to_contract(path: Path):
    data = _load(path)
    errors = validate_response(data, data["_captured"]["endpoint"], path.stem)
    assert not errors, "\n".join(errors)


def test_fixtures_cover_every_layer():
    seen = {f["properties"]["layer"] for p in FIXTURES for f in _load(p)["features"]}
    assert LAYERS <= seen, f"Faltan capas en las fixtures: {sorted(LAYERS - seen)}"
