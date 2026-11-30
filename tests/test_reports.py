"""Unit tests for core.reports (shortage report)."""

from datetime import datetime, timezone, timedelta

from core.inventory import create_offer, archive_offer
from core.requests import create_request, verify_request, cancel_request
from core.allocations import reserve, collect
from core.reports import shortage_report, summary_report, expiring_offers

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_shortage_when_demand_exceeds_available():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 2, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 5}], now=NOW)
    row = shortage_report(offers, requests)[0]
    assert row["demand"] == 5
    assert row["available"] == 2
    assert row["shortage"] == 3


def test_no_shortage_when_supply_covers_demand():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 10, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 4}], now=NOW)
    assert shortage_report(offers, requests)[0]["shortage"] == 0


def test_reserved_shown_separately_not_as_available():
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 5}], now=NOW)
    verify_request(requests, "R-1")
    reserve(offers, requests, allocations, "OF-1", "RI-1", 2, now=NOW)
    row = shortage_report(offers, requests)[0]
    assert row["available"] == 3
    assert row["reserved"] == 2
    assert row["demand"] == 5
    assert row["shortage"] == 2


def test_cancelled_request_excluded_from_demand():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 1, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 5}], now=NOW)
    cancel_request(requests, "R-1")
    row = shortage_report(offers, requests)[0]
    assert row["demand"] == 0
    assert row["shortage"] == 0


def test_archived_offer_excluded_from_supply():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    archive_offer(offers, "OF-1")
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 3}], now=NOW)
    row = shortage_report(offers, requests)[0]
    assert row["available"] == 0
    assert row["demand"] == 3
    assert row["shortage"] == 3


def test_multiple_items_distinct_rows():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 2, now=NOW)
    create_offer(offers, "food", "beans", 1, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[
                       {"category": "bedding", "item_name": "blanket", "requested": 3},
                       {"category": "food", "item_name": "beans", "requested": 4},
                   ], now=NOW)
    rows = shortage_report(offers, requests)
    by_item = {(r["category"], r["item_name"]): r for r in rows}
    assert by_item[("bedding", "blanket")]["shortage"] == 1
    assert by_item[("food", "beans")]["shortage"] == 3





def test_summary_counts_and_totals():
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    create_offer(offers, "food", "beans", 3, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 4}], now=NOW)
    verify_request(requests, "R-1")
    reserve(offers, requests, allocations, "OF-1", "RI-1", 2, now=NOW)
    s = summary_report(offers, requests)
    assert s["offers_active"] == 2
    assert s["stock_available"] == 6
    assert s["stock_reserved"] == 2
    assert s["requests_open"] == 1
    assert s["outstanding_quantity"] == 4


def test_summary_excludes_archived_and_cancelled():
    offers, requests = [], []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    create_offer(offers, "food", "beans", 3, now=NOW)
    archive_offer(offers, "OF-2")
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 4}], now=NOW)
    cancel_request(requests, "R-1")
    s = summary_report(offers, requests)
    assert s["offers_active"] == 1
    assert s["stock_available"] == 5
    assert s["requests_open"] == 0
    assert s["requests_cancelled"] == 1
    assert s["outstanding_quantity"] == 0


def test_summary_counts_fulfilled():
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", 3, now=NOW)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 3}], now=NOW)
    verify_request(requests, "R-1")
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    collect(offers, requests, allocations, "AL-1", 3, now=NOW)
    s = summary_report(offers, requests)
    assert s["requests_fulfilled"] == 1
    assert s["requests_open"] == 0
    assert s["stock_collected"] == 3

def test_variant_ignored_so_blank_demand_matches_specific_supply():
    offers, requests = [], []
    create_offer(offers, "food", "beans", 5, "tinned", now=NOW)   # supply has a variant
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "food", "item_name": "beans", "requested": 5}], now=NOW)  # demand blank
    rows = shortage_report(offers, requests)
    by_item = {(r["category"], r["item_name"]): r for r in rows}
    row = by_item[("food", "beans")]
    assert row["available"] == 5
    assert row["demand"] == 5
    assert row["shortage"] == 0





def test_expiring_offers_flags_expired_and_expiring():
    offers = []
    create_offer(offers, "food", "milk", 5, now=NOW)    # OF-1 -> expired
    create_offer(offers, "food", "bread", 5, now=NOW)   # OF-2 -> expiring soon
    create_offer(offers, "food", "rice", 5, now=NOW)    # OF-3 -> fresh, ignored
    offers[0].expiry_date = NOW - timedelta(days=1)
    offers[1].expiry_date = NOW + timedelta(days=3)
    offers[2].expiry_date = NOW + timedelta(days=30)
    result = expiring_offers(offers, NOW, within_days=7)
    assert [r["offer_id"] for r in result["expired"]] == ["OF-1"]
    assert [r["offer_id"] for r in result["expiring"]] == ["OF-2"]


def test_expiring_ignores_non_food_and_missing_date():
    offers = []
    create_offer(offers, "hygiene", "soap", 5, now=NOW)  # non-food with a date -> ignored
    create_offer(offers, "food", "beans", 5, now=NOW)    # food, no date -> ignored
    offers[0].expiry_date = NOW - timedelta(days=1)
    result = expiring_offers(offers, NOW)
    assert result["expired"] == []
    assert result["expiring"] == []


def test_expiring_ignores_archived_and_fully_collected():
    offers, requests, allocations = [], [], []
    create_offer(offers, "food", "yogurt", 3, now=NOW)   # OF-1 -> archived
    create_offer(offers, "food", "cheese", 3, now=NOW)   # OF-2 -> fully collected
    offers[0].expiry_date = NOW - timedelta(days=1)
    offers[1].expiry_date = NOW - timedelta(days=1)
    archive_offer(offers, "OF-1")
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "food", "item_name": "cheese", "requested": 3}], now=NOW)
    verify_request(requests, "R-1")
    reserve(offers, requests, allocations, "OF-2", "RI-1", 3, now=NOW)
    collect(offers, requests, allocations, "AL-1", 3, now=NOW)
    result = expiring_offers(offers, NOW)
    assert result["expired"] == []
    assert result["expiring"] == []