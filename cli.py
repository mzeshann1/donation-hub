"""Text (command-line) interface for the Community Donation Hub.

Presents menus, reads the coordinator's input, calls the shared core services and
prints the results. It holds no business rules of its own.
"""

from datetime import datetime, timezone

from core.inventory import list_offers, create_offer, update_offer, archive_offer, get_offer, search_offers, InventoryError
from core.validation import ValidationError
from core.requests import list_requests, create_request, update_request, verify_request, cancel_request, get_request, search_requests, RequestError
from core.allocations import reserve, collect, release, release_request_reservations, expire, AllocationError

from core.matching import rank_candidates
from core.models import AllocationStatus
from core.reports import shortage_report, summary_report, expiring_offers
from core.storage import write_shortage_csv

def show_offers(offers):
    active = list_offers(offers)
    if not active:
        print("No active offers.")
        return
    for offer in active:
        print(f"{offer.offer_id}: {offer.item_name} ({offer.category}) - "
              f"available {offer.available}, reserved {offer.reserved}, collected {offer.collected}")


def show_requests(requests):
    active = list_requests(requests)
    if not active:
        print("No active requests.")
        return
    for request in active:
        print(f"{request.request_id}: {request.case_reference} "
              f"[{request.status}, {request.verification}] urgency {request.urgency}")
        for line in request.items:
            print(f"    {line.requested_item_id}: {line.item_name} - "
                  f"requested {line.requested}, outstanding {line.outstanding}")


def show_shortages(offers, requests):
    rows = [row for row in shortage_report(offers, requests) if row["shortage"] > 0]
    if not rows:
        print("No shortages.")
        return
    for row in rows:
        print(f"{row['item_name']} ({row['category']}): demand {row['demand']}, "
              f"available {row['available']}, short {row['shortage']}")


def show_summary(offers, requests):
    s = summary_report(offers, requests)
    print(f"Active offers: {s['offers_active']}")
    print(f"Stock - available {s['stock_available']}, reserved {s['stock_reserved']}, "
          f"collected {s['stock_collected']}")
    print(f"Requests - open {s['requests_open']}, fulfilled {s['requests_fulfilled']}, "
          f"cancelled {s['requests_cancelled']}")
    print(f"Total outstanding demand: {s['outstanding_quantity']}")

def show_expiring(offers):
    """Print food offers that are expired or expiring soon (FR-26)."""
    result = expiring_offers(offers, datetime.now(timezone.utc))
    if not result["expired"] and not result["expiring"]:
        print("No food offers are expired or expiring soon.")
        return
    if result["expired"]:
        print("EXPIRED (do not distribute):")
        for row in result["expired"]:
            print(f"  {row['offer_id']}: {row['item_name']} - expired {row['expiry_date'].date()}, "
                  f"available {row['available']}, reserved {row['reserved']}")
    if result["expiring"]:
        print("EXPIRING SOON (distribute first):")
        for row in result["expiring"]:
            print(f"  {row['offer_id']}: {row['item_name']} - expires {row['expiry_date'].date()}, "
                  f"available {row['available']}, reserved {row['reserved']}")


def run_menu(offers, requests, allocations, save):
    """Run the main text menu until the coordinator quits (saving on exit)."""
    actions = {
        "1": ("View offers", lambda: show_offers(offers)),
        "2": ("View requests", lambda: show_requests(requests)),
        "3": ("Shortage report", lambda: show_shortages(offers, requests)),
        "4": ("Summary", lambda: show_summary(offers, requests)),
        "5": ("Add offer", lambda: add_offer(offers, save)),
        "6": ("Archive offer", lambda: archive_offer_action(offers, save)),
        "7": ("Add request", lambda: add_request(requests, save)),
        "8": ("Verify request", lambda: verify_request_action(requests, save)),
        "9": ("Cancel request", lambda: cancel_request_action(offers, requests, allocations, save)),
                "10": ("Show matches for an offer", lambda: show_matches(offers, requests, allocations)),
        "11": ("Reserve stock", lambda: reserve_action(offers, requests, allocations, save)),
        "12": ("Collect", lambda: collect_action(offers, requests, allocations, save)),
        "13": ("Release", lambda: release_action(offers, allocations, save)),
        "14": ("View reservations", lambda: show_allocations(allocations)),
        "15": ("Edit offer", lambda: edit_offer_action(offers, save)),
        "16": ("Edit request", lambda: edit_request_action(requests, save)),
        "17": ("Run expiry check", lambda: expire_action(offers, allocations, save)),
        "18": ("Search offers", lambda: search_offers_action(offers)),
        "19": ("Search requests", lambda: search_requests_action(requests)),
        "20": ("Export shortage report", lambda: export_shortage_action(offers, requests)),
        "21": ("Food-expiry warnings", lambda: show_expiring(offers)),
    }
    while True:
        print("\nCommunity Donation Hub")
        for key, (label, _action) in actions.items():
            print(f"  {key}. {label}")
        print("  q. Quit")
        choice = input("Choose an option: ").strip().lower()
        if choice == "q":
            save()
            print("Saved. Goodbye.")
            return
        action = actions.get(choice)
        if action is None:
            print("Unknown option, please try again.")
        else:
            action[1]()




def _ask(prompt):
    return input(prompt).strip()


def _ask_int(prompt):
    while True:
        raw = input(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print("Please enter a whole number.")


def add_offer(offers, save):
    category = _ask("Category: ")
    item_name = _ask("Item name: ")
    variant = _ask("Variant (optional): ")
    total = _ask_int("Total quantity: ")
    expiry = _ask("Expiry date for food (YYYY-MM-DD, optional): ")
    try:
        offer = create_offer(offers, category, item_name, total, variant,
                             expiry_date=expiry or None)
    except ValidationError as error:
        print(f"Could not add offer: {error}")
        return
    save()
    print(f"Added offer {offer.offer_id}.")


def archive_offer_action(offers, save):
    offer_id = _ask("Offer id to archive: ")
    try:
        archive_offer(offers, offer_id)
    except InventoryError as error:
        print(f"Could not archive offer: {error}")
        return
    save()
    print(f"Archived offer {offer_id}.")


def edit_offer_action(offers, save):
    offer_id = _ask("Offer id to edit: ")
    try:
        offer = get_offer(offers, offer_id)
    except InventoryError as error:
        print(f"Could not edit offer: {error}")
        return
    print(f"Editing {offer.offer_id}: {offer.item_name} ({offer.category}), variant '{offer.variant}'.")
    print("Leave a field blank to keep it unchanged.")
    category = _ask("New category: ")
    item_name = _ask("New item name: ")
    variant = _ask("New variant: ")
    try:
        update_offer(
            offers,
            offer_id,
            category=category or None,
            item_name=item_name or None,
            variant=variant or None,
        )
    except (InventoryError, ValidationError) as error:
        print(f"Could not edit offer: {error}")
        return
    save()
    print(f"Updated offer {offer_id}.")




def _ask_lines():
    lines = []
    while True:
        category = _ask("  Line category: ")
        item_name = _ask("  Line item name: ")
        variant = _ask("  Line variant (optional): ")
        requested = _ask_int("  Line requested quantity: ")
        lines.append({"category": category, "item_name": item_name,
                      "requested": requested, "variant": variant})
        if _ask("Add another line? (y/n): ").lower() != "y":
            return lines


def add_request(requests, save):
    case_reference = _ask("Case reference: ")
    postcode_area = _ask("Postcode area: ")
    urgency = _ask_int("Urgency (1-3): ")
    referral_source = _ask("Referral source: ")
    lines = _ask_lines()
    try:
        request = create_request(requests, case_reference, postcode_area,
                                 urgency, referral_source, lines)
    except ValidationError as error:
        print(f"Could not add request: {error}")
        return
    save()
    print(f"Added request {request.request_id} with {len(request.items)} line(s).")


def verify_request_action(requests, save):
    request_id = _ask("Request id to verify: ")
    try:
        verify_request(requests, request_id)
    except RequestError as error:
        print(f"Could not verify request: {error}")
        return
    save()
    print(f"Verified request {request_id}.")


def cancel_request_action(offers, requests, allocations, save):
    request_id = _ask("Request id to cancel: ")
    try:
        release_request_reservations(offers, requests, allocations, request_id)
        cancel_request(requests, request_id)
    except (RequestError, AllocationError) as error:
        print(f"Could not cancel request: {error}")
        return
    save()
    print(f"Cancelled request {request_id} and released its reservations.")



def edit_request_action(requests, save):
    request_id = _ask("Request id to edit: ")
    try:
        request = get_request(requests, request_id)
    except RequestError as error:
        print(f"Could not edit request: {error}")
        return
    print(f"Editing {request.request_id}: case {request.case_reference}, area {request.postcode_area}, "
          f"urgency {request.urgency}, referral {request.referral_source}.")
    print("Leave a field blank to keep it unchanged.")
    case_reference = _ask("New case reference: ")
    postcode_area = _ask("New postcode area: ")
    urgency_raw = _ask("New urgency (1-3): ")
    referral_source = _ask("New referral source: ")
    urgency = None
    if urgency_raw:
        try:
            urgency = int(urgency_raw)
        except ValueError:
            print("Urgency must be a whole number (1-3).")
            return
    try:
        update_request(
            requests,
            request_id,
            case_reference=case_reference or None,
            postcode_area=postcode_area or None,
            urgency=urgency,
            referral_source=referral_source or None,
        )
    except (RequestError, ValidationError) as error:
        print(f"Could not edit request: {error}")
        return
    save()
    print(f"Updated request {request_id}.")


def show_matches(offers, requests, allocations):
    offer_id = _ask("Offer id to match: ")
    try:
        offer = get_offer(offers, offer_id)
    except InventoryError as error:
        print(error)
        return
    candidates = rank_candidates(offer, requests, datetime.now(timezone.utc))
    if not candidates:
        print("No eligible requests for this offer.")
        return
    print(f"Candidates for {offer_id} ({offer.item_name}):")
    for c in candidates:
        print(f"  {c.request.request_id}/{c.line.requested_item_id} - score {c.score} "
              f"(urgency {c.urgency}, waited {c.waiting_days}d, area {c.area_bonus}), "
              f"outstanding {c.line.outstanding}")


def show_allocations(allocations):
    active = [a for a in allocations
              if a.status in (AllocationStatus.RESERVED, AllocationStatus.PARTIALLY_COLLECTED)]
    if not active:
        print("No active reservations.")
        return
    for a in active:
        print(f"  {a.allocation_id}: offer {a.offer_id} -> {a.requested_item_id}, "
              f"reserved {a.reserved_remaining}, collected {a.collected} [{a.status}]")


def reserve_action(offers, requests, allocations, save):
    offer_id = _ask("Offer id: ")
    requested_item_id = _ask("Requested item id: ")
    quantity = _ask_int("Quantity to reserve: ")
    try:
        allocation = reserve(offers, requests, allocations, offer_id, requested_item_id, quantity)
    except AllocationError as error:
        print(f"Could not reserve: {error}")
        return
    save()
    print(f"Reserved {quantity} as {allocation.allocation_id}.")


def collect_action(offers, requests, allocations, save):
    allocation_id = _ask("Allocation id: ")
    quantity = _ask_int("Quantity to collect: ")
    try:
        collect(offers, requests, allocations, allocation_id, quantity)
    except AllocationError as error:
        print(f"Could not collect: {error}")
        return
    save()
    print(f"Collected {quantity} from {allocation_id}.")


def release_action(offers, allocations, save):
    allocation_id = _ask("Allocation id to release: ")
    try:
        release(offers, allocations, allocation_id)
    except AllocationError as error:
        print(f"Could not release: {error}")
        return
    save()
    print(f"Released {allocation_id}.")


def expire_action(offers, allocations, save):
    released = expire(offers, allocations, datetime.now(timezone.utc))
    save()
    if released:
        ids = ", ".join(a.allocation_id for a in released)
        print(f"Released {len(released)} overdue reservation(s): {ids}.")
    else:
        print("No reservations have passed their 48-hour deadline.")





def search_offers_action(offers):
    keyword = _ask("Search text (item, category or variant; blank for all): ")
    category = _ask("Filter by category (blank for any): ")
    results = search_offers(offers, keyword=keyword, category=category or None)
    if not results:
        print("No matching offers.")
        return
    for offer in results:
        print(f"{offer.offer_id}: {offer.item_name} ({offer.category}) - "
              f"available {offer.available}, reserved {offer.reserved}, collected {offer.collected}")


def search_requests_action(requests):
    keyword = _ask("Search text (case reference or item name; blank for all): ")
    status = _ask("Filter by status (open/partially_fulfilled/fulfilled; blank for any): ")
    verified_only = _ask("Verified requests only? (y/n): ").lower() == "y"
    results = search_requests(requests, keyword=keyword,
                              status=status or None, verified_only=verified_only)
    if not results:
        print("No matching requests.")
        return
    for request in results:
        print(f"{request.request_id}: {request.case_reference} "
              f"[{request.status}, {request.verification}] urgency {request.urgency}")
        for line in request.items:
            print(f"    {line.requested_item_id}: {line.item_name} - "
                  f"requested {line.requested}, outstanding {line.outstanding}")

def export_shortage_action(offers, requests):
    path = _ask("Export file path (blank for shortage_report.csv): ") or "shortage_report.csv"
    rows = [row for row in shortage_report(offers, requests) if row["shortage"] > 0]
    try:
        count = write_shortage_csv(path, rows)
    except OSError as error:
        print(f"Could not export: {error}")
        return
    print(f"Exported {count} shortage row(s) to {path}.")