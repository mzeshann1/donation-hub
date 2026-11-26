"""Allocation service for the Community Donation Hub.

Reserve stock from an offer against a request line, collect it (fully or in
parts), release it back, and expire reservations whose 48-hour deadline has
passed. Every operation keeps the quantity invariants true and is all-or-nothing:
if a validation fails, nothing changes.
"""

from datetime import datetime, timedelta, timezone

from core.models import Allocation, AllocationStatus, OfferStatus, RequestStatus
from core.matching import is_eligible

RESERVATION_HOURS = 48
_ACTIVE = (AllocationStatus.RESERVED, AllocationStatus.PARTIALLY_COLLECTED)


class AllocationError(Exception):
    """Raised when an allocation operation cannot be completed."""


def _get_offer(offers, offer_id):
    for offer in offers:
        if offer.offer_id == offer_id:
            return offer
    raise AllocationError(f"No offer with id {offer_id}.")


def _get_allocation(allocations, allocation_id):
    for allocation in allocations:
        if allocation.allocation_id == allocation_id:
            return allocation
    raise AllocationError(f"No allocation with id {allocation_id}.")


def _find_line(requests, requested_item_id):
    for request in requests:
        for line in request.items:
            if line.requested_item_id == requested_item_id:
                return request, line
    raise AllocationError(f"No requested item with id {requested_item_id}.")


def _next_allocation_id(allocations):
    numbers = [
        int(a.allocation_id.split("-")[1])
        for a in allocations
        if a.allocation_id.startswith("AL-")
    ]
    return f"AL-{max(numbers, default=0) + 1}"


def active_reserved_for_line(allocations, requested_item_id):
    """Sum of still-reserved quantity across a line's active allocations (D-013)."""
    return sum(
        a.reserved_remaining
        for a in allocations
        if a.requested_item_id == requested_item_id and a.status in _ACTIVE
    )


def _update_request_status(request):
    """Recompute a request's status from its lines (leaves a cancelled request alone)."""
    if request.status == RequestStatus.CANCELLED:
        return
    if all(line.outstanding == 0 for line in request.items):
        request.status = RequestStatus.FULFILLED
    elif any(line.fulfilled > 0 for line in request.items):
        request.status = RequestStatus.PARTIALLY_FULFILLED
    else:
        request.status = RequestStatus.OPEN


def reserve(offers, requests, allocations, offer_id, requested_item_id, quantity, now=None):
    """Reserve `quantity` from an offer against a request line (all-or-nothing)."""
    offer = _get_offer(offers, offer_id)
    request, line = _find_line(requests, requested_item_id)
    if not request.is_reservable:
        raise AllocationError(f"Request {request.request_id} must be verified and active to reserve.")
    if offer.status == OfferStatus.ARCHIVED:
        raise AllocationError(f"Offer {offer.offer_id} is archived and cannot take new reservations.")
    if not is_eligible(offer, request, line):
        raise AllocationError("This offer is not compatible with that request line "
                              "(check item category, name and variant).")
    if not isinstance(quantity, int) or quantity < 1:
        raise AllocationError("Reserved quantity must be a whole number of at least 1.")
    if quantity > offer.available:
        raise AllocationError("Not enough available stock on the offer.")
    unmet = line.outstanding - active_reserved_for_line(allocations, requested_item_id)
    if quantity > unmet:
        raise AllocationError("Reservation exceeds the line's unmet, unreserved need.")
    if now is None:
        now = datetime.now(timezone.utc)
    allocation = Allocation(
        allocation_id=_next_allocation_id(allocations),
        offer_id=offer.offer_id,
        requested_item_id=requested_item_id,
        reserved_original=quantity,
        reserved_remaining=quantity,
        created_at=now,
        expiry_deadline=now + timedelta(hours=RESERVATION_HOURS),
    )
    offer.available -= quantity
    offer.reserved += quantity
    offer.check_invariants()
    allocation.check_invariants()
    allocations.append(allocation)
    return allocation


def collect(offers, requests, allocations, allocation_id, quantity, now=None):
    """Collect `quantity` from an active reservation; updates offer, line and statuses."""
    allocation = _get_allocation(allocations, allocation_id)
    if allocation.status not in _ACTIVE:
        raise AllocationError("Only an active reservation can be collected.")
    if not isinstance(quantity, int) or quantity < 1:
        raise AllocationError("Collected quantity must be a whole number of at least 1.")
    if quantity > allocation.reserved_remaining:
        raise AllocationError("Collected quantity exceeds the reserved remaining.")
    offer = _get_offer(offers, allocation.offer_id)
    request, line = _find_line(requests, allocation.requested_item_id)
    allocation.reserved_remaining -= quantity
    allocation.collected += quantity
    offer.reserved -= quantity
    offer.collected += quantity
    line.fulfilled += quantity
    allocation.updated_at = now
    if allocation.reserved_remaining == 0:
        allocation.status = AllocationStatus.COLLECTED
    else:
        allocation.status = AllocationStatus.PARTIALLY_COLLECTED
    _update_request_status(request)
    offer.check_invariants()
    line.check_invariants()
    allocation.check_invariants()
    request.check_invariants()
    return allocation


def release(offers, allocations, allocation_id):
    """Return an active reservation's remaining reserved stock to the offer."""
    allocation = _get_allocation(allocations, allocation_id)
    if allocation.status not in _ACTIVE:
        raise AllocationError("Only an active reservation can be released.")
    offer = _get_offer(offers, allocation.offer_id)
    returned = allocation.reserved_remaining
    offer.reserved -= returned
    offer.available += returned
    allocation.reserved_remaining = 0
    allocation.status = AllocationStatus.RELEASED
    offer.check_invariants()
    allocation.check_invariants()
    return allocation


def expire(offers, allocations, now):
    """Release every active reservation whose deadline has passed; return those released."""
    expired = []
    for allocation in list(allocations):
        if allocation.status in _ACTIVE and allocation.expiry_deadline <= now:
            release(offers, allocations, allocation.allocation_id)
            expired.append(allocation)
    return expired


def release_request_reservations(offers, requests, allocations, request_id):
    """Release all active reservations on a request's lines (used when cancelling, FR-21)."""
    request = None
    for candidate in requests:
        if candidate.request_id == request_id:
            request = candidate
            break
    if request is None:
        raise AllocationError(f"No request with id {request_id}.")
    line_ids = {line.requested_item_id for line in request.items}
    released = []
    for allocation in list(allocations):
        if allocation.requested_item_id in line_ids and allocation.status in _ACTIVE:
            release(offers, allocations, allocation.allocation_id)
            released.append(allocation)
    return released