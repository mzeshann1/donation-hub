"""Community Donation Hub — shared core package.

Holds the domain models, validation, services (inventory, requests, matching,
allocations, reports) and JSON persistence. The CLI and GUI depend on this package;
this package never imports interface code. Modules are added incrementally.
"""