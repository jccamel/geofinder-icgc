"""Mide cómo se interpretan las direcciones con datos reales del ICGC (feature 005).

Uso::

    uv run --no-sync python scripts/evaluate_addresses.py streets

- ``streets`` (SC-006): analiza todas las calles y topónimos de Cataluña con ``parse_query``. Usa la
  API Territorial, no el geocodificador.

Termina con 1 si no se cumple el criterio de éxito y con 2 si no se ha podido medir.
"""

import argparse
import asyncio
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import httpx
from territorial import clean, download, full_name

ROOT = Path(__file__).resolve().parents[1]
# `uv run python scripts/...` solo pone scripts/ en sys.path
sys.path.insert(0, str(ROOT))

from geofinder import AddressQuery, parse_query  # noqa: E402
from geofinder.query import _parse_address  # noqa: E402

# =============================================================================
# streets: todas las calles y topónimos (SC-006)
# =============================================================================

# (texto, número, código postal), todas con municipio «Girona» (research R1)
FORMS: list[tuple[str, str, str | None]] = [
    ("{} 5, Girona", "5", None),
    ("Girona, {} 5", "5", None),
    ("{} 5 Girona", "5", None),
    ("{} 5 B, Girona", "5 B", None),
    ("{} 92, 17001 Girona", "92", "17001"),
    ("{} 92 17001 Girona", "92", "17001"),
]
MIN_STREETS = 0.99  # SC-006, primera forma


def is_baseline_address(text: str) -> bool:
    """Si la 3.1.0 lo trataba como dirección: ``_parse_address`` no ha cambiado desde entonces."""
    _, _, street, number = _parse_address(text)
    return bool(street and number)


def new_addresses(texts: Iterable[str]) -> list[str]:
    """Textos que pasan a ser direcciones y en la 3.1.0 no lo eran."""
    return sorted(
        t for t in texts if isinstance(parse_query(t), AddressQuery) and not is_baseline_address(t)
    )


def changed_addresses(texts: Iterable[str]) -> list[str]:
    """Direcciones de la 3.1.0 cuyos datos cambian (FR-013); ningún texto lleva código postal."""
    changed = []
    for text in texts:
        if is_baseline_address(text):
            q = parse_query(text)
            if isinstance(q, AddressQuery) and (
                (q.municipality, q.street_type, q.street, q.number) != _parse_address(text)
            ):
                changed.append(text)
    return sorted(changed)


def show(label: str, texts: list[str], total: int) -> None:
    examples = "; ".join(texts[:5])
    print(f"{label}: {len(texts)} de {total}" + (f" (p. ej. {examples})" if texts else ""))


async def evaluate_streets() -> int:
    records, names = await asyncio.gather(download("noms-carrer"), download("noms-geografics"))
    streets = Counter(full_name(r) for r in records if clean(r["nomvia"]))
    total = streets.total()

    print(f"{total} calles con nombre ({len(streets)} distintas)\n")
    print("| Texto | 3.1.0 | Ahora |\n|---|---|---|")
    ratios = []
    for form, number, postal_code in FORMS:
        before = now = 0
        for street, count in streets.items():
            text = form.format(street)
            municipality, _, old_street, old_number = _parse_address(text)
            before += count * ((old_street, old_number, municipality) == (street, number, "Girona"))
            q = parse_query(text)
            now += count * (
                isinstance(q, AddressQuery)
                and (q.street, q.number, q.municipality, q.postal_code)
                == (street, number, "Girona", postal_code)
            )
        ratios.append(now / total)
        print(f"| `{form.format('<calle>')}` | {before / total:.2%} | {now / total:.2%} |")

    toponyms = {clean(r["Toponim"]) for r in names}
    pairs = {f"{clean(r['Toponim'])}, {clean(r['NomMun1'])}" for r in names if clean(r["NomMun1"])}
    new_toponyms = new_addresses(toponyms)
    changed = changed_addresses(toponyms | pairs | set(streets))
    print("\nPasan a ser direcciones:")
    show("- topónimos", new_toponyms, len(toponyms))
    show("- pares «topónimo, municipio»", new_addresses(pairs), len(pairs))
    show("- calles sin portal", new_addresses(streets), len(streets))
    show("Direcciones de la 3.1.0 que cambian de datos", changed, len(toponyms | pairs))

    passed = ratios[0] >= MIN_STREETS and not new_toponyms and not changed
    print(f"\nSC-006: {'cumple' if passed else 'NO CUMPLE'}")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("streets", help="todas las calles y topónimos (SC-006)")
    parser.parse_args()
    try:
        return asyncio.run(evaluate_streets())
    except (httpx.HTTPError, ValueError) as e:
        print(f"No se ha podido medir. {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
