"""Descarga de la API Territorial del ICGC, común a los scripts de captura y evaluación.

No usa el geocodificador: es otro servicio (``api.icgc.cat``).
"""

import asyncio
from collections.abc import Iterable
from typing import Any

import httpx

URL = "https://api.icgc.cat/territorial/collections/{collection}/items"
PAGE_SIZE = 5000
MAX_CONCURRENT = 3


async def _pages(collection: str, offsets: Iterable[int], size: int) -> list[dict[str, Any]]:
    limit = asyncio.Semaphore(MAX_CONCURRENT)

    async with httpx.AsyncClient(timeout=90) as client:

        async def page(offset: int) -> dict[str, Any]:
            params: dict[str, str | int] = {
                "f": "json",
                "skipgeometry": "true",
                "limit": size,
                "offset": offset,
            }
            async with limit:
                response = await client.get(URL.format(collection=collection), params=params)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
            return data

        return await asyncio.gather(*(page(offset) for offset in offsets))


async def download(collection: str) -> list[dict[str, Any]]:
    """Propiedades de toda la colección, comprobando que no falta ni se repite ningún elemento."""
    [first] = await _pages(collection, [0], PAGE_SIZE)
    total = first["numberMatched"]
    rest = await _pages(collection, range(PAGE_SIZE, total, PAGE_SIZE), PAGE_SIZE)

    features = [feature for data in (first, *rest) for feature in data["features"]]
    unique = len({feature["id"] for feature in features})
    if not len(features) == unique == total:
        raise ValueError(
            f"{collection}: descarga incompleta ({total} elementos, {len(features)} recibidos, "
            f"{unique} distintos)"
        )
    return [feature["properties"] for feature in features]


async def sample(collection: str, pages: int, size: int) -> list[list[dict[str, Any]]]:
    """Propiedades de ``pages`` páginas repartidas a intervalos regulares por la colección."""
    [first] = await _pages(collection, [0], 1)
    offsets = [i * first["numberMatched"] // pages for i in range(pages)]
    return [
        [feature["properties"] for feature in data["features"]]
        for data in await _pages(collection, offsets, size)
    ]


def clean(value: str | None) -> str:
    """Junta los espacios. El ICGC usa ``" "`` para los campos en blanco."""
    return " ".join((value or "").split())


def full_name(record: dict[str, Any]) -> str:
    """«Carrer» + «de l'» + «Acàcia» → «Carrer de l'Acàcia»."""
    street_type, link, name = (clean(record[k]) for k in ("tipvia", "nexevia", "nomvia"))
    separator = "" if not link or link.endswith("'") else " "
    return f"{street_type} {link}{separator}{name}".strip()
