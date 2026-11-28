import sys
from pathlib import Path

import pytest

# Añadir el directorio raíz al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from geofinder import GeoFinder


@pytest.mark.asyncio
async def test_parse_address_robustness():
    """Prueba el nuevo motor de parseo de direcciones con varios formatos."""
    gf = GeoFinder()

    # Lista de direcciones y los resultados esperados (municipio, tipo, calle, numero)
    test_cases = [
        ("Barcelona, Diagonal 100", ("Barcelona", None, "Diagonal", "100")),
        ("C/ Aragó 50, Barcelona", ("Barcelona", "C/", "Aragó", "50")),
        ("Gran Via 123, Barcelona", ("Barcelona", None, "Gran Via", "123")),
        ("Passeig de Gràcia s/n, Barcelona", ("Barcelona", None, "Passeig de Gràcia", "s/n")),
        ("Gran Via de les Corts Catalanes 585 Barcelona", ("Barcelona", None, "Gran Via de les Corts Catalanes", "585")),
        ("Balmes 123", ("", None, "Balmes", "123")),
        ("Av. Diagonal 640", ("", "Av.", "Diagonal", "640")),
        ("Carrer d'Aribau, 10, Barcelona", ("Barcelona", None, "Carrer d'Aribau", "10")),
    ]

    for text, expected in test_cases:
        result = gf._parse_address(text)
        assert result == expected, f"Fallo en: {text}. Esperado {expected}, obtenido {result}"

def _features(n, layer="topo1"):
    """Features con la forma real del ICGC (ver tests/fixtures/icgc/)."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [2.17 + i / 1000, 41.38]},
                "properties": {
                    "layer": layer,
                    "nom": f"Lloc {i}",
                    "etiqueta": f"Lloc {i}, Barcelona",
                    "municipi": "Barcelona",
                    "comarca": "Barcelonès",
                    "id_municipi": "080193",
                    "id_comarca": "13",
                    "addendum": {"id_tipus": 1, "tipus": "Cap de municipi"},
                },
            }
            for i in range(n)
        ],
    }


@pytest.mark.asyncio
async def test_find_with_size(pelias_mock):
    """Verifica que el parámetro size limita los resultados."""
    pelias_mock.add_response(json_data=_features(5))
    gf = GeoFinder()

    results_5 = await gf.find("Barcelona", size=5)
    assert len(results_5) <= 5

    results_1 = await gf.find("Barcelona", size=1)
    assert len(results_1) == 1

    await gf.close()

@pytest.mark.asyncio
async def test_response_performance_metadata(pelias_mock):
    """Verifica que GeoResponse incluye el tiempo de ejecución."""
    pelias_mock.add_response(json_data=_features(2))
    gf = GeoFinder()

    response = await gf.find_response("Montserrat")
    assert response.time_ms is not None
    assert response.time_ms > 0

    # También en find_reverse_response
    response_rev = await gf.find_reverse_response(2.17, 41.38, epsg=4326)
    assert response_rev.time_ms is not None

    await gf.close()
