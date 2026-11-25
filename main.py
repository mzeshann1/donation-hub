"""Entry point for the Community Donation Hub.

Loads the saved data, expires any overdue reservations, then runs the chosen
interface: the text menu by default, or the graphical window when started with
`gui` as the first argument (python main.py gui). Data is kept in local JSON
files under data/.
"""

import os
import sys
from datetime import datetime, timezone

from core import storage
from core import allocations
import cli
import gui

DATA_DIR = "data"


def _paths(data_dir):
    return (
        os.path.join(data_dir, "offers.json"),
        os.path.join(data_dir, "requests.json"),
        os.path.join(data_dir, "allocations.json"),
    )


def load_all(data_dir=DATA_DIR):
    offers_path, requests_path, allocations_path = _paths(data_dir)
    offers = storage.load_offers(offers_path)
    requests = storage.load_requests(requests_path)
    allocs = storage.load_allocations(allocations_path)
    return offers, requests, allocs


def save_all(offers, requests, allocs, data_dir=DATA_DIR):
    offers_path, requests_path, allocations_path = _paths(data_dir)
    storage.save_offers(offers_path, offers)
    storage.save_requests(requests_path, requests)
    storage.save_allocations(allocations_path, allocs)


def main(data_dir=DATA_DIR, interface="cli"):
    offers, requests, allocs = load_all(data_dir)
    allocations.expire(offers, allocs, datetime.now(timezone.utc))
    save_all(offers, requests, allocs, data_dir)

    def save():
        save_all(offers, requests, allocs, data_dir)

    if interface == "gui":
        gui.run_app(offers, requests, allocs, save)
    else:
        cli.run_menu(offers, requests, allocs, save)


if __name__ == "__main__":
    chosen = sys.argv[1] if len(sys.argv) > 1 else "cli"
    main(interface=chosen)