"""PeliasClient: lo que la regresión de 1877113 quitó y lo que debe conservar (FR-006)."""

import httpx
import pytest

from geofinder import GeoFinder, PeliasClient, ServiceError


def test_timeout_kwarg_overrides_default():
    assert PeliasClient("https://x.example", timeout=0.05).timeout == 0.05
    assert PeliasClient("https://x.example", default_timeout=7).timeout == 7


async def test_missing_features_raises_service_error(monkeypatch):
    client = PeliasClient("https://x.example", max_retries=0)

    async def fake_get(url, *args, **kwargs):
        return httpx.Response(
            200, json={"type": "FeatureCollection"}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(client.client, "get", fake_get)
    with pytest.raises(ServiceError, match="features"):
        await client.geocode("Barcelona")
    await client.close()


def test_default_endpoints():
    client = PeliasClient("https://eines.icgc.cat")
    assert client.search_call == "/geocodificador/cerca"
    assert client.reverse_call == "/geocodificador/invers"
    assert client.autocomplete_call == "/geocodificador/autocompletar"
    assert GeoFinder()._icgc_url == "https://eines.icgc.cat"
