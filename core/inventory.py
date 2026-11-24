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