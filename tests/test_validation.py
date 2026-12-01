"""Unit tests for core.validation."""

import pytest

from core.validation import (
    ValidationError,
    validate_text,
    validate_category,
    validate_quantity,
    validate_urgency,
    validate_postcode_area,
    validate_offer_input,
    validate_requested_item_input,
    validate_request_input,
    validate_expiry_date,
)


# validate_text

def test_text_trims_and_returns():
    assert validate_text("  blanket  ", "Item name") == "blanket"

def test_text_empty_raises():
    with pytest.raises(ValidationError):
        validate_text("   ", "Item name")

def test_text_non_string_raises():
    with pytest.raises(ValidationError):
        validate_text(None, "Item name")


# validate_category

def test_category_valid_lowercased():
    assert validate_category("Food") == "food"

def test_category_unknown_raises():
    with pytest.raises(ValidationError):
        validate_category("weapons")


# validate_quantity

def test_quantity_valid():
    assert validate_quantity(3, "Total quantity") == 3

def test_quantity_zero_raises():
    with pytest.raises(ValidationError):
        validate_quantity(0, "Total quantity")

def test_quantity_negative_raises():
    with pytest.raises(ValidationError):
        validate_quantity(-2, "Total quantity")

def test_quantity_non_integer_raises():
    with pytest.raises(ValidationError):
        validate_quantity("5", "Total quantity")


# validate_urgency

def test_urgency_valid():
    assert validate_urgency(2) == 2

def test_urgency_too_low_raises():
    with pytest.raises(ValidationError):
        validate_urgency(0)

def test_urgency_too_high_raises():
    with pytest.raises(ValidationError):
        validate_urgency(4)


# validate_postcode_area

def test_postcode_uppercased_and_trimmed():
    assert validate_postcode_area("  ab1  ") == "AB1"

def test_postcode_empty_raises():
    with pytest.raises(ValidationError):
        validate_postcode_area("")


# validate_offer_input

def test_offer_input_cleaned():
    cleaned = validate_offer_input(category="Bedding", item_name="  Blanket ", total=5, variant=" L ")
    assert cleaned == {"category": "bedding", "item_name": "Blanket", "variant": "L", "total": 5}

def test_offer_input_bad_total_raises():
    with pytest.raises(ValidationError):
        validate_offer_input(category="bedding", item_name="blanket", total=0)


# validate_requested_item_input

def test_item_input_cleaned():
    cleaned = validate_requested_item_input(category="food", item_name="Beans", requested=2)
    assert cleaned["category"] == "food"
    assert cleaned["requested"] == 2

def test_item_input_bad_requested_raises():
    with pytest.raises(ValidationError):
        validate_requested_item_input(category="food", item_name="beans", requested=0)


# validate_request_input

def test_request_input_valid():
    cleaned = validate_request_input(
        case_reference="CASE-1",
        postcode_area="ab1",
        urgency=2,
        referral_source="council",
        lines=[{"category": "bedding", "item_name": "blanket", "requested": 3}],
    )
    assert cleaned["postcode_area"] == "AB1"
    assert cleaned["urgency"] == 2
    assert len(cleaned["lines"]) == 1
    assert cleaned["lines"][0]["requested"] == 3

def test_request_input_no_lines_raises():
    with pytest.raises(ValidationError):
        validate_request_input(
            case_reference="CASE-1", postcode_area="AB1", urgency=2,
            referral_source="council", lines=[],
        )

def test_request_input_bad_urgency_raises():
    with pytest.raises(ValidationError):
        validate_request_input(
            case_reference="CASE-1", postcode_area="AB1", urgency=5,
            referral_source="council",
            lines=[{"category": "bedding", "item_name": "blanket", "requested": 1}],
        )

def test_request_input_bad_line_raises():
    with pytest.raises(ValidationError):
        validate_request_input(
            case_reference="CASE-1", postcode_area="AB1", urgency=2,
            referral_source="council",
            lines=[{"category": "bedding", "item_name": "blanket", "requested": 0}],
        )

def test_request_input_empty_case_reference_raises():
    with pytest.raises(ValidationError):
        validate_request_input(
            case_reference="  ", postcode_area="AB1", urgency=2,
            referral_source="council",
            lines=[{"category": "bedding", "item_name": "blanket", "requested": 1}],
        )



# validate_expiry_date

def test_expiry_date_parses_iso_string():
    value = validate_expiry_date("2026-12-15")
    assert (value.year, value.month, value.day) == (2026, 12, 15)


def test_expiry_date_blank_or_none_is_none():
    assert validate_expiry_date("") is None
    assert validate_expiry_date(None) is None


def test_expiry_date_bad_format_rejected():
    with pytest.raises(ValidationError):
        validate_expiry_date("15/12/2026")