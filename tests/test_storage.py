"""Unit tests for core.storage (JSON persistence)."""

import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from core.storage import (
    StorageError,
    load_offers,
    save_offers,
    load_requests,
    save_requests,
    load_allocations,
    save_allocations,
    write_shortage_csv,
)
from core.models import DonationOffer, RequestedItem, DonationRequest, Allocation

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
DEADLINE = NOW + timedelta(hours=48)


def sample_offer():
    return DonationOffer(
        offer_id="OF-1", category="bedding", item_name="blanket",
        total=5, available=3, reserved=2, collected=0, created_at=NOW,
    )


def sample_request():
    item = RequestedItem(
        requested_item_id="RI-1", request_id="R-1", category="bedding",
        item_name="blanket", requested=3, fulfilled=0,
    )
    return DonationRequest(
        request_id="R-1", case_reference="CASE-1", postcode_area="AB1",
        urgency=2, referral_source="council", created_at=NOW, items=[item],
    )


def sample_allocation():
    return Allocation(
        allocation_id="AL-1", offer_id="OF-1", requested_item_id="RI-1",
        reserved_original=5, reserved_remaining=5, created_at=NOW,
        expiry_deadline=DEADLINE,
    )


# round trips: save then load returns equal records

def test_offers_round_trip(tmp_path):
    path = str(tmp_path / "offers.json")
    offers = [sample_offer()]
    save_offers(path, offers)
    assert load_offers(path) == offers


def test_requests_round_trip(tmp_path):
    path = str(tmp_path / "requests.json")
    requests = [sample_request()]
    save_requests(path, requests)
    assert load_requests(path) == requests


def test_allocations_round_trip(tmp_path):
    path = str(tmp_path / "allocations.json")
    allocations = [sample_allocation()]
    save_allocations(path, allocations)
    assert load_allocations(path) == allocations


# first run, folder creation, overwrite

def test_load_missing_file_returns_empty(tmp_path):
    assert load_offers(str(tmp_path / "nope.json")) == []


def test_save_creates_file_and_folder(tmp_path):
    path = str(tmp_path / "data" / "offers.json")
    save_offers(path, [sample_offer()])
    assert os.path.exists(path)


def test_save_overwrites(tmp_path):
    path = str(tmp_path / "offers.json")
    save_offers(path, [sample_offer()])
    save_offers(path, [])
    assert load_offers(path) == []


# corrupt files are reported, not silently trusted

def test_load_malformed_json_raises(tmp_path):
    path = str(tmp_path / "offers.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{ not valid json")
    with pytest.raises(StorageError):
        load_offers(path)


def test_load_missing_field_raises(tmp_path):
    path = str(tmp_path / "offers.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump([{"offer_id": "OF-1"}], f)
    with pytest.raises(StorageError):
        load_offers(path)


def test_load_broken_invariant_raises(tmp_path):
    path = str(tmp_path / "offers.json")
    bad = {
        "offer_id": "OF-1", "category": "bedding", "item_name": "blanket",
        "total": 5, "available": 1, "reserved": 1, "collected": 1,
        "created_at": NOW.isoformat(), "variant": "", "expiry_date": None,
        "status": "active",
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump([bad], f)
    with pytest.raises(StorageError):
        load_offers(path)


def test_write_shortage_csv_round_trip(tmp_path):
    import csv
    rows = [
        {"category": "food", "item_name": "rice", "variant": "",
         "demand": 10, "available": 4, "reserved": 2, "shortage": 6},
        {"category": "clothing", "item_name": "coat", "variant": "adult",
         "demand": 3, "available": 3, "reserved": 0, "shortage": 0},
    ]
    path = tmp_path / "shortage.csv"
    assert write_shortage_csv(str(path), rows) == 2
    with open(path, newline="", encoding="utf-8") as f:
        back = list(csv.DictReader(f))
    assert [r["item_name"] for r in back] == ["rice", "coat"]
    assert back[0]["shortage"] == "6"




def test_offer_expiry_date_round_trip(tmp_path):
    path = str(tmp_path / "offers.json")
    offer = DonationOffer(
        offer_id="OF-1", category="food", item_name="milk",
        total=5, available=5, reserved=0, collected=0, created_at=NOW,
        expiry_date=NOW + timedelta(days=3),
    )
    save_offers(path, [offer])
    loaded = load_offers(path)
    assert loaded[0].expiry_date == NOW + timedelta(days=3)