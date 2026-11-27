"""Need-based matching for the Community Donation Hub.

Given an offer, rank the request lines it could help, best first. The score is a
transparent heuristic:

    priority_score = urgency * 10 + waiting_days + area_bonus

A line is eligible only if its request is verified and still active, it still has
outstanding need, and the item (category, name, variant) and stock are compatible.
Matching only proposes candidates; the coordinator confirms the actual allocation.
"""

from dataclasses import dataclass

from core.models import (
    DonationRequest,
    RequestedItem,
    OfferStatus,
    RequestStatus,
    VerificationStatus,
)

# The hub's own catchment area. A request in this postcode area gets a small
# ranking bonus (used as the default local_area in rank_candidates below).
# Change this one value to match the hub's real location.
HUB_LOCAL_AREA = "M1"


@dataclass
class Candidate:
    """One eligible request line for an offer, with its score breakdown."""
    request: DonationRequest
    line: RequestedItem
    score: int
    urgency: int
    waiting_days: int
    area_bonus: int


def _id_number(identifier):
    """Numeric part of an id like 'R-12' -> 12, for ascending numeric tie-breaks."""
    return int(identifier.split("-")[1])


def waiting_days(request, now):
    """Whole days since the request was created, never negative."""
    return max(0, (now - request.created_at).days)


def _area_bonus(request, local_area):
    """+5 when the request's postcode area matches the hub's local area, else 0."""
    if local_area and request.postcode_area.strip().upper() == local_area.strip().upper():
        return 5
    return 0


def _variant_compatible(offer, line):
    """Variants match when equal, or when either side leaves the variant blank."""
    offer_variant = offer.variant.strip().lower()
    line_variant = line.variant.strip().lower()
    if offer_variant == "" or line_variant == "":
        return True
    return offer_variant == line_variant


def is_eligible(offer, request, line):
    """True if this request line may be matched to the offer (item and state checks)."""
    if request.status in (RequestStatus.CANCELLED, RequestStatus.FULFILLED):
        return False
    if request.verification != VerificationStatus.VERIFIED:
        return False
    if line.outstanding <= 0:
        return False
    if offer.category != line.category:
        return False
    if offer.item_name.strip().lower() != line.item_name.strip().lower():
        return False
    return _variant_compatible(offer, line)


def rank_candidates(offer, requests, now, local_area=HUB_LOCAL_AREA):
    """Return the eligible candidates for an offer, best first.

    Deterministic order: score desc, waiting days desc, request id asc,
    requested-item id asc. Returns [] if the offer is archived, has no available
    stock, or its goods have expired.
    """
    if offer.status == OfferStatus.ARCHIVED:
        return []
    if offer.available <= 0:
        return []
    if offer.expiry_date is not None and offer.expiry_date <= now:
        return []

    candidates = []
    for request in requests:
        for line in request.items:
            if is_eligible(offer, request, line):
                days = waiting_days(request, now)
                bonus = _area_bonus(request, local_area)
                score = request.urgency * 10 + days + bonus
                candidates.append(
                    Candidate(request, line, score, request.urgency, days, bonus)
                )

    candidates.sort(
        key=lambda c: (
            -c.score,
            -c.waiting_days,
            _id_number(c.request.request_id),
            _id_number(c.line.requested_item_id),
        )
    )
    return candidates