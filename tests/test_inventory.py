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
    search_offers,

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




def test_search_offers_by_keyword_matches_name_category_and_variant():
    offers = []
    create_offer(offers, "food", "baked beans", 10, "tinned", now=NOW)
    create_offer(offers, "food", "rice", 5, now=NOW)
    create_offer(offers, "clothing", "winter coat", 3, "adult", now=NOW)
    assert [o.item_name for o in search_offers(offers, keyword="bean")] == ["baked beans"]
    assert {o.item_name for o in search_offers(offers, keyword="food")} == {"baked beans", "rice"}
    assert [o.item_name for o in search_offers(offers, keyword="tinned")] == ["baked beans"]
    assert [o.item_name for o in search_offers(offers, keyword="COAT")] == ["winter coat"]


def test_search_offers_category_filter_and_blank_returns_all():
    offers = []
    create_offer(offers, "food", "rice", 5, now=NOW)
    create_offer(offers, "clothing", "coat", 3, now=NOW)
    assert [o.item_name for o in search_offers(offers, category="clothing")] == ["coat"]
    assert len(search_offers(offers)) == 2


def test_search_offers_excludes_archived_unless_requested():
    offers = []
    create_offer(offers, "food", "rice", 5, now=NOW)
    pasta = create_offer(offers, "food", "pasta", 4, now=NOW)
    archive_offer(offers, pasta.offer_id)
    assert [o.item_name for o in search_offers(offers)] == ["rice"]
    assert {o.item_name for o in search_offers(offers, include_archived=True)} == {"rice", "pasta"}




def test_create_offer_with_expiry_date():
    offers = []
    offer = create_offer(offers, "food", "milk", 5, now=NOW, expiry_date="2026-12-15")
    assert offer.expiry_date is not None
    assert offer.expiry_date.date().isoformat() == "2026-12-15"


def test_create_offer_blank_expiry_is_none():
    offers = []
    offer = create_offer(offers, "food", "rice", 5, now=NOW)
    assert offer.expiry_date is None


def test_create_offer_rejects_bad_expiry():
    offers = []
    with pytest.raises(ValidationError):
        create_offer(offers, "food", "milk", 5, now=NOW, expiry_date="not-a-date")