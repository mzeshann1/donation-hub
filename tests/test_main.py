"""Tests for the app wiring in main.py (data load/save round-trip)."""

from datetime import datetime, timezone

import main
from core.inventory import create_offer

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_save_and_load_round_trip(tmp_path):
    data_dir = str(tmp_path)
    offers, requests, allocs = [], [], []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    main.save_all(offers, requests, allocs, data_dir)
    loaded_offers, loaded_requests, loaded_allocs = main.load_all(data_dir)
    assert len(loaded_offers) == 1
    assert loaded_offers[0].offer_id == "OF-1"
    assert loaded_requests == []
    assert loaded_allocs == []


def test_load_missing_data_dir_is_empty(tmp_path):
    offers, requests, allocs = main.load_all(str(tmp_path / "nope"))
    assert (offers, requests, allocs) == ([], [], [])