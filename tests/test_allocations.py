"""Unit tests for core.allocations (reserve, collect, release, expire)."""

from datetime import datetime, timedelta, timezone

import pytest

from core.inventory import create_offer
from core.requests import create_request, verify_request
from core.allocations import (
    AllocationError,
    reserve,
    collect,
    release,
    expire,
    release_request_reservations,
    active_reserved_for_line,
)
from core.models import AllocationStatus, RequestStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def make_world(offer_total=5, requested=5, verified=True):
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", offer_total, now=NOW)
    create_request(
        requests, "CASE-1", "AB1", 2, "council",
        lines=[{"category": "bedding", "item_name": "blanket", "requested": requested}],
        now=NOW,
    )
    if verified:
        verify_request(requests, "R-1")
    return offers, requests, allocations


def test_reserve_moves_stock_and_creates_allocation():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    alloc = reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    assert alloc.allocation_id == "AL-1"
    assert alloc.reserved_remaining == 3
    assert (offers[0].available, offers[0].reserved) == (2, 3)
    assert alloc.expiry_deadline == NOW + timedelta(hours=48)


def test_reserve_rejects_unverified_request():
    offers, requests, allocations = make_world(verified=False)
    with pytest.raises(AllocationError):
        reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)


def test_reserve_rejects_over_available():
    offers, requests, allocations = make_world(offer_total=2, requested=5)
    with pytest.raises(AllocationError):
        reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)


def test_reserve_rejects_over_outstanding():
    offers, requests, allocations = make_world(offer_total=10, requested=2)
    with pytest.raises(AllocationError):
        reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)


def test_reserve_cap_across_multiple_allocations():
    offers, requests, allocations = make_world(offer_total=10, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    with pytest.raises(AllocationError):
        reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    second = reserve(offers, requests, allocations, "OF-1", "RI-1", 2, now=NOW)
    assert second.allocation_id == "AL-2"
    assert active_reserved_for_line(allocations, "RI-1") == 5


def test_collect_partial_then_full():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    collect(offers, requests, allocations, "AL-1", 1, now=NOW)
    alloc, offer, line = allocations[0], offers[0], requests[0].items[0]
    assert alloc.status == AllocationStatus.PARTIALLY_COLLECTED
    assert (alloc.reserved_remaining, alloc.collected) == (3, 1)
    assert (offer.reserved, offer.collected, offer.available) == (3, 1, 1)
    assert line.fulfilled == 1
    assert requests[0].status == RequestStatus.PARTIALLY_FULFILLED
    collect(offers, requests, allocations, "AL-1", 3, now=NOW)
    assert alloc.status == AllocationStatus.COLLECTED
    assert alloc.reserved_remaining == 0
    assert line.fulfilled == 4


def test_collect_fulfils_request():
    offers, requests, allocations = make_world(offer_total=5, requested=3)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    collect(offers, requests, allocations, "AL-1", 3, now=NOW)
    assert requests[0].items[0].outstanding == 0
    assert requests[0].status == RequestStatus.FULFILLED


def test_collect_rejects_over_remaining():
    offers, requests, allocations = make_world()
    reserve(offers, requests, allocations, "OF-1", "RI-1", 2, now=NOW)
    with pytest.raises(AllocationError):
        collect(offers, requests, allocations, "AL-1", 3, now=NOW)


def test_release_returns_remaining_to_available():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    release(offers, allocations, "AL-1")
    assert allocations[0].status == AllocationStatus.RELEASED
    assert allocations[0].reserved_remaining == 0
    assert (offers[0].available, offers[0].reserved) == (5, 0)


def test_release_after_partial_collection():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    collect(offers, requests, allocations, "AL-1", 1, now=NOW)
    release(offers, allocations, "AL-1")
    alloc, offer = allocations[0], offers[0]
    assert alloc.status == AllocationStatus.RELEASED
    assert (alloc.collected, alloc.reserved_remaining) == (1, 0)
    assert (offer.available, offer.reserved, offer.collected) == (4, 0, 1)


def test_release_rejects_non_active():
    offers, requests, allocations = make_world(offer_total=5, requested=3)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3, now=NOW)
    collect(offers, requests, allocations, "AL-1", 3, now=NOW)
    with pytest.raises(AllocationError):
        release(offers, allocations, "AL-1")


def test_expire_releases_past_deadline():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    expired = expire(offers, allocations, NOW + timedelta(hours=49))
    assert len(expired) == 1
    assert allocations[0].status == AllocationStatus.RELEASED
    assert offers[0].available == 5


def test_expire_ignores_active_before_deadline():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    assert expire(offers, allocations, NOW + timedelta(hours=1)) == []
    assert allocations[0].status == AllocationStatus.RESERVED


def test_release_request_reservations_frees_stock():
    offers, requests, allocations = make_world(offer_total=5, requested=5)
    reserve(offers, requests, allocations, "OF-1", "RI-1", 4, now=NOW)
    released = release_request_reservations(offers, requests, allocations, "R-1")
    assert len(released) == 1
    assert offers[0].available == 5
    assert allocations[0].status == AllocationStatus.RELEASED