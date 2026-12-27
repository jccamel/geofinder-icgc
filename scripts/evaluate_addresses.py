"""Mide cómo se interpretan las direcciones con datos reales del ICGC (feature 005).

Uso::

    uv run --no-sync python scripts/evaluate_addresses.py streets
    uv run --no-sync python scripts/evaluate_addresses.py live --baseline 3.1.0

- ``streets`` (SC-006): analiza todas las calles y topónimos de Cataluña con ``parse_query``. Usa la
  API Territorial, no el geocodificador.
- ``live`` (SC-004): busca 50 direcciones reales en el geocodificador con la versión local y con la
  publicada que indique ``--baseline``, que ``uv`` instala en un entorno aparte.

Termina con 1 si no se cumple el criterio de éxito y con 2 si no se ha podido medir.
"""

import argparse
import asyncio
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple

import httpx
from territorial import clean, download, full_name, sample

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


# =============================================================================
# live: direcciones reales en el geocodificador (SC-004)
# =============================================================================

PER_GROUP = 10
MIN_LIVE = 0.95

# Se ejecuta igual con la versión local y con la publicada. Lee {url, queries} y escribe la versión
# y el primer resultado de cada búsqueda. Una consulta es un texto (find) o una lista (find_address).
# Los errores no se capturan: con el servicio a medias, la medición no vale.
WORKER = """
import asyncio, json, sys
import geofinder

async def main(url, queries):
    gf = geofinder.GeoFinder(icgc_url=url, timeout=15, cache_size=0)
    limit = asyncio.Semaphore(3)

    async def first(query):
        async with limit:
            search = gf.find(query) if isinstance(query, str) else gf.find_address(*query)
            results = await search
        if not results:
            return None
        r = results[0]
        return {"nom": r.nom, "municipi": r.nomMunicipi, "portal": getattr(r, "portal", None)}

    try:
        found = await asyncio.gather(*(first(q) for q in queries))
    finally:
        await gf.close()
    print(json.dumps({"version": geofinder.__version__, "results": found}))

asyncio.run(main(**json.load(sys.stdin)))
"""


class Address(NamedTuple):
    street: str
    number: str
    municipality: str
    postal_code: str


class Group(NamedTuple):
    label: str
    matches: Callable[[Address], bool]
    text: str


# Se eligen en este orden y no se solapan. «Sin signos» comprueba que nada empeora.
GROUPS = [
    Group("letra en el portal", lambda a: " " in a.number, "{0.street} {0.number}, {0.municipality}"),
    Group("guion o ela geminada", lambda a: re.search("[-·]", a.street) is not None, "{0.street} {0.number}, {0.municipality}"),
    Group("apóstrofo", lambda a: "'" in a.street, "{0.street} {0.number}, {0.municipality}"),
    Group("código postal", lambda a: True, "{0.street} {0.number}, {0.postal_code} {0.municipality}"),
    Group("sin signos", lambda a: re.fullmatch(r"[\w\s]+", a.street) is not None, "{0.street} {0.number}, {0.municipality}"),
]


class NotMeasured(Exception):
    """No se ha podido medir: el servicio o la versión de referencia no están disponibles."""


def to_address(record: dict[str, Any]) -> Address | None:
    """Dirección con portal simple o con una letra, y un nombre de calle que se pueda analizar."""
    street, letter = full_name(record), clean(record["comini"])
    if (
        not clean(record["nomvia"])
        or not re.fullmatch(r"[\w\s./'·-]+", street)
        or street.split()[-1][0].isdigit()
        or not record["numini"]
        or record["numfi"]
        or not re.fullmatch("[A-Z]?", letter)
        or not record["codpostal"]
    ):
        return None
    return Address(
        street,
        f"{record['numini']} {letter}".strip(),
        clean(record["nommuni"]),
        f"{record['codpostal']:05d}",
    )


def select_addresses(pages: list[list[dict[str, Any]]]) -> list[tuple[Group, Address]]:
    """``PER_GROUP`` direcciones por grupo, cada una de una calle y, si se puede, de una página."""
    candidates = [[a for r in page if (a := to_address(r))] for page in pages]
    used: set[tuple[str, str]] = set()
    selected = []
    for group in GROUPS:
        found: list[Address] = []
        while len(found) < PER_GROUP:
            before = len(found)
            for page in candidates:
                address = next(
                    (a for a in page if (a.street, a.municipality) not in used and group.matches(a)),
                    None,
                )
                if address and len(found) < PER_GROUP:
                    used.add((address.street, address.municipality))
                    found.append(address)
            if len(found) == before:
                raise NotMeasured(f"Solo hay {before} direcciones de «{group.label}» en la muestra")
        selected += [(group, address) for address in found]
    return selected


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).split())


def is_expected_street(address: Address, result: dict[str, Any] | None) -> bool:
    """El resultado es de esa calle, no de otra que empiece igual, y de ese municipio."""
    if result is None or fold(result["municipi"] or "") != fold(address.municipality):
        return False
    return re.match(rf"{re.escape(fold(address.street))}(?:\s\d|,|$)", fold(result["nom"])) is not None


def run_worker(command: list[str], cwd: Path, payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        [*command, "-c", WORKER], cwd=cwd, input=json.dumps(payload), capture_output=True, text=True
    )
    if process.returncode:
        raise NotMeasured(process.stderr.strip()[-1500:])
    result: dict[str, Any] = json.loads(process.stdout)
    return result


def run_local(payload: dict[str, Any]) -> dict[str, Any]:
    return run_worker([sys.executable], ROOT, payload)


def run_published(version: str, payload: dict[str, Any]) -> dict[str, Any]:
    package = f"geofinder-icgc=={version}"
    command = ["uv", "run", "--isolated", "--no-project", "--with", package, "python"]
    # Fuera del repositorio: si no, se importaría el paquete local
    with tempfile.TemporaryDirectory() as directory:
        result = run_worker(command, Path(directory), payload)
    if result["version"] != version:
        raise NotMeasured(f"Se esperaba la {version} y se ha ejecutado la {result['version']}")
    return result


def check_service(url: str) -> None:
    try:
        response = httpx.get(
            f"{url}/geocodificador/cerca", params={"text": "Barcelona", "size": 1}, timeout=20
        )
    except httpx.HTTPError as e:
        raise NotMeasured(f"El geocodificador no responde: {type(e).__name__}: {e}") from e
    if response.status_code != 200:
        raise NotMeasured(f"El geocodificador responde HTTP {response.status_code}")


async def evaluate_live(baseline: str, url: str) -> int:
    check_service(url)
    run_published(baseline, {"url": url, "queries": []})  # que exista, antes de descargar nada

    selected = select_addresses(await sample("adreces", pages=30, size=200))
    payload = {"url": url, "queries": [group.text.format(address) for group, address in selected]}
    now = run_local(payload)["results"]
    before = run_published(baseline, payload)["results"]

    rows = list(zip(selected, payload["queries"], before, now, strict=True))
    print(f"| Grupo | Calle y municipio, {baseline} | Ahora | Portal, {baseline} | Ahora |")
    print("|---|---|---|---|---|")
    worse = []
    total = 0
    for group in GROUPS:
        group_rows = [(a, old, new) for (g, a), _, old, new in rows if g is group]
        streets = [
            sum(is_expected_street(a, r[i]) for a, *r in group_rows) for i in (0, 1)
        ]
        numbers = [
            sum(is_expected_street(a, r[i]) and r[i]["portal"] == a.number for a, *r in group_rows)
            for i in (0, 1)
        ]
        total += streets[1]
        if streets[1] < streets[0]:
            worse.append(group.label)
        print(f"| {group.label} | {streets[0]} | {streets[1]} | {numbers[0]} | {numbers[1]} |")

    print("\nFallos de la versión local:")
    for (_, address), text, _, new in rows:
        if not is_expected_street(address, new):
            print(f"- {text} → {new and new['nom']}")

    # research R8.2: find_address envía el número tal cual, así que permite comparar las dos formas
    lettered = [address for group, address in selected if group is GROUPS[0]]
    print("\nPortal con letra encontrado, según cómo se envía:")
    for form, separator in (("1 B", " "), ("1B", "")):
        queries = [[a.municipality, None, a.street, a.number.replace(" ", separator)] for a in lettered]
        found = run_local({"url": url, "queries": queries})["results"]
        hits = sum(
            is_expected_street(a, r) and r["portal"] == a.number
            for a, r in zip(lettered, found, strict=True)
        )
        print(f"- «{form}»: {hits} de {len(lettered)}")

    passed = total / len(rows) >= MIN_LIVE and not worse
    print(f"\nSC-004: {'cumple' if passed else 'NO CUMPLE'} ({total} de {len(rows)})")
    if worse:
        print(f"Peor que la {baseline}: {', '.join(worse)}. No publicar (tasks.md, T032).")
    return 0 if passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("streets", help="todas las calles y topónimos (SC-006)")
    live = modes.add_parser("live", help="50 direcciones en el geocodificador (SC-004)")
    live.add_argument("--baseline", required=True, help="versión publicada con la que comparar")
    live.add_argument("--url", default="https://eines.icgc.cat", help="geocodificador")
    args = parser.parse_args()
    try:
        if args.mode == "streets":
            return asyncio.run(evaluate_streets())
        return asyncio.run(evaluate_live(args.baseline, args.url))
    except (NotMeasured, httpx.HTTPError, ValueError) as e:
        print(f"No se ha podido medir. {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
