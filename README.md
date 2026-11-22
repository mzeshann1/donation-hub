COMMUNITY DONATION HUB

A small offline desktop application that helps a single community-hub coordinator
manage donation offers, multi-item support requests, need-based matching,
quantity-aware reservations and collections, reservation expiry, and shortage
reports, through both a command-line and a graphical interface over one shared core.

STATUS
Early development. This repository currently contains project scaffolding and
documentation; application modules are added incrementally. Features marked (planned)
are not yet implemented.

WHY
Donation hubs juggle offers and needs across calls, messages and walk-ins. Records
fragment, so it is hard to see what stock is available, what has been promised, what
has been collected, and what needs remain. This tool keeps that in one consistent
local record.

PLANNED FEATURES
- Donation offer management with total / available / reserved / collected stock
- Support requests with multiple item lines, each independently fulfilled
- Need-based matching and ranking with a transparent priority score
- Quantity-aware reservations, partial collection, and 48-hour expiry/release
- Shortage reporting by item
- Local JSON persistence and input validation
- Equivalent functionality in CLI and GUI
- Automated tests

ARCHITECTURE (INTENDED)
A shared core (domain models, validation, services, persistence) with thin CLI and
GUI layers that hold no business rules. Interfaces depend on the core; the core never
imports interface code.

TECH
- Python 3.13 (standard library only at runtime: tkinter, json, datetime, ...)
- pytest for tests
- GUI: Tkinter

GETTING STARTED
Full run instructions will be added as the CLI and GUI entry points are implemented.

    git clone https://github.com/mzeshann1/donation-hub.git
    cd donation-hub
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

TESTING

    python3 -m pytest

(Tests are added alongside each module; none are present yet.)

PROJECT LAYOUT

    donation-hub/
      core/              shared application logic (added incrementally)
      tests/             automated tests
      data/              local JSON data files (runtime)
      requirements.txt
      README.md

LIMITATIONS / SCOPE
Single trusted coordinator, offline, local use only. No accounts, portals, web or
mobile, multi-user, database server, maps, notifications or payments. Synthetic data
only, no real personal information.

GENERATIVE AI ACKNOWLEDGEMENT
Generative AI (Claude) was used to assist with code review, design review and
documentation for my own understanding and keeping the things tracked like am building
the app in right direction. All code and content were reviewed, understood and
integrated by me.
