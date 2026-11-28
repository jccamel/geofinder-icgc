"""GeoResult.from_icgc_feature con respuestas reales del ICGC (FR-019)."""

import json
from pathlib import Path

import pytest

from geofinder import GeoResult

FIXTURES = sorted((Path(__file__).parents[1] / "fixtures" / "icgc").glob("*.json"))
FEATURES = [
    (f"{path.stem}[{i}]", feature)
    for path in FIXTURES
    for i, feature in enumerate(json.loads(path.read_text(encoding="utf-8"))["features"])
]


@pytest.mark.parametrize("feature", [f for _, f in FEATURES], ids=[n for n, _ in FEATURES])
def test_real_feature_converts_to_result(feature):
    props = feature["properties"]
    layer = props["layer"]

    result = GeoResult.from_icgc_feature(feature, 4326)

    assert result.nom.strip()
    assert result.is_in_catalonia()
    assert result.layer == layer
    assert result.epsg == 4326
    if layer in {"topo1", "topo2", "tops"}:
        assert result.idTipus == props["addendum"]["id_tipus"]
        assert result.nomTipus == props["addendum"]["tipus"]
        assert result.nomMunicipi == props["municipi"]
    elif layer == "pk":
        assert result.idTipus == 1001
        assert result.nomTipus == "Punt quilomètric"
    elif layer == "address":
        assert result.idTipus == 1000
        assert result.nomTipus == props["tipus_via"]
        assert result.nomMunicipi == props["municipi"]
