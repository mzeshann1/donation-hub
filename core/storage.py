"""JSON persistence for the Community Donation Hub.

Loads and saves offers, requests and allocations as local JSON files. On load it
rebuilds the domain objects and checks their invariants; a missing file is treated
as an empty list (first run), and a corrupt file raises StorageError rather than
losing data. Saves are written to a temporary file first, then moved into place.
"""

import json
import os
import csv
from datetime import datetime
from core.models import Allocation, DonationOffer, DonationRequest, RequestedItem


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



def offer_to_dict(offer):
    return {
        "offer_id": offer.offer_id,
        "category": offer.category,
        "item_name": offer.item_name,
        "total": offer.total,
        "available": offer.available,
        "reserved": offer.reserved,
        "collected": offer.collected,
        "created_at": _to_iso(offer.created_at),
        "variant": offer.variant,
        "expiry_date": _to_iso(offer.expiry_date),
        "status": offer.status,
    }


def offer_from_dict(data):
    return DonationOffer(
        offer_id=data["offer_id"],
        category=data["category"],
        item_name=data["item_name"],
        total=data["total"],
        available=data["available"],
        reserved=data["reserved"],
        collected=data["collected"],
        created_at=_from_iso(data["created_at"]),
        variant=data["variant"],
        expiry_date=_from_iso(data["expiry_date"]),
        status=data["status"],
    )


def item_to_dict(item):
    return {
        "requested_item_id": item.requested_item_id,
        "request_id": item.request_id,
        "category": item.category,
        "item_name": item.item_name,
        "requested": item.requested,
        "variant": item.variant,
        "fulfilled": item.fulfilled,
    }


def item_from_dict(data):
    return RequestedItem(
        requested_item_id=data["requested_item_id"],
        request_id=data["request_id"],
        category=data["category"],
        item_name=data["item_name"],
        requested=data["requested"],
        variant=data["variant"],
        fulfilled=data["fulfilled"],
    )


def request_to_dict(request):
    return {
        "request_id": request.request_id,
        "case_reference": request.case_reference,
        "postcode_area": request.postcode_area,
        "urgency": request.urgency,
        "referral_source": request.referral_source,
        "created_at": _to_iso(request.created_at),
        "verification": request.verification,
        "status": request.status,
        "items": [item_to_dict(item) for item in request.items],
    }


def request_from_dict(data):
    return DonationRequest(
        request_id=data["request_id"],
        case_reference=data["case_reference"],
        postcode_area=data["postcode_area"],
        urgency=data["urgency"],
        referral_source=data["referral_source"],
        created_at=_from_iso(data["created_at"]),
        verification=data["verification"],
        status=data["status"],
        items=[item_from_dict(item) for item in data["items"]],
    )


def allocation_to_dict(allocation):
    return {
        "allocation_id": allocation.allocation_id,
        "offer_id": allocation.offer_id,
        "requested_item_id": allocation.requested_item_id,
        "reserved_original": allocation.reserved_original,
        "reserved_remaining": allocation.reserved_remaining,
        "created_at": _to_iso(allocation.created_at),
        "expiry_deadline": _to_iso(allocation.expiry_deadline),
        "collected": allocation.collected,
        "status": allocation.status,
        "updated_at": _to_iso(allocation.updated_at),
    }


def allocation_from_dict(data):
    return Allocation(
        allocation_id=data["allocation_id"],
        offer_id=data["offer_id"],
        requested_item_id=data["requested_item_id"],
        reserved_original=data["reserved_original"],
        reserved_remaining=data["reserved_remaining"],
        created_at=_from_iso(data["created_at"]),
        expiry_deadline=_from_iso(data["expiry_deadline"]),
        collected=data["collected"],
        status=data["status"],
        updated_at=_from_iso(data["updated_at"]),
    )




def _load_records(path, from_dict):
    """Rebuild and validate a list of records from a JSON file.

    A missing file gives an empty list (first run). Anything that cannot be
    rebuilt or that breaks an invariant raises StorageError, so a corrupt file
    is reported rather than silently trusted.
    """
    try:
        records = [from_dict(row) for row in _read_json(path, [])]
        for record in records:
            record.check_invariants()
    except (KeyError, TypeError, ValueError) as error:
        raise StorageError(f"Corrupt or incompatible data in {path}: {error}") from error
    return records


def load_offers(path):
    return _load_records(path, offer_from_dict)


def save_offers(path, offers):
    _write_json(path, [offer_to_dict(offer) for offer in offers])


def load_requests(path):
    return _load_records(path, request_from_dict)


def save_requests(path, requests):
    _write_json(path, [request_to_dict(request) for request in requests])


def load_allocations(path):
    return _load_records(path, allocation_from_dict)


def save_allocations(path, allocations):
    _write_json(path, [allocation_to_dict(allocation) for allocation in allocations])



SHORTAGE_CSV_COLUMNS = ["item_name", "category", "variant",
                        "demand", "available", "reserved", "shortage"]


def write_shortage_csv(path, rows):
    """
        Write shortage-report rows to a CSV file
    """
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    temp_path = path + ".tmp"
    with open(temp_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SHORTAGE_CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    os.replace(temp_path, path)
    return len(rows)