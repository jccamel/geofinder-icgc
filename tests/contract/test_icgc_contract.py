"""Contrato con el servicio real del ICGC (FR-015–FR-017, SC-007).

Se ejecuta con ``uv run pytest --integration -m contract``; semanalmente en contract.yml.
Comprueba estructura, tipos y campos; nunca orden, número exacto ni valores concretos.
"""

from collections import Counter
from typing import Any

import pytest

from geofinder import PeliasClient
from geofinder.exceptions import ServiceHTTPError
from tests.contract.cases import CASES, SEARCH, Case
from tests.contract.schema import validate_response

pytestmark = [pytest.mark.integration, pytest.mark.contract]


async def call_case(client: PeliasClient, case: Case) -> Any:
    """Ejecuta el caso; un HTTP 4xx es cambio de contrato (endpoint renombrado, etc.)."""
    try:
        return await getattr(client, case.method)(*case.args, **case.kwargs)
    except ServiceHTTPError as exc:
        if exc.status_code is not None and 400 <= exc.status_code < 500:
            pytest.fail(
                f"CONTRATO: {case.endpoint} {case.name}: HTTP {exc.status_code}", pytrace=False
            )
        raise


@pytest.mark.parametrize("case", CASES, ids=[c.name for c in CASES])
async def test_icgc_contract(icgc_client: PeliasClient, case: Case) -> None:
    data = await call_case(icgc_client, case)
    errors = validate_response(data, case.endpoint, case.name, case.required_layers)
    assert not errors, "\n".join(errors)


# Comportamiento actual del servicio que la librería da por hecho (MEJORAS.md B8–B12).

async def test_observation_toponym_layers_in_search(icgc_client: PeliasClient) -> None:
    case = Case("capas_cerca", "geocode", ("Barcelona",), {"layers": "tops"})
    data = await call_case(icgc_client, case)
    # Hasta diciembre de 2026 devolvía 0 features; la librería pide topo1/topo2, que valen siempre
    assert data["features"], (
        f"CONTRATO: {SEARCH} capas_cerca: layers=tops no devuelve features; "
        "lo admitía desde el 2026-12-15"
    )


async def test_observation_size_is_per_layer(icgc_client: PeliasClient) -> None:
    case = Case("size_por_capa", "geocode", ("Barcelona",), {"size": 1})
    data = await call_case(icgc_client, case)
    per_layer = Counter(f["properties"]["layer"] for f in data["features"])
    assert per_layer and max(per_layer.values()) <= 1, (
        f"CONTRATO: {SEARCH} size_por_capa: size=1 devuelve {dict(per_layer)}; "
        "se esperaba como mucho 1 feature por capa"
    )


# Lo que la librería promete sobre el servicio real (feature 003, SC-001, SC-002).


async def test_geofinder_municipio_primero_y_size_maximo(icgc_client: PeliasClient) -> None:
    from geofinder import GeoFinder

    async with GeoFinder(cache_size=0) as gf:
        first = (await gf.find("Barcelona"))[0]
        assert (first.nom, first.idTipus) == ("Barcelona", 1), (
            f"CONTRATO: {SEARCH} municipio_primero: find('Barcelona')[0] es "
            f"{first.nom!r} (idTipus={first.idTipus}); el ICGC ya no marca el municipio como "
            "topo1 con id_tipus 1"
        )
        assert len(await gf.autocomplete("Barc", size=5)) <= 5
