"""Esquema del contrato con el ICGC (data-model.md), sin red.

Solo se exige lo que la librería necesita para construir sus resultados; los campos extra
están permitidos. El código HTTP y que la respuesta sea JSON ya los garantiza PeliasClient,
que lanza ServiceHTTPError o ServiceError en otro caso (FR-016).
"""

from typing import Any

from .cases import AUTOCOMPLETE, REVERSE, SEARCH

ALLOWED_LAYERS: dict[str, set[str]] = {
    SEARCH: {"address", "topo1", "topo2", "pk"},
    AUTOCOMPLETE: {"address", "topo1", "topo2", "pk"},
    REVERSE: {"address", "tops", "pk"},
}

_LOCATION = {
    "nom": str,
    "municipi": str,
    "comarca": str,
    "id_municipi": str,
    "id_comarca": str,
}
_TOPONYM = {**_LOCATION, "addendum.id_tipus": int, "addendum.tipus": str}

REQUIRED_BY_LAYER: dict[str, dict[str, type | tuple[type, ...]]] = {
    "address": {**_LOCATION, "tipus_via": str},
    "topo1": _TOPONYM,
    "topo2": _TOPONYM,
    "tops": _TOPONYM,
    "pk": {"km": str, "via": str},
}
# Campos que solo exige un endpoint concreto, en todas sus capas
REQUIRED_BY_ENDPOINT: dict[str, dict[str, type | tuple[type, ...]]] = {
    REVERSE: {"distancia": (int, float)},
}

# Límites aproximados de Cataluña en WGS84 (mismos que GeoResult.is_in_catalonia)
LON_RANGE = (0.1, 3.4)
LAT_RANGE = (40.5, 42.9)

_MISSING = object()


def _get(props: dict[str, Any], path: str) -> Any:
    value: Any = props
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return _MISSING
        value = value[part]
    return value


def _type_name(expected: type | tuple[type, ...]) -> str:
    if isinstance(expected, tuple):
        return "|".join(t.__name__ for t in expected)
    return expected.__name__


def _check_type(value: Any, expected: type | tuple[type, ...]) -> bool:
    # bool es subclase de int: no se acepta donde se espera un número
    if isinstance(value, bool):
        return expected is bool
    return isinstance(value, expected)


def validate_response(
    data: Any,
    endpoint: str,
    case: str,
    required_layers: frozenset[str] = frozenset(),
) -> list[str]:
    """Devuelve los incumplimientos del contrato; lista vacía si la respuesta lo cumple.

    Formato: ``CONTRATO: <endpoint> <caso> [<capa>]: <ruta del campo> <problema>``.
    """
    errors: list[str] = []

    def err(where: str, message: str, layer: str | None = None) -> None:
        tag = f" [{layer}]" if layer else ""
        errors.append(f"CONTRATO: {endpoint} {case}{tag}: {where} {message}")

    if not isinstance(data, dict):
        err("respuesta", f"tipo {type(data).__name__}, esperado dict")
        return errors
    if data.get("type") != "FeatureCollection":
        err("type", f"valor {data.get('type')!r}, esperado 'FeatureCollection'")
    features = data.get("features")
    if not isinstance(features, list):
        err("features", "falta" if features is None else f"tipo {type(features).__name__}, esperado list")
        return errors

    allowed = ALLOWED_LAYERS[endpoint]
    seen_layers: set[str] = set()

    for i, feature in enumerate(features):
        base = f"features[{i}]"
        if not isinstance(feature, dict):
            err(base, f"tipo {type(feature).__name__}, esperado dict")
            continue
        props = feature.get("properties")
        if not isinstance(props, dict):
            err(f"{base}.properties", "falta")
            continue
        layer = props.get("layer")
        if not isinstance(layer, str):
            err(f"{base}.properties.layer", "falta")
            continue
        seen_layers.add(layer)
        if layer not in allowed:
            err(f"{base}.properties.layer", f"valor {layer!r} no permitido en {endpoint}", layer)
            continue

        geometry = feature.get("geometry") or {}
        if geometry.get("type") != "Point":
            err(f"{base}.geometry.type", f"valor {geometry.get('type')!r}, esperado 'Point'", layer)
        coords = geometry.get("coordinates")
        if (
            not isinstance(coords, list)
            or len(coords) != 2
            or not all(_check_type(c, (int, float)) for c in coords)
        ):
            err(f"{base}.geometry.coordinates", f"valor {coords!r}, esperado [lon, lat]", layer)
        else:
            lon, lat = coords
            if not (LON_RANGE[0] <= lon <= LON_RANGE[1] and LAT_RANGE[0] <= lat <= LAT_RANGE[1]):
                err(f"{base}.geometry.coordinates", f"valor fuera de rango {coords!r}", layer)

        etiqueta = props.get("etiqueta")
        if not isinstance(etiqueta, str) or not etiqueta.strip():
            err(f"{base}.properties.etiqueta", "falta o está vacía", layer)

        required = {**REQUIRED_BY_LAYER[layer], **REQUIRED_BY_ENDPOINT.get(endpoint, {})}
        for path, expected in required.items():
            value = _get(props, path)
            where = f"{base}.properties.{path}"
            if value is _MISSING:
                err(where, "falta", layer)
            elif not _check_type(value, expected):
                err(where, f"tipo {type(value).__name__}, esperado {_type_name(expected)}", layer)

    if not features:
        err("features", "vacía, se esperaba al menos una feature")
    for layer in sorted(required_layers - seen_layers):
        err("features", f"sin ninguna feature de la capa {layer!r}", layer)

    return errors
