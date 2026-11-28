"""El esquema del contrato detecta lo que debe y nada más (sin red)."""

import copy

import pytest

from tests.contract.cases import REVERSE, SEARCH
from tests.contract.schema import validate_response

LOCATION = {
    "nom": "Barcelona",
    "municipi": "Barcelona",
    "comarca": "Barcelonès",
    "id_municipi": "080193",
    "id_comarca": "13",
}


def _feature(layer: str, **props) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [2.17, 41.38]},
        "properties": {"layer": layer, "etiqueta": "Barcelona", **props},
    }


TOPONYM = _feature("topo1", **LOCATION, addendum={"id_tipus": 1, "tipus": "Cap de municipi"})
ADDRESS = _feature("address", **LOCATION, tipus_via="Carrer")
PK = _feature("pk", km="10", via="C-32")


def _collection(*features: dict) -> dict:
    return {"type": "FeatureCollection", "features": list(features)}


@pytest.mark.parametrize("feature", [TOPONYM, ADDRESS, PK], ids=["topo1", "address", "pk"])
def test_valid_feature_per_layer(feature):
    assert validate_response(_collection(feature), SEARCH, "caso") == []


def test_reverse_requires_distance():
    tops = copy.deepcopy(TOPONYM)
    tops["properties"]["layer"] = "tops"
    errors = validate_response(_collection(tops), REVERSE, "inversa")
    assert len(errors) == 1
    assert "distancia falta" in errors[0]

    tops["properties"]["distancia"] = 12.5
    assert validate_response(_collection(tops), REVERSE, "inversa") == []


def test_missing_required_field_is_reported_with_context():
    broken = copy.deepcopy(TOPONYM)
    del broken["properties"]["addendum"]["id_tipus"]

    errors = validate_response(_collection(broken), SEARCH, "toponimo")

    assert len(errors) == 1
    assert errors[0].startswith("CONTRATO: /geocodificador/cerca toponimo [topo1]:")
    assert "addendum.id_tipus falta" in errors[0]


def test_wrong_type_is_reported():
    broken = copy.deepcopy(TOPONYM)
    broken["properties"]["addendum"]["id_tipus"] = "1"
    errors = validate_response(_collection(broken), SEARCH, "toponimo")
    assert errors == [
        "CONTRATO: /geocodificador/cerca toponimo [topo1]: "
        "features[0].properties.addendum.id_tipus tipo str, esperado int"
    ]


def test_unknown_layer_is_an_error():
    errors = validate_response(_collection(_feature("venue")), SEARCH, "caso")
    assert len(errors) == 1
    assert "'venue' no permitido" in errors[0]


def test_layer_not_allowed_in_endpoint():
    tops = copy.deepcopy(TOPONYM)
    tops["properties"]["layer"] = "tops"
    errors = validate_response(_collection(tops), SEARCH, "caso")
    assert len(errors) == 1
    assert "no permitido en /geocodificador/cerca" in errors[0]


def test_extra_fields_are_allowed():
    extra = copy.deepcopy(ADDRESS)
    extra["properties"]["campo_nuevo"] = "lo que sea"
    extra["properties"]["addendum"] = {"bbox": "1,2,3,4"}
    assert validate_response(_collection(extra), SEARCH, "caso") == []


def test_coordinates_outside_catalonia():
    far = copy.deepcopy(PK)
    far["geometry"]["coordinates"] = [-3.7, 40.4]  # Madrid
    errors = validate_response(_collection(far), SEARCH, "caso")
    assert len(errors) == 1
    assert "fuera de rango" in errors[0]


def test_required_layers_and_empty_response():
    assert any(
        "sin ninguna feature de la capa 'address'" in e
        for e in validate_response(_collection(PK), SEARCH, "caso", frozenset({"address"}))
    )
    assert any("vacía" in e for e in validate_response(_collection(), SEARCH, "caso"))


def test_missing_features_key():
    errors = validate_response({"type": "FeatureCollection"}, SEARCH, "caso")
    assert errors == ["CONTRATO: /geocodificador/cerca caso: features falta"]
