"""La API pública no cambia de forma incompatible respecto a la 2.4.2 (FR-013, SC-005).

Referencia: tests/fixtures/public_api_2.4.2.json, extraída de la 2.4.2 (commit 2cf1800).

Solo se permiten adiciones, y cada una se lista aquí para que un export o parámetro accidental
también falle:

- ``timeout`` vuelve a ``PeliasClient.__init__`` (como en 2.4.0).
- Feature 002: transporte inyectable (``transport``) y sus tipos; presupuesto ``total_timeout``;
  parser público ``parse_query`` y sus modelos.
"""

import inspect
import json
from pathlib import Path

import pytest

import geofinder

REFERENCE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "public_api_2.4.2.json").read_text(encoding="utf-8")
)
ADDED_EXPORTS = {
    "HTTPTransport",
    "HttpxTransport",
    "TransportResponse",
    "parse_query",
    "ParsedQuery",
    "RectangleQuery",
    "CoordinateQuery",
    "RoadQuery",
    "AddressQuery",
    "PlacenameQuery",
}
ALLOWED_ADDITIONS = {
    "PeliasClient.__init__": [
        ["timeout", "None", "KEYWORD_ONLY"],
        ["transport", "None", "KEYWORD_ONLY"],
        ["total_timeout", "None", "KEYWORD_ONLY"],
    ],
    "GeoFinder.__init__": [
        ["transport", "None", "KEYWORD_ONLY"],
        ["total_timeout", "None", "KEYWORD_ONLY"],
    ],
    # Feature 003 (B2): las variantes síncronas aceptan lo mismo que las asíncronas
    "GeoFinder.find_sync": [["size", "None", "KEYWORD_ONLY"]],
    "GeoFinder.find_response_sync": [["size", "None", "KEYWORD_ONLY"]],
    "GeoFinder.find_batch_sync": [["ignore_errors", "False", "KEYWORD_ONLY"]],
    "GeoFinder.find_reverse_batch_sync": [["ignore_errors", "False", "KEYWORD_ONLY"]],
}


def _signature(qualname: str) -> list[list]:
    cls_name, method = qualname.split(".")
    fn = getattr(getattr(geofinder, cls_name), method)
    return [
        [p.name, repr(p.default) if p.default is not p.empty else None, str(p.kind)]
        for p in inspect.signature(fn).parameters.values()
    ]


def test_all_exports_unchanged():
    """Nada exportado en 2.4.2 desaparece; lo nuevo es exactamente ``ADDED_EXPORTS``."""
    current = set(geofinder.__all__)
    assert set(REFERENCE["__all__"]) <= current, "exports eliminados"
    assert current - set(REFERENCE["__all__"]) == ADDED_EXPORTS
    assert all(hasattr(geofinder, name) for name in current)


@pytest.mark.parametrize("qualname", sorted(REFERENCE["sigs"]))
def test_public_signature_unchanged(qualname):
    expected = [list(p) for p in REFERENCE["sigs"][qualname]]
    current = _signature(qualname)
    extra = [p for p in current if p not in expected]
    missing = [p for p in expected if p not in current]

    assert not missing, f"{qualname}: parámetros eliminados o cambiados {missing}"
    allowed = [[n, d, "POSITIONAL_OR_KEYWORD"] for n, d, _ in ALLOWED_ADDITIONS.get(qualname, [])]
    allowed += ALLOWED_ADDITIONS.get(qualname, [])
    assert all(p in allowed for p in extra), f"{qualname}: parámetros nuevos no permitidos {extra}"
    # El orden de los parámetros existentes se conserva
    assert [p for p in current if p in expected] == expected
