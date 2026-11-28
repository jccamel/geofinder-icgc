"""utils.logging se importa en Python 3.10 y emite timestamps en UTC (FR-007)."""

import json
import logging


def test_logging_module_imports():
    import geofinder.utils.logging  # noqa: F401  (en 3.10 fallaba con ImportError)


def test_json_formatter_timestamp_is_utc():
    from geofinder.utils.logging import StructuredJSONFormatter

    record = logging.LogRecord("t", logging.INFO, __file__, 1, "hola", None, None)
    payload = json.loads(StructuredJSONFormatter().format(record))

    assert payload["timestamp"].endswith(("+00:00", "Z"))
