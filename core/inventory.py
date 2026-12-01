"""Offer inventory service for the Community Donation Hub.

Create, find, list, update and archive donation offers. Offers are held in a
plain list (loaded via storage); these functions read and change that list.
Stock movements from reservations and collections live in the allocations
service, not here.
"""

from datetime import datetime, timezone

from core.models import DonationOffer, OfferStatus
from core.validation import validate_offer_input, validate_category, validate_text, validate_expiry_date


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




def search_offers(offers, keyword="", category=None, include_archived=False):
    """Return offers whose item name, category or variant contains the keyword
    (case-insensitive), optionally restricted to one category.

    Archived offers are excluded unless include_archived is True. An empty keyword
    with no category returns the whole active list, so this also powers "show all".
    """
    results = list_offers(offers, include_archived=include_archived)
    text = keyword.strip().lower()
    if text:
        results = [offer for offer in results
                   if text in offer.item_name.lower()
                   or text in offer.category.lower()
                   or text in offer.variant.lower()]
    if category:
        results = [offer for offer in results
                   if offer.category.lower() == category.strip().lower()]
    return results




def _next_offer_id(offers):
    """Make the next OF-<n> id as one more than the highest existing number."""
    numbers = [
        int(offer.offer_id.split("-")[1])
        for offer in offers
        if offer.offer_id.startswith("OF-")
    ]
    return f"OF-{max(numbers, default=0) + 1}"


def create_offer(offers, category, item_name, total, variant="", now=None, expiry_date=None):
    """Validate the input, create a new offer (all stock available), append it, return it.

    expiry_date is optional (FR-26): a 'YYYY-MM-DD' string or None. It is only meaningful
    for perishable food; non-food and long-life food are simply left without one.
    """
    clean = validate_offer_input(category, item_name, total, variant)
    expiry = validate_expiry_date(expiry_date)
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
        expiry_date=expiry,
    )
    offer.check_invariants()
    offers.append(offer)
    return offer





def update_offer(offers, offer_id, category=None, item_name=None, variant=None):
    """Edit an offer's descriptive fields (not its quantities). Only given fields change.

    Blocked once stock has moved (any reserved or collected), so an offer that existing
    reservations or collections point at cannot have its item identity changed underneath them.
    """
    offer = get_offer(offers, offer_id)
    if offer.reserved > 0 or offer.collected > 0:
        raise InventoryError(
            f"Offer {offer_id} has reserved or collected stock; its item details cannot be edited."
        )
    if category is not None:
        offer.category = validate_category(category)
    if item_name is not None:
        offer.item_name = validate_text(item_name, "Item name")
    if variant is not None:
        offer.variant = variant.strip()
    return offer


def archive_offer(offers, offer_id):
    """Mark an offer archived so it takes no new allocations.

    Blocked while stock is still reserved (active reservations depend on it);
    release those first. Already-collected history is kept.
    """
    offer = get_offer(offers, offer_id)
    if offer.reserved > 0:
        raise InventoryError(
            f"Offer {offer_id} still has reserved stock; release reservations before archiving."
        )
    offer.status = OfferStatus.ARCHIVED
    return offer
    