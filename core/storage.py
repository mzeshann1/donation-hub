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