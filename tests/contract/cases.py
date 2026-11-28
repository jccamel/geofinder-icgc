"""Casos del contrato con el ICGC (contracts/icgc-contract.md).

Solo datos, sin red: los usan los tests de contrato y scripts/capture_icgc_fixtures.py.
"""

from dataclasses import dataclass, field
from typing import Any

SEARCH = "/geocodificador/cerca"
REVERSE = "/geocodificador/invers"
AUTOCOMPLETE = "/geocodificador/autocompletar"

ENDPOINT_BY_METHOD = {"geocode": SEARCH, "reverse": REVERSE, "autocomplete": AUTOCOMPLETE}


@dataclass(frozen=True)
class Case:
    """Una petición al ICGC y lo mínimo que debe devolver."""

    name: str
    method: str  # método de PeliasClient: geocode, reverse o autocomplete
    args: tuple[Any, ...]
    kwargs: dict[str, Any] = field(default_factory=dict)
    # Capas de las que debe haber al menos una feature; vacío = al menos una feature cualquiera
    required_layers: frozenset[str] = frozenset()

    @property
    def endpoint(self) -> str:
        return ENDPOINT_BY_METHOD[self.method]

    @property
    def params(self) -> dict[str, Any]:
        """Parámetros de la petición tal como los envía PeliasClient."""
        if self.method == "reverse":
            lat, lon = self.args
            return {"lat": lat, "lon": lon, **self.kwargs}
        return {"text": self.args[0], **self.kwargs}


CASES: list[Case] = [
    Case("toponimo", "geocode", ("Barcelona",), {"size": 5}, frozenset({"topo1"})),
    Case("toponimo_capas", "geocode", ("Montserrat",), {"layers": "topo1,topo2", "size": 2}),
    Case(
        "direccion",
        "geocode",
        ("Carrer Aragó 50, Barcelona",),
        {"layers": "address", "size": 2},
        frozenset({"address"}),
    ),
    Case("punto_km", "geocode", ("C-32 10",), {"layers": "pk", "size": 1}, frozenset({"pk"})),
    Case(
        "inversa_direccion",
        "reverse",
        (41.3851, 2.1734),
        {"layers": "address,pk", "size": 2, "boundary.circle.radius": 0.05},
        frozenset({"address"}),
    ),
    Case(
        "inversa_toponimo",
        "reverse",
        (41.6, 1.8),
        {"layers": "tops", "size": 2},
        frozenset({"tops"}),
    ),
    Case("autocompletado", "autocomplete", ("Barcel",), {"size": 2}),
]
