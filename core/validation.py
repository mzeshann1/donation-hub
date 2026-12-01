"""Input validation for the Community Donation Hub.

These functions check what the coordinator types in before a record is created
or updated, and raise ValidationError with a clear, corrective message (NFR-03).
They cover required fields, item categories, entered quantities, urgency and the
postcode area (FR-07). Structural quantity invariants on existing records live in
models.py; state-transition checks live in the service modules.
"""
from datetime import datetime, timezone


class ValidationError(ValueError):
    """Raised when coordinator-entered input breaks a validation rule."""


# The item categories the hub handles. Adjust this list to match the real hub.
CATEGORIES = ("food", "clothing", "bedding", "hygiene", "household", "baby", "other")


def validate_text(value, field_name):
    """A required text field must be a non-empty string. Returns it trimmed."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required and cannot be empty.")
    return value.strip()


def validate_category(value):
    """Item category must be one of the agreed categories. Returns it lower-cased."""
    text = validate_text(value, "Category").lower()
    if text not in CATEGORIES:
        raise ValidationError(
            f"Category '{value}' is not allowed. Choose one of: {', '.join(CATEGORIES)}."
        )
    return text


def validate_quantity(value, field_name):
    """An entered quantity (total, requested) must be a whole number of at least 1."""
    if not isinstance(value, int):
        raise ValidationError(f"{field_name} must be a whole number.")
    if value < 1:
        raise ValidationError(f"{field_name} must be at least 1.")
    return value


def validate_urgency(value):
    """Urgency must be an integer from 1 (low) to 3 (high)."""
    if not isinstance(value, int) or value not in (1, 2, 3):
        raise ValidationError("Urgency must be 1, 2 or 3.")
    return value


def validate_postcode_area(value):
    """Postcode area is required; stored upper-cased and trimmed.

    This is a light normalisation, not full UK postcode validation.
    """
    return validate_text(value, "Postcode area").upper()
def validate_expiry_date(value):
    """Optional expiry date for an offer (used by FR-26 food-expiry warnings).

    Blank or None means 'no expiry recorded' and returns None. A date may be given as
    a 'YYYY-MM-DD' string (stored at 00:00 UTC) or already as a datetime. Anything else
    is rejected with a clear message. A date in the past is accepted on purpose: an
    already-expired item is valid input and simply shows up in the expiry warnings.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d")
        except ValueError:
            raise ValidationError(
                "Expiry date must be in YYYY-MM-DD format, e.g. 2026-12-15."
            )
        return parsed.replace(tzinfo=timezone.utc)
    raise ValidationError("Expiry date must be a YYYY-MM-DD string or left blank.")

def validate_offer_input(category, item_name, total, variant=""):
    """Validate the fields entered for a new offer. Returns cleaned values."""
    return {
        "category": validate_category(category),
        "item_name": validate_text(item_name, "Item name"),
        "variant": variant.strip() if isinstance(variant, str) else "",
        "total": validate_quantity(total, "Total quantity"),
    }


def validate_requested_item_input(category, item_name, requested, variant=""):
    """Validate one requested-item line. Returns cleaned values."""
    return {
        "category": validate_category(category),
        "item_name": validate_text(item_name, "Item name"),
        "variant": variant.strip() if isinstance(variant, str) else "",
        "requested": validate_quantity(requested, "Requested quantity"),
    }


def validate_request_input(case_reference, postcode_area, urgency, referral_source, lines):
    """Validate a new request and its lines. A request needs at least one line.

    `lines` is a list of dicts with keys: category, item_name, requested, and
    optionally variant. Returns the cleaned request fields with cleaned lines.
    """
    if not lines:
        raise ValidationError("A request must have at least one requested item.")
    return {
        "case_reference": validate_text(case_reference, "Case reference"),
        "postcode_area": validate_postcode_area(postcode_area),
        "urgency": validate_urgency(urgency),
        "referral_source": validate_text(referral_source, "Referral source"),
        "lines": [
            validate_requested_item_input(
                category=line.get("category"),
                item_name=line.get("item_name"),
                requested=line.get("requested"),
                variant=line.get("variant", ""),
            )
            for line in lines
        ],
    }