"""Domain models for the Community Donation Hub.

This module defines the four record types used across the app and the quantity
rules that must stay true for each one:

    DonationOffer    a batch of stock of one item
    DonationRequest  a support request with one or more item lines
    RequestedItem    a single line inside a request
    Allocation       a reservation linking one offer to one request line

These classes only hold data and check their own numbers. Reserving,
collecting and releasing stock is done later in the service modules.
"""

from dataclasses import dataclass, field
from datetime import datetime


class InvariantError(ValueError):
    """Raised when a record's quantities or status do not add up."""


def _not_negative(name, value):
    if value < 0:
        raise InvariantError(f"{name} cannot be negative (got {value}).")


# Status values kept as named constants so we don't scatter plain strings.

class OfferStatus:
    ACTIVE = "active"
    ARCHIVED = "archived"


class VerificationStatus:
    UNVERIFIED = "unverified"
    VERIFIED = "verified"


class RequestStatus:
    OPEN = "open"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class AllocationStatus:
    RESERVED = "reserved"
    PARTIALLY_COLLECTED = "partially_collected"
    COLLECTED = "collected"
    RELEASED = "released"


@dataclass
class DonationOffer:
    """A batch of donated stock for one item.

    total is the batch size and must always equal available + reserved + collected.
    """
    offer_id: str
    category: str
    item_name: str
    total: int
    available: int
    reserved: int
    collected: int
    created_at: datetime
    variant: str = ""
    expiry_date: datetime | None = None
    status: str = OfferStatus.ACTIVE

    def check_invariants(self):
        _not_negative("total", self.total)
        _not_negative("available", self.available)
        _not_negative("reserved", self.reserved)
        _not_negative("collected", self.collected)
        if self.total != self.available + self.reserved + self.collected:
            raise InvariantError(
                f"Offer {self.offer_id}: total must equal available + reserved + collected."
            )


@dataclass
class RequestedItem:
    """One line of a request. outstanding = requested - fulfilled."""
    requested_item_id: str
    request_id: str
    category: str
    item_name: str
    requested: int
    variant: str = ""
    fulfilled: int = 0

    @property
    def outstanding(self):
        return self.requested - self.fulfilled

    def check_invariants(self):
        _not_negative("requested", self.requested)
        _not_negative("fulfilled", self.fulfilled)
        if self.fulfilled > self.requested:
            raise InvariantError(
                f"Item {self.requested_item_id}: fulfilled cannot exceed requested."
            )


@dataclass
class DonationRequest:
    """A support request made up of one or more item lines."""
    request_id: str
    case_reference: str
    postcode_area: str
    urgency: int
    referral_source: str
    created_at: datetime
    verification: str = VerificationStatus.UNVERIFIED
    status: str = RequestStatus.OPEN
    items: list = field(default_factory=list)   # a list of RequestedItem

    @property
    def is_reservable(self):
        # Only a verified request that is still active can take reservations.
        return (
            self.verification == VerificationStatus.VERIFIED
            and self.status not in (RequestStatus.CANCELLED, RequestStatus.FULFILLED)
        )

    def check_invariants(self):
        if self.urgency not in (1, 2, 3):
            raise InvariantError(
                f"Request {self.request_id}: urgency must be 1, 2 or 3."
            )
        for item in self.items:
            if item.request_id != self.request_id:
                raise InvariantError(
                    f"Request {self.request_id}: a line belongs to a different request."
                )
            item.check_invariants()
        # A request may only be 'fulfilled' once every line is fully met.
        if self.status == RequestStatus.FULFILLED:
            for item in self.items:
                if item.outstanding > 0:
                    raise InvariantError(
                        f"Request {self.request_id}: marked fulfilled but a line is still outstanding."
                    )


@dataclass
class Allocation:
    """A reservation linking one offer to one request line."""
    allocation_id: str
    offer_id: str
    requested_item_id: str
    reserved_original: int
    reserved_remaining: int
    created_at: datetime
    expiry_deadline: datetime
    collected: int = 0
    status: str = AllocationStatus.RESERVED
    updated_at: datetime | None = None

    def check_invariants(self):
        _not_negative("reserved_original", self.reserved_original)
        _not_negative("reserved_remaining", self.reserved_remaining)
        _not_negative("collected", self.collected)
        if self.reserved_original < 1:
            raise InvariantError(
                f"Allocation {self.allocation_id}: must reserve at least 1."
            )
        if self.reserved_remaining > self.reserved_original:
            raise InvariantError(
                f"Allocation {self.allocation_id}: remaining is more than first reserved."
            )
        if self.collected + self.reserved_remaining > self.reserved_original:
            raise InvariantError(
                f"Allocation {self.allocation_id}: collected plus remaining exceeds reserved."
            )
        self._check_status()

    def _check_status(self):
        original = self.reserved_original
        remaining = self.reserved_remaining
        collected = self.collected
        if self.status == AllocationStatus.RESERVED:
            ok = collected == 0 and remaining == original
        elif self.status == AllocationStatus.PARTIALLY_COLLECTED:
            ok = collected > 0 and remaining > 0 and collected + remaining == original
        elif self.status == AllocationStatus.COLLECTED:
            ok = remaining == 0 and collected == original
        elif self.status == AllocationStatus.RELEASED:
            ok = remaining == 0 and collected < original
        else:
            raise InvariantError(
                f"Allocation {self.allocation_id}: unknown status '{self.status}'."
            )
        if not ok:
            raise InvariantError(
                f"Allocation {self.allocation_id}: quantities do not match status '{self.status}'."
            )