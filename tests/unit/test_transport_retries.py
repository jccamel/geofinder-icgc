"""Errores y reintentos iguales con cualquier transporte (US2, research R5 y R6)."""

import time

import pytest

from geofinder import (
    ConfigurationError,
    PeliasClient,
    ServiceConnectionError,
    ServiceError,
    ServiceHTTPError,
    ServiceTimeoutError,
    TransportResponse,
)
from tests.fakes import RecordingTransport

BASE = "https://x.example"


def _client(handler, **kwargs):
    t = RecordingTransport(handler, delay=kwargs.pop("delay", 0.0))
    kwargs.setdefault("retry_base_delay", 0.001)
    kwargs.setdefault("retry_max_delay", 0.002)
    return PeliasClient(BASE, transport=t, **kwargs), t


def _raise(exc):
    def handler(url):
        raise exc
    return handler


# --- T014: tabla R5 fila a fila --------------------------------------------------------------


async def test_timeout_is_retried_then_service_timeout_error():
    client, t = _client(_raise(ServiceTimeoutError("lento")), max_retries=2)
    with pytest.raises(ServiceTimeoutError, match=r"Timeout después de 5s \(3 intentos\)"):
        await client.geocode("Barcelona")
    assert len(t.calls) == 3


async def test_connection_error_is_retried_then_service_connection_error():
    exc = ServiceConnectionError("caída", details={"error_type": "ConnectError"})
    client, t = _client(_raise(exc), max_retries=2)
    with pytest.raises(ServiceConnectionError, match=r"Error de conexión \(ConnectError\) tras 3 intentos"):
        await client.geocode("Barcelona")
    assert len(t.calls) == 3


@pytest.mark.parametrize(
    "handler",
    [
        lambda url: TransportResponse(503, "down", url),
        _raise(ServiceHTTPError("503", status_code=503, response_text="down")),
    ],
    ids=["devuelto", "lanzado"],
)
async def test_5xx_retried_when_enabled(handler):
    client, t = _client(handler, max_retries=2)
    with pytest.raises(ServiceHTTPError) as info:
        await client.geocode("Barcelona")
    assert len(t.calls) == 3
    assert info.value.status_code == 503
    assert info.value.response_text == "down"
    assert "tras 3 intentos" in info.value.message


async def test_5xx_not_retried_when_disabled():
    client, t = _client(lambda url: TransportResponse(502, "bad", url), max_retries=2, retry_on_5xx=False)
    with pytest.raises(ServiceHTTPError, match="Error HTTP 502"):
        await client.geocode("Barcelona")
    assert len(t.calls) == 1


@pytest.mark.parametrize(
    "handler",
    [
        lambda url: TransportResponse(404, "no", url),
        _raise(ServiceHTTPError("404", status_code=404, response_text="no")),
    ],
    ids=["devuelto", "lanzado"],
)
async def test_4xx_not_retried(handler):
    client, t = _client(handler, max_retries=3)
    with pytest.raises(ServiceHTTPError) as info:
        await client.geocode("Barcelona")
    assert len(t.calls) == 1
    assert (info.value.status_code, info.value.response_text) == (404, "no")


async def test_other_service_error_propagates_unchanged():
    original = ServiceError("definitivo")
    client, t = _client(_raise(original), max_retries=3)
    with pytest.raises(ServiceError) as info:
        await client.geocode("Barcelona")
    assert info.value is original
    assert len(t.calls) == 1


async def test_unknown_exception_wrapped_and_not_retried():
    original = RuntimeError("host_not_allowed")
    client, t = _client(_raise(original), max_retries=3)
    with pytest.raises(ServiceError, match="Error en la petición: host_not_allowed") as info:
        await client.geocode("Barcelona")
    assert type(info.value) is ServiceError
    assert info.value.__cause__ is original
    assert len(t.calls) == 1


@pytest.mark.parametrize(
    ("body", "match"),
    [("<html>", "Error parseando JSON"), ('{"type": "FeatureCollection"}', "features")],
)
async def test_bad_body_not_retried(body, match):
    client, t = _client(lambda url: body, max_retries=3)
    with pytest.raises(ServiceError, match=match):
        await client.geocode("Barcelona")
    assert len(t.calls) == 1


# --- T015: max_retries=0 ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "handler",
    [
        _raise(ServiceTimeoutError("t")),
        _raise(ServiceConnectionError("c")),
        lambda url: TransportResponse(500, "", url),
    ],
)
async def test_max_retries_zero_means_one_attempt(handler):
    client, t = _client(handler, max_retries=0)
    with pytest.raises(ServiceError):
        await client.geocode("Barcelona")
    assert len(t.calls) == 1


# --- T016: presupuesto en PeliasClient -------------------------------------------------------


async def test_budget_stops_retries():
    client, t = _client(
        _raise(ServiceConnectionError("c")),
        max_retries=50,
        retry_base_delay=0.05,
        retry_max_delay=0.05,
        total_timeout=0.3,
    )
    start = time.monotonic()
    with pytest.raises(ServiceTimeoutError, match="Presupuesto de tiempo agotado"):
        await client.geocode("Barcelona")
    assert time.monotonic() - start <= 0.8
    assert 1 < len(t.calls) < 51


async def test_budget_cuts_transport_that_ignores_timeout():
    client, t = _client(lambda url: '{"features": []}', delay=5, total_timeout=0.3)
    start = time.monotonic()
    with pytest.raises(ServiceTimeoutError):
        await client.geocode("Barcelona")
    assert time.monotonic() - start <= 0.8


async def test_each_attempt_gets_at_most_remaining_time():
    client, t = _client(
        _raise(ServiceTimeoutError("t")), max_retries=3, timeout=10, total_timeout=0.5
    )
    with pytest.raises(ServiceTimeoutError):
        await client.geocode("Barcelona")
    assert all(timeout <= 0.5 for _, timeout in t.calls)


async def test_backoff_longer_than_remaining_is_not_awaited():
    client, t = _client(
        _raise(ServiceConnectionError("c")),
        max_retries=3,
        retry_base_delay=5,
        retry_max_delay=5,
        total_timeout=0.3,
    )
    start = time.monotonic()
    with pytest.raises(ServiceTimeoutError):
        await client.geocode("Barcelona")
    assert time.monotonic() - start < 0.2
    assert len(t.calls) == 1


async def test_without_budget_behaviour_is_unchanged():
    client, t = _client(lambda url: '{"features": []}', delay=0.05)
    assert await client.geocode("Barcelona") == {"features": []}
    assert t.calls[0][1] == client.timeout


@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_budget_is_configuration_error(value):
    with pytest.raises(ConfigurationError):
        PeliasClient(BASE, total_timeout=value)
