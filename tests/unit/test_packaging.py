"""El paquete es solo la librería: sin servidor MCP, comando ni dependencias de servidor.

Feature 004 (FR-001–FR-003, FR-006). Lee los metadatos del paquete instalado (``uv run``
sincroniza la instalación editable con ``pyproject.toml``); sin red y válido en Python 3.10.
"""

import importlib.metadata
import importlib.resources
import importlib.util

import pytest

SERVER_PACKAGES = ("fastmcp", "fastapi")


@pytest.fixture(scope="module")
def dist() -> importlib.metadata.Distribution:
    return importlib.metadata.distribution("geofinder-icgc")


def test_extras(dist):
    # Las herramientas de desarrollo y documentación van en [dependency-groups], no en extras
    # (constitución VII, MEJORAS D8): solo quedan los extras que necesita un usuario.
    assert set(dist.metadata.get_all("Provides-Extra") or []) == {"gdal", "pyproj", "all"}


def test_sin_dependencias_de_servidor(dist):
    requires = [r.lower() for r in dist.requires or []]
    assert not [r for r in requires if r.startswith(SERVER_PACKAGES)]


def test_sin_comandos(dist):
    assert list(dist.entry_points) == []


def test_keywords_y_classifiers(dist):
    keywords = {k.strip().lower() for k in (dist.metadata.get("Keywords") or "").split(",")}
    assert not keywords & {"mcp", "fastapi"}
    assert "Framework :: FastAPI" not in (dist.metadata.get_all("Classifier") or [])


def test_sin_modulo_del_servidor():
    assert importlib.util.find_spec("geofinder.mcp_server") is None


def test_distribuye_los_tipos(dist):
    # Sin py.typed (PEP 561), mypy ignora las anotaciones de la librería en el proyecto del usuario
    assert importlib.resources.files("geofinder").joinpath("py.typed").is_file()
    assert "Typing :: Typed" in (dist.metadata.get_all("Classifier") or [])
