"""Graphical interface (Tkinter) for the Community Donation Hub.

Builds the main window over the shared core services. Like the text interface, it
holds no business rules of its own: it shows data, takes the coordinator's input,
calls the core services, and refreshes the display.
"""

import tkinter as tk
from tkinter import ttk


class DonationHubApp:
    """The main application window for the coordinator."""

    def __init__(self, root, offers, requests, allocations, save):
        self.root = root
        self.offers = offers
        self.requests = requests
        self.allocations = allocations
        self.save = save

        root.title("Community Donation Hub")
        root.geometry("680x460")

        heading = ttk.Label(root, text="Community Donation Hub",
                            font=("TkDefaultFont", 15, "bold"))
        heading.pack(pady=10)

        # One tab per area of work. The Offers tab is added next; the others
        # (requests, matching/reservations, reports) come in later increments.
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=10)


def run_app(offers, requests, allocations, save):
    """Open the main window and run until the coordinator closes the window."""
    root = tk.Tk()
    DonationHubApp(root, offers, requests, allocations, save)
    root.mainloop()
    save()