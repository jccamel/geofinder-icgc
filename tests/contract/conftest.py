"""Fixtures de los tests de contrato con el ICGC.

El sondeo es síncrono (``asyncio.run``) y de sesión: pytest-asyncio 1.x exige
``loop_scope="session"`` para fixtures asíncronos de sesión, y así se evita. El cliente
de cada test es un fixture de función.
"""

import asyncio
from collections.abc import AsyncIterator

import pytest

from geofinder import PeliasClient
from geofinder.exceptions import (
    ServiceConnectionError,
    ServiceHTTPError,
    ServiceTimeoutError,
)

ICGC_URL = "https://eines.icgc.cat"


async def _probe() -> str | None:
    client = PeliasClient(ICGC_URL)
    try:
        await client.geocode("Barcelona", size=1)
    except (ServiceConnectionError, ServiceTimeoutError) as exc:
        return f"{type(exc).__name__}: {exc}"
    except ServiceHTTPError as exc:
        if exc.status_code is not None and exc.status_code >= 500:
            return f"HTTP {exc.status_code}: {exc}"
        # Un 4xx no es indisponibilidad sino cambio de contrato: lo informa cada test
        return None
    finally:
        await client.close()
    return None


@pytest.fixture(scope="session")
def icgc_unavailable() -> str | None:
    """None si el ICGC responde; si no, el motivo de la indisponibilidad."""
    return asyncio.run(_probe())


@pytest.fixture
async def icgc_client(icgc_unavailable: str | None) -> AsyncIterator[PeliasClient]:
    if icgc_unavailable is not None:
        pytest.fail(f"ICGC_NO_DISPONIBLE: {icgc_unavailable}", pytrace=False)
    client = PeliasClient(ICGC_URL)
    try:
        yield client
    finally:
        await client.close()
