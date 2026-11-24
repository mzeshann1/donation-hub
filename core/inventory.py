"""Offer inventory service for the Community Donation Hub.

Create, find, list, update and archive donation offers. Offers are held in a
plain list (loaded via storage); these functions read and change that list.
Stock movements from reservations and collections live in the allocations
service, not here.
"""

from datetime import datetime, timezone

from core.models import DonationOffer, OfferStatus
from core.validation import validate_offer_input, validate_category, validate_text


class InventoryError(Exception):
    """Raised when an offer operation cannot be completed."""


def get_offer(offers, offer_id):
    """Return the offer with this id, or raise InventoryError if none matches."""
    for offer in offers:
        if offer.offer_id == offer_id:
            return offer
    raise InventoryError(f"No offer with id {offer_id}.")


def list_offers(offers, include_archived=False):
    """Return the offers, hiding archived ones unless include_archived is True."""
    if include_archived:
        return list(offers)
    return [offer for offer in offers if offer.status != OfferStatus.ARCHIVED]





def _next_offer_id(offers):
    """Make the next OF-<n> id as one more than the highest existing number."""
    numbers = [
        int(offer.offer_id.split("-")[1])
        for offer in offers
        if offer.offer_id.startswith("OF-")
    ]
    return f"OF-{max(numbers, default=0) + 1}"


def create_offer(offers, category, item_name, total, variant="", now=None):
    """Validate the input, create a new offer (all stock available), append it, return it."""
    clean = validate_offer_input(category, item_name, total, variant)
    if now is None:
        now = datetime.now(timezone.utc)
    offer = DonationOffer(
        offer_id=_next_offer_id(offers),
        category=clean["category"],
        item_name=clean["item_name"],
        total=clean["total"],
        available=clean["total"],
        reserved=0,
        collected=0,
        created_at=now,
        variant=clean["variant"],
    )
    offer.check_invariants()
    offers.append(offer)
    return offer