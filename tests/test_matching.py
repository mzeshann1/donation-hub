"""Unit tests for core.matching (eligibility, scoring, ranking)."""

from datetime import datetime, timedelta, timezone

import pytest

from core.matching import rank_candidates, is_eligible, waiting_days
from core.models import (
    DonationOffer,
    DonationRequest,
    RequestedItem,
    OfferStatus,
    RequestStatus,
    VerificationStatus,
)

NOW = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)


def an_offer(**changes):
    base = dict(
        offer_id="OF-1", category="bedding", item_name="blanket",
        total=5, available=5, reserved=0, collected=0, created_at=NOW,
    )
    base.update(changes)
    return DonationOffer(**base)


def a_request(request_id="R-1", item_id="RI-1", urgency=2, created_at=NOW,
              postcode_area="AB1", verification=VerificationStatus.VERIFIED,
              status=RequestStatus.OPEN, category="bedding", item_name="blanket",
              requested=3, fulfilled=0, variant=""):
    item = RequestedItem(
        requested_item_id=item_id, request_id=request_id, category=category,
        item_name=item_name, requested=requested, fulfilled=fulfilled, variant=variant,
    )
    return DonationRequest(
        request_id=request_id, case_reference="CASE", postcode_area=postcode_area,
        urgency=urgency, referral_source="council", created_at=created_at,
        verification=verification, status=status, items=[item],
    )


def test_single_eligible_candidate():
    result = rank_candidates(an_offer(), [a_request()], NOW)
    assert len(result) == 1
    assert result[0].line.requested_item_id == "RI-1"
    assert result[0].score == 2 * 10


def test_higher_urgency_ranks_first():
    low = a_request(request_id="R-1", item_id="RI-1", urgency=1)
    high = a_request(request_id="R-2", item_id="RI-2", urgency=3)
    result = rank_candidates(an_offer(), [low, high], NOW)
    assert [c.request.request_id for c in result] == ["R-2", "R-1"]


def test_score_tie_broken_by_waiting_days():
    a = a_request(request_id="R-1", item_id="RI-1", urgency=3, created_at=NOW - timedelta(days=5))
    b = a_request(request_id="R-2", item_id="RI-2", urgency=2, created_at=NOW - timedelta(days=15))
    result = rank_candidates(an_offer(), [a, b], NOW)  # both score 35; b waited longer
    assert [c.request.request_id for c in result] == ["R-2", "R-1"]


def test_full_tie_broken_by_numeric_id():
    r2 = a_request(request_id="R-2", item_id="RI-2")
    r10 = a_request(request_id="R-10", item_id="RI-10")
    result = rank_candidates(an_offer(), [r10, r2], NOW)  # identical score/waiting
    assert [c.request.request_id for c in result] == ["R-2", "R-10"]


def test_area_bonus_applied():
    result = rank_candidates(an_offer(), [a_request(postcode_area="AB1")], NOW, local_area="ab1")
    assert result[0].area_bonus == 5
    assert result[0].score == 2 * 10 + 0 + 5


def test_unverified_excluded():
    req = a_request(verification=VerificationStatus.UNVERIFIED)
    assert rank_candidates(an_offer(), [req], NOW) == []


def test_cancelled_and_fulfilled_excluded():
    cancelled = a_request(request_id="R-1", item_id="RI-1", status=RequestStatus.CANCELLED)
    fulfilled = a_request(request_id="R-2", item_id="RI-2", status=RequestStatus.FULFILLED,
                          requested=2, fulfilled=2)
    assert rank_candidates(an_offer(), [cancelled, fulfilled], NOW) == []


def test_variant_mismatch_excluded():
    offer = an_offer(variant="large")
    req = a_request(variant="small")
    assert rank_candidates(offer, [req], NOW) == []


def test_no_available_stock_returns_empty():
    offer = an_offer(available=0, reserved=5)
    assert rank_candidates(offer, [a_request()], NOW) == []


def test_partially_fulfilled_line_still_eligible():
    result = rank_candidates(an_offer(), [a_request(requested=3, fulfilled=1)], NOW)
    assert len(result) == 1
    assert result[0].line.outstanding == 2


def test_archived_offer_returns_empty():
    assert rank_candidates(an_offer(status=OfferStatus.ARCHIVED), [a_request()], NOW) == []


def test_expired_goods_offer_returns_empty():
    offer = an_offer(expiry_date=NOW - timedelta(days=1))
    assert rank_candidates(offer, [a_request()], NOW) == []


def test_waiting_days_never_negative():
    future = a_request(created_at=NOW + timedelta(days=3))
    assert waiting_days(future, NOW) == 0


def test_deterministic_repeat():
    reqs = [
        a_request(request_id="R-1", item_id="RI-1", urgency=2),
        a_request(request_id="R-2", item_id="RI-2", urgency=3),
        a_request(request_id="R-3", item_id="RI-3", urgency=1),
    ]
    first = [c.request.request_id for c in rank_candidates(an_offer(), reqs, NOW)]
    second = [c.request.request_id for c in rank_candidates(an_offer(), reqs, NOW)]
    assert first == second == ["R-2", "R-1", "R-3"]