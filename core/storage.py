"""JSON persistence for the Community Donation Hub.

Loads and saves offers, requests and allocations as local JSON files. On load it
rebuilds the domain objects and checks their invariants; a missing file is treated
as an empty list (first run), and a corrupt file raises StorageError rather than
losing data. Saves are written to a temporary file first, then moved into place.
"""

import json
import os
from datetime import datetime


class StorageError(Exception):
    """Raised when a data file cannot be read, parsed, or trusted."""


def _to_iso(value):
    """Turn a datetime into an ISO-8601 string for storage (None stays None)."""
    if value is None:
        return None
    return value.isoformat()


def _from_iso(value):
    """Turn a stored ISO-8601 string back into a datetime (None stays None)."""
    if value is None:
        return None
    return datetime.fromisoformat(value)



def _read_json(path, default):
    """Read a JSON file. A missing file returns `default` (first run);
    a corrupt file raises StorageError instead of losing data."""
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as error:
        raise StorageError(f"Could not read {path}: {error}") from error


def _write_json(path, data):
    """Write JSON safely: write to a temporary file first, then replace the
    real file, so a crash mid-write cannot corrupt existing data."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    temp_path = path + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(temp_path, path)