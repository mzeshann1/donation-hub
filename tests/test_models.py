"""Unit tests for core.models.

Each record's check_invariants() is tested on its own. Cross-record rules
(reservation caps, collection/release across offer+line) belong to the service
modules and are tested there, not here.
"""

from datetime import datetime, timedelta, timezone

import pytest

from core.models import (
    InvariantError,
    DonationOffer,
    RequestedItem,
    DonationRequest,
    Allocation,
    VerificationStatus,
    RequestStatus,
    AllocationStatus,
)

# Fixed times so tests never depend on the real clock.
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
DEADLINE = NOW + timedelta(hours=48)


# Small builders that return a valid record; pass keywords to change a field.

def an_offer(**changes):
    values = dict(
        offer_id="OF-1", category="bedding", item_name="blanket",
        total=5, available=3, reserved=2, collected=0, created_at=NOW,
    )
    values.update(changes)
    return DonationOffer(**values)


def an_item(**changes):
    values = dict(
        requested_item_id="RI-1", request_id="R-1", category="bedding",
        item_name="blanket", requested=3, fulfilled=0,
    )
    values.update(changes)
    return RequestedItem(**values)


def a_request(**changes):
    values = dict(
        request_id="R-1", case_reference="CASE-1", postcode_area="AB1",
        urgency=2, referral_source="council", created_at=NOW,
    )
    values.update(changes)
    return DonationRequest(**values)


def an_allocation(**changes):
    values = dict(
        allocation_id="AL-1", offer_id="OF-1", requested_item_id="RI-1",
        reserved_original=5, reserved_remaining=5, created_at=NOW,
        expiry_deadline=DEADLINE, collected=0, status=AllocationStatus.RESERVED,
    )
    values.update(changes)
    return Allocation(**values)


# DonationOffer

def test_offer_valid_passes():
    an_offer().check_invariants()

def test_offer_zero_stock_valid():
    an_offer(total=0, available=0, reserved=0, collected=0).check_invariants()

def test_offer_total_mismatch_raises():
    with pytest.raises(InvariantError):
        an_offer(total=5, available=3, reserved=1, collected=0).check_invariants()

def test_offer_negative_quantity_raises():
    with pytest.raises(InvariantError):
        an_offer(total=0, available=-1, reserved=1, collected=0).check_invariants()


# RequestedItem

def test_item_valid_passes():
    an_item().check_invariants()

def test_item_outstanding_values():
    assert an_item(requested=3, fulfilled=0).outstanding == 3
    assert an_item(requested=3, fulfilled=1).outstanding == 2
    assert an_item(requested=2, fulfilled=2).outstanding == 0

def test_item_fulfilled_exceeds_requested_raises():
    with pytest.raises(InvariantError):
        an_item(requested=2, fulfilled=3).check_invariants()

def test_item_negative_requested_raises():
    with pytest.raises(InvariantError):
        an_item(requested=-1).check_invariants()


# DonationRequest

def test_request_valid_passes():
    a_request(items=[an_item()]).check_invariants()

def test_request_empty_items_valid():
    a_request(items=[]).check_invariants()

def test_request_urgency_too_low_raises():
    with pytest.raises(InvariantError):
        a_request(urgency=0).check_invariants()

def test_request_urgency_too_high_raises():
    with pytest.raises(InvariantError):
        a_request(urgency=4).check_invariants()

def test_request_line_belongs_to_other_request_raises():
    stray = an_item(request_id="R-OTHER")
    with pytest.raises(InvariantError):
        a_request(request_id="R-1", items=[stray]).check_invariants()

def test_request_bad_line_propagates_error():
    bad = an_item(request_id="R-1", requested=1, fulfilled=5)
    with pytest.raises(InvariantError):
        a_request(request_id="R-1", items=[bad]).check_invariants()

def test_request_fulfilled_with_all_lines_met_valid():
    done = an_item(requested=2, fulfilled=2)
    a_request(status=RequestStatus.FULFILLED, items=[done]).check_invariants()

def test_request_fulfilled_with_outstanding_line_raises():
    unmet = an_item(requested=2, fulfilled=1)
    with pytest.raises(InvariantError):
        a_request(status=RequestStatus.FULFILLED, items=[unmet]).check_invariants()


# DonationRequest.is_reservable

def test_reservable_when_verified_and_open():
    r = a_request(verification=VerificationStatus.VERIFIED, status=RequestStatus.OPEN)
    assert r.is_reservable is True

def test_not_reservable_when_unverified():
    r = a_request(verification=VerificationStatus.UNVERIFIED, status=RequestStatus.OPEN)
    assert r.is_reservable is False

def test_not_reservable_when_cancelled():
    r = a_request(verification=VerificationStatus.VERIFIED, status=RequestStatus.CANCELLED)
    assert r.is_reservable is False

def test_not_reservable_when_fulfilled():
    r = a_request(verification=VerificationStatus.VERIFIED, status=RequestStatus.FULFILLED)
    assert r.is_reservable is False


# Allocation - valid states

def test_allocation_reserved_valid():
    an_allocation(reserved_original=5, reserved_remaining=5, collected=0,
                  status=AllocationStatus.RESERVED).check_invariants()

def test_allocation_partially_collected_valid():
    an_allocation(reserved_original=5, reserved_remaining=3, collected=2,
                  status=AllocationStatus.PARTIALLY_COLLECTED).check_invariants()

def test_allocation_collected_valid():
    an_allocation(reserved_original=5, reserved_remaining=0, collected=5,
                  status=AllocationStatus.COLLECTED).check_invariants()

def test_allocation_released_valid():
    an_allocation(reserved_original=5, reserved_remaining=0, collected=0,
                  status=AllocationStatus.RELEASED).check_invariants()

def test_allocation_released_after_partial_collection_valid():
    an_allocation(reserved_original=5, reserved_remaining=0, collected=2,
                  status=AllocationStatus.RELEASED).check_invariants()


# Allocation - bad numbers

def test_allocation_remaining_more_than_original_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=3, reserved_remaining=5, collected=0,
                      status=AllocationStatus.RESERVED).check_invariants()

def test_allocation_collected_plus_remaining_too_big_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=5, reserved_remaining=3, collected=3,
                      status=AllocationStatus.PARTIALLY_COLLECTED).check_invariants()

def test_allocation_reserve_zero_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=0, reserved_remaining=0, collected=0,
                      status=AllocationStatus.RELEASED).check_invariants()


# Allocation - status does not match the numbers

def test_allocation_reserved_but_some_collected_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=5, reserved_remaining=3, collected=2,
                      status=AllocationStatus.RESERVED).check_invariants()

def test_allocation_collected_but_remaining_left_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=5, reserved_remaining=2, collected=3,
                      status=AllocationStatus.COLLECTED).check_invariants()

def test_allocation_released_but_remaining_left_raises():
    with pytest.raises(InvariantError):
        an_allocation(reserved_original=5, reserved_remaining=2, collected=0,
                      status=AllocationStatus.RELEASED).check_invariants()