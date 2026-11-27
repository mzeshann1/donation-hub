# Community Donation Hub

An local desktop application that helps a single community-hub coordinator
manage donation **offers**, multi-item support **requests**, need-based **matching**,
quantity-aware **reservations** and **collections**, 48-hour reservation **expiry**, and
**shortage reporting** — through an equivalent command-line **and** graphical interface
built over one shared core.

## Overview

Donation hubs juggle offers and needs across calls, messages and walk-ins, so records
fragment and it becomes hard to see what stock is available, what has been promised, what
has been collected, and what needs remain. This tool keeps all of that in one consistent
local record for the coordinator.

The application is used by **one trusted coordinator** on their own machine. Donors and
recipients never use it.

## Features

- **Donation offers** — create, edit, list and archive offers, each tracking
  `total = available + reserved + collected`.
- **Support requests** — record requests with multiple item lines, each fulfilled
  independently; verify, edit and cancel requests.
- **Need-based matching** — rank the request lines an offer can help, best first, using a
  transparent priority score (`urgency × 10 + waiting days + local-area bonus`) with
  deterministic tie-breaks.
- **Reservations** — quantity-aware, all-or-nothing reservations against a request line,
  capped so a line can never be over-committed.
- **Collection and release** — collect reserved stock in full or in parts, or release it
  back to available.
- **Expiry** — reservations expire 48 hours after they are made; overdue reservations are
  released automatically at start-up and on demand via a "Run expiry check" action.
- **Reports** — shortage-by-item report (demand vs available, reserved shown separately)
  and an overall summary.
- **Persistence and validation** — all data is saved to local JSON files; every input is
  validated and every operation preserves the quantity invariants.
- **Two interfaces** — the same functionality is available through both a text (CLI) menu
  and a Tkinter graphical window.

## Requirements

- **Python 3.13** (developed and tested on 3.13). Runtime uses the **standard library
  only** — `tkinter`, `json`, `datetime`, `dataclasses`, etc.
- Tkinter ships with standard CPython. On some Linux distributions it is a separate
  package (e.g. `sudo apt install python3-tk`).
- `pytest` is used for the automated tests (development only).

## Setup

```bash
git clone https://github.com/mzeshann1/donation-hub.git
cd donation-hub
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The only installed dependency is `pytest`, for running the tests; the application itself
needs no third-party packages.

## Running the application

```bash
python main.py          # command-line interface (default)
python main.py gui      # graphical interface (Tkinter)
```

Both interfaces share the same core logic, so they behave identically. Data is stored in
JSON files under `data/` (created automatically on first save).

## Running the tests

```bash
python -m pytest
```

The project is covered by an automated `pytest` suite exercising the domain models,
validation, services (inventory, requests, matching, allocations, reports), JSON
persistence, and the CLI.

## Project layout

```
donation-hub/
  core/              shared application logic (no interface code)
    models.py          domain entities and invariants
    validation.py      input validation
    inventory.py       offer create/edit/archive and stock
    requests.py        multi-item request handling
    matching.py        need-based ranking
    allocations.py     reserve / collect / release / expire
    reports.py         shortage and summary reports
    storage.py         JSON load/save
  cli.py             text-menu interface
  gui.py             Tkinter interface
  main.py            entry point (loads data, selects interface)
  tests/             automated tests
  data/              local JSON data files (created at runtime)
  requirements.txt
  README.md
```

## Architecture

A **shared core** (domain models, validation, services and persistence) with **thin CLI
and GUI layers** that hold no business rules. Interfaces depend on the core; the core never
imports interface code. This keeps the two interfaces genuinely equivalent and makes the
logic testable on its own.

## Scope and limitations

Single trusted coordinator, offline and local use only. Out of scope: user accounts,
donor/recipient portals, web or mobile clients, multi-user or cloud operation, database
servers, maps, notifications and payments. All data in this repository is **synthetic**;
no real personal information is used.

## Generative AI acknowledgement

Generative AI (Claude) was used to assist with code review, design review and
documentation for my own understanding and keeping the things tracked like am building
the app in right direction. All code and content were reviewed, understood and
integrated by me.
