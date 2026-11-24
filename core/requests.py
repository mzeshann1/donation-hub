"""Request service for the Community Donation Hub.

Create, find, list, verify and cancel multi-item support requests. Requests are
held in a plain list (loaded via storage); these functions read and change that
list. Reserving stock against a request's lines is the allocations service.
"""

from datetime import datetime, timezone

from core.models import DonationRequest, RequestedItem, RequestStatus, VerificationStatus
from core.validation import validate_request_input


class RequestError(Exception):
    """Raised when a request operation cannot be completed."""


def get_request(requests, request_id):
    """Return the request with this id, or raise RequestError if none matches."""
    for request in requests:
        if request.request_id == request_id:
            return request
    raise RequestError(f"No request with id {request_id}.")


def list_requests(requests, include_cancelled=False):
    """Return the requests, hiding cancelled ones unless include_cancelled is True."""
    if include_cancelled:
        return list(requests)
    return [request for request in requests if request.status != RequestStatus.CANCELLED]





def _next_request_id(requests):
    """Make the next R-<n> id as one more than the highest existing number."""
    numbers = [
        int(request.request_id.split("-")[1])
        for request in requests
        if request.request_id.startswith("R-")
    ]
    return f"R-{max(numbers, default=0) + 1}"


def _highest_item_number(requests):
    """Return the highest RI-<n> number used across all request lines (0 if none)."""
    numbers = [
        int(item.requested_item_id.split("-")[1])
        for request in requests
        for item in request.items
        if item.requested_item_id.startswith("RI-")
    ]
    return max(numbers, default=0)


def create_request(requests, case_reference, postcode_area, urgency, referral_source, lines, now=None):
    """Validate the input, build the request with its item lines, append it, return it."""
    clean = validate_request_input(case_reference, postcode_area, urgency, referral_source, lines)
    if now is None:
        now = datetime.now(timezone.utc)
    request_id = _next_request_id(requests)
    item_number = _highest_item_number(requests)
    items = []
    for line in clean["lines"]:
        item_number += 1
        items.append(
            RequestedItem(
                requested_item_id=f"RI-{item_number}",
                request_id=request_id,
                category=line["category"],
                item_name=line["item_name"],
                requested=line["requested"],
                variant=line["variant"],
            )
        )
    request = DonationRequest(
        request_id=request_id,
        case_reference=clean["case_reference"],
        postcode_area=clean["postcode_area"],
        urgency=clean["urgency"],
        referral_source=clean["referral_source"],
        created_at=now,
        items=items,
    )
    request.check_invariants()
    requests.append(request)
    return request





def verify_request(requests, request_id):
    """Mark a request as verified so it can receive reservations."""
    request = get_request(requests, request_id)
    request.verification = VerificationStatus.VERIFIED
    return request


def cancel_request(requests, request_id):
    """Mark a request cancelled so it takes no new allocations.

    Releasing any active reservations on its lines is handled by the allocations
    service; this function only sets the request's status.
    """
    request = get_request(requests, request_id)
    request.status = RequestStatus.CANCELLED
    return request