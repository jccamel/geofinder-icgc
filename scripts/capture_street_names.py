"""Captura los tipos de vía y una muestra de calles del ICGC (feature 005, research R3 y R7).

Uso: ``uv run --no-sync python scripts/capture_street_names.py``

Descarga todas las vías de la API Territorial (no usa el geocodificador) y escribe
``tests/fixtures/carrers.json`` con:

- ``types``: todos los tipos de vía no vacíos.
- ``streets``: 200 vías ``{type, link, name}``, repartidas según los signos de su nombre.

La selección es determinista: con los mismos datos de origen sale el mismo fichero, salvo la fecha.
No escribe nada si la descarga está incompleta o falta algún grupo.
"""

import asyncio
import datetime
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import httpx
from territorial import URL, clean, download

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tests" / "fixtures" / "carrers.json"

SOURCE = "Institut Cartogràfic i Geològic de Catalunya (ICGC), API Territorial"


class Street(NamedTuple):
    type: str
    link: str
    name: str


# Los signos que admite el patrón de direcciones (research R2). Deja fuera los nombres con
# comillas, paréntesis, comas y otros signos sueltos de los datos de origen (`*`, `\`, `+`).
SUPPORTED = re.compile(r"[\w\s./'’·•-]+")

# Los grupos se eligen en este orden, del menos al más frecuente, y no se solapan.
GROUPS: list[tuple[str, int, Callable[[str], bool]]] = [
    ("punto volado", 40, lambda text: "·" in text or "•" in text),
    ("guion", 50, lambda text: "-" in text),
    ("apóstrofo", 60, lambda text: "'" in text or "’" in text),
    ("sin signos", 50, lambda text: re.fullmatch(r"[\w\s]+", text) is not None),
]


def is_eligible(street: Street) -> bool:
    """Descarta las vías que el análisis no reconoce a propósito.

    Un nombre acabado en cifra («Olimpíada de 1992») no se distingue de una dirección con su
    portal (guardas de research R4).
    """
    return (
        bool(street.type and street.name)
        and SUPPORTED.fullmatch(" ".join(street)) is not None
        and not street.name.split()[-1][0].isdigit()
    )


def spread(items: list[Street], count: int) -> list[Street]:
    """``count`` elementos a intervalos regulares."""
    return [items[i * len(items) // count] for i in range(count)]


def select_streets(streets: set[Street]) -> list[Street]:
    """Muestra ordenada con las cantidades de ``GROUPS``."""
    remaining = {street for street in streets if is_eligible(street)}
    selected: set[Street] = set()
    for label, count, matches in GROUPS:
        candidates = sorted(s for s in remaining - selected if matches(" ".join(s)))
        if len(candidates) < count:
            raise ValueError(f"Solo hay {len(candidates)} vías de «{label}» y hacen falta {count}")
        selected.update(spread(candidates, count))
    return sorted(selected)


async def main() -> int:
    try:
        records = await download("noms-carrer")
        streets = {
            Street(clean(r["tipvia"]), clean(r["nexevia"]), clean(r["nomvia"])) for r in records
        }
        sample = select_streets(streets)
    except (httpx.HTTPError, ValueError) as e:
        print(f"{type(e).__name__}: {e}\nNo se ha escrito la fixture.", file=sys.stderr)
        return 1

    types = sorted({street.type for street in streets if street.type})
    fixture = {
        "_captured": {
            "date": datetime.date.today().isoformat(),
            "url": URL.format(collection="noms-carrer"),
            "source": SOURCE,
        },
        "types": types,
        "streets": [street._asdict() for street in sample],
    }
    OUTPUT.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)}: {len(types)} tipos, {len(sample)} vías de {len(records)}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
