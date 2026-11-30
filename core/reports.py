"""Reports for the Community Donation Hub.

Read-only summaries over the current offers and requests. The shortage report
compares outstanding demand against available supply per item; reserved stock is
shown separately and never counted as freely available.
"""

from datetime import timedelta

from core.models import RequestStatus, OfferStatus

def _item_key(record):
    """Identity of an item for the shortage report: (category, item_name).

    Variant is deliberately ignored here so stock is aggregated at the item level,
    consistent with matching (where a blank variant matches any variant). This
    prevents a false shortage when, e.g., demand for 'beans' is compared with a
    'beans (tinned)' offer. Known limitation: two different specific variants of the
    same item are pooled together in this report.
    """
    return (record.category, record.item_name)

def demand_by_item(requests):
    """Map each item identity to total outstanding demand on active request lines."""
    demand = {}
    for request in requests:
        if request.status in (RequestStatus.CANCELLED, RequestStatus.FULFILLED):
            continue
        for line in request.items:
            if line.outstanding > 0:
                key = _item_key(line)
                demand[key] = demand.get(key, 0) + line.outstanding
    return demand



def supply_by_item(offers):
    """Map each item identity to its available and reserved stock across active offers."""
    supply = {}
    for offer in offers:
        if offer.status == OfferStatus.ARCHIVED:
            continue
        key = _item_key(offer)
        row = supply.setdefault(key, {"available": 0, "reserved": 0})
        row["available"] += offer.available
        row["reserved"] += offer.reserved
    return supply




def shortage_report(offers, requests):
    """Per-item shortage: outstanding demand minus available supply.

    Returns one row per item identity with demand, available, reserved and the
    shortage = max(0, demand - available). Reserved is listed separately.
    """
    demand = demand_by_item(requests)
    supply = supply_by_item(offers)
    rows = []
    for key in sorted(set(demand) | set(supply)):
        category, item_name = key
        needed = demand.get(key, 0)
        stock = supply.get(key, {"available": 0, "reserved": 0})
        rows.append({
            "category": category,
            "item_name": item_name,
            "demand": needed,
            "available": stock["available"],
            "reserved": stock["reserved"],
            "shortage": max(0, needed - stock["available"]),
        })
    return rows




def summary_report(offers, requests):
    """A high-level snapshot of current stock and request activity."""
    active_offers = [o for o in offers if o.status != OfferStatus.ARCHIVED]
    open_requests = [
        r for r in requests
        if r.status not in (RequestStatus.CANCELLED, RequestStatus.FULFILLED)
    ]
    return {
        "offers_active": len(active_offers),
        "stock_available": sum(o.available for o in active_offers),
        "stock_reserved": sum(o.reserved for o in active_offers),
        "stock_collected": sum(o.collected for o in active_offers),
        "requests_open": len(open_requests),
        "requests_fulfilled": sum(1 for r in requests if r.status == RequestStatus.FULFILLED),
        "requests_cancelled": sum(1 for r in requests if r.status == RequestStatus.CANCELLED),
        "outstanding_quantity": sum(line.outstanding for r in open_requests for line in r.items),
    }





FOOD_CATEGORY = "food"


def expiring_offers(offers, now, within_days=7):

    cutoff = now + timedelta(days=within_days)
    expired, expiring = [], []
    for offer in offers:
        if offer.status == OfferStatus.ARCHIVED:
            continue
        if offer.category != FOOD_CATEGORY or offer.expiry_date is None:
            continue
        if offer.available <= 0 and offer.reserved <= 0:
            continue
        row = {
            "offer_id": offer.offer_id,
            "item_name": offer.item_name,
            "variant": offer.variant,
            "available": offer.available,
            "reserved": offer.reserved,
            "expiry_date": offer.expiry_date,
        }
        if offer.expiry_date <= now:
            row["flag"] = "expired"
            expired.append(row)
        elif offer.expiry_date <= cutoff:
            row["flag"] = "expiring"
            expiring.append(row)
    sort_key = lambda r: (r["expiry_date"], r["offer_id"])
    expired.sort(key=sort_key)
    expiring.sort(key=sort_key)
    return {"expired": expired, "expiring": expiring}