"""Unit tests for core.inventory (offer CRUD)."""

from datetime import datetime, timezone

import pytest

from core.inventory import (
    InventoryError,
    get_offer,
    list_offers,
    create_offer,
    update_offer,
    archive_offer,
)
from core.validation import ValidationError
from core.models import OfferStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_create_offer_sets_all_stock_available():
    offers = []
    offer = create_offer(offers, "bedding", "blanket", 5, now=NOW)
    assert offer.offer_id == "OF-1"
    assert (offer.total, offer.available, offer.reserved, offer.collected) == (5, 5, 0, 0)
    assert offers == [offer]


def test_create_offer_gives_sequential_ids():
    offers = []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    second = create_offer(offers, "food", "beans", 2, now=NOW)
    assert second.offer_id == "OF-2"


def test_create_offer_invalid_input_raises():
    with pytest.raises(ValidationError):
        create_offer([], "bedding", "blanket", 0, now=NOW)


def test_get_offer_found_and_missing():
    offers = []
    offer = create_offer(offers, "bedding", "blanket", 5, now=NOW)
    assert get_offer(offers, "OF-1") is offer
    with pytest.raises(InventoryError):
        get_offer(offers, "OF-99")


def test_list_offers_hides_archived_by_default():
    offers = []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    create_offer(offers, "food", "beans", 2, now=NOW)
    archive_offer(offers, "OF-2")
    assert [o.offer_id for o in list_offers(offers)] == ["OF-1"]
    assert len(list_offers(offers, include_archived=True)) == 2


def test_update_offer_changes_fields():
    offers = []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    updated = update_offer(offers, "OF-1", category="food", item_name="  Beans ", variant=" L ")
    assert updated.category == "food"
    assert updated.item_name == "Beans"
    assert updated.variant == "L"


def test_update_offer_invalid_category_raises():
    offers = []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    with pytest.raises(ValidationError):
        update_offer(offers, "OF-1", category="weapons")


def test_update_offer_unknown_id_raises():
    with pytest.raises(InventoryError):
        update_offer([], "OF-1", category="food")


def test_archive_offer_sets_status():
    offers = []
    create_offer(offers, "bedding", "blanket", 5, now=NOW)
    archived = archive_offer(offers, "OF-1")
    assert archived.status == OfferStatus.ARCHIVED


def test_archive_offer_blocked_when_reserved():
    offers = []
    offer = create_offer(offers, "bedding", "blanket", 5, now=NOW)
    offer.reserved = 2
    offer.available = 3
    with pytest.raises(InventoryError):
        archive_offer(offers, "OF-1")


def test_archive_offer_unknown_id_raises():
    with pytest.raises(InventoryError):
        archive_offer([], "OF-1")