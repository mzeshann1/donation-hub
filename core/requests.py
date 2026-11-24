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