"""Transporte HTTP inyectable: protocolo, HttpxTransport y uso desde PeliasClient (US1)."""

import dataclasses

import httpx
import pytest

from geofinder import (
    ConfigurationError,
    HTTPTransport,
    HttpxTransport,
    PeliasClient,
    ServiceConnectionError,
    ServiceHTTPError,
    ServiceTimeoutError,
    TransportResponse,
)
from tests.fakes import RecordingTransport

BASE = "https://x.example"


# --- T002: protocolo y respuesta -------------------------------------------------------------


def test_transport_response_is_frozen_dataclass():
    r = TransportResponse(200, "{}", "https://x.example/a")
    assert (r.status_code, r.text, r.url) == (200, "{}", "https://x.example/a")
    with pytest.raises(dataclasses.FrozenInstanceError):
        r.status_code = 500  # type: ignore[misc]


def test_any_object_with_async_get_is_a_transport():
    assert isinstance(RecordingTransport(), HTTPTransport)
    assert not isinstance(object(), HTTPTransport)


# --- T004: HttpxTransport --------------------------------------------------------------------


class _FakeClient:
    def __init__(self, behaviour):
        self.behaviour = behaviour
        self.calls = []
        self.closed = False

    async def get(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.behaviour(args[0])

    async def aclose(self):
        self.closed = True


async def test_httpx_transport_passes_url_positionally_without_params():
    client = _FakeClient(lambda url: httpx.Response(200, text="ok", request=httpx.Request("GET", url)))
    t = HttpxTransport(client)  # type: ignore[arg-type]
    resp = await t.get("https://x.example/a?text=B", timeout=2.5)
    assert client.calls == [(("https://x.example/a?text=B",), {"timeout": 2.5})]
    assert resp == TransportResponse(200, "ok", "https://x.example/a?text=B")


async def test_httpx_transport_returns_non_2xx_status():
    client = _FakeClient(lambda url: httpx.Response(503, text="down", request=httpx.Request("GET", url)))
    resp = await HttpxTransport(client).get("https://x.example/a", timeout=1)  # type: ignore[arg-type]
    assert resp.status_code == 503 and resp.text == "down"


def _raiser(exc):
    def behaviour(url):
        raise exc
    return behaviour


@pytest.mark.parametrize(
    ("exc", "expected"),
    [
        (httpx.ReadTimeout("slow"), ServiceTimeoutError),
        (httpx.TimeoutException("slow"), ServiceTimeoutError),
        (httpx.ConnectError("down"), ServiceConnectionError),
        (httpx.NetworkError("reset"), ServiceConnectionError),
    ],
)
async def test_httpx_transport_translates_network_errors(exc, expected):
    with pytest.raises(expected) as info:
        await HttpxTransport(_FakeClient(_raiser(exc))).get(BASE, timeout=1)  # type: ignore[arg-type]
    assert info.value.__cause__ is exc


async def test_httpx_transport_translates_http_status_error():
    request = httpx.Request("GET", BASE)
    response = httpx.Response(502, text="bad gateway", request=request)
    exc = httpx.HTTPStatusError("502", request=request, response=response)
    with pytest.raises(ServiceHTTPError) as info:
        await HttpxTransport(_FakeClient(_raiser(exc))).get(BASE, timeout=1)  # type: ignore[arg-type]
    assert info.value.status_code == 502
    assert info.value.response_text == "bad gateway"


async def test_httpx_transport_lets_other_errors_through():
    exc = ValueError("raro")
    with pytest.raises(ValueError):
        await HttpxTransport(_FakeClient(_raiser(exc))).get(BASE, timeout=1)  # type: ignore[arg-type]


async def test_httpx_transport_looks_up_client_get_on_each_call():
    client = httpx.AsyncClient()
    t = HttpxTransport(client)

    async def fake_get(url, **kwargs):
        return httpx.Response(200, text="patched", request=httpx.Request("GET", url))

    client.get = fake_get  # type: ignore[method-assign]
    assert (await t.get(BASE, timeout=1)).text == "patched"
    await client.aclose()


# --- T005: construcción de URL y last_sent ---------------------------------------------------


async def test_url_is_built_like_httpx_params():
    t = RecordingTransport(lambda url: '{"features": []}')
    client = PeliasClient(BASE, transport=t)
    await client.geocode("Carrer Aragó 50, Barcelona", layers="address", size=None)
    expected = str(
        httpx.URL(
            BASE + "/geocodificador/cerca",
            params={"text": "Carrer Aragó 50, Barcelona", "layers": "address"},
        )
    )
    assert t.urls == [expected]
    assert t.calls[0][1] == client.timeout


async def test_last_sent_is_response_url_after_success():
    t = RecordingTransport(lambda url: TransportResponse(200, '{"features": []}', BASE + "/final"))
    client = PeliasClient(BASE, transport=t)
    await client.geocode("Barcelona")
    assert client.last_sent() == BASE + "/final"


async def test_last_sent_is_sent_url_after_failure():
    t = RecordingTransport(lambda url: TransportResponse(404, "nope", url))
    client = PeliasClient(BASE, transport=t, max_retries=0)
    with pytest.raises(ServiceHTTPError):
        await client.geocode("Barcelona")
    assert client.last_sent() == t.urls[0]
    assert "text=Barcelona" in client.last_sent()


# --- T006: inyección en PeliasClient ---------------------------------------------------------


async def test_all_calls_go_through_injected_transport():
    t = RecordingTransport()
    client = PeliasClient(BASE, transport=t)
    await client.geocode("Barcelona")
    await client.reverse(41.38, 2.17)
    await client.autocomplete("Barc")
    paths = [u.split("?")[0] for u in t.urls]
    assert paths == [
        BASE + "/geocodificador/cerca",
        BASE + "/geocodificador/invers",
        BASE + "/geocodificador/autocompletar",
    ]


async def test_injected_transport_is_not_owned_nor_closed():
    t = RecordingTransport()
    client = PeliasClient(BASE, transport=t)
    assert client.client is None
    assert client._owns_client is False
    await client.close()
    await client.close()
    assert t.closed is False
    await client.geocode("Barcelona")  # sigue usable
    assert len(t.calls) == 1


async def test_default_client_is_owned_httpx_client():
    client = PeliasClient(BASE)
    assert isinstance(client.client, httpx.AsyncClient)
    assert client._owns_client is True
    await client.close()
    assert client.client.is_closed


# --- T030: http_client y transport -----------------------------------------------------------


async def test_http_client_and_transport_together_is_configuration_error():
    async with httpx.AsyncClient() as c:
        with pytest.raises(ConfigurationError):
            PeliasClient(BASE, http_client=c, transport=RecordingTransport())


async def test_http_client_keeps_2_4_2_behaviour():
    async with httpx.AsyncClient() as c:
        client = PeliasClient(BASE, http_client=c)
        assert client.client is c
        assert client._owns_client is False
        await client.close()
        assert not c.is_closed
