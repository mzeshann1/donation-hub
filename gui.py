"""Graphical interface (Tkinter) for the Community Donation Hub.

Builds the main window over the shared core services. Like the text interface, it
holds no business rules of its own: it shows data, takes the coordinator's input,
calls the core services, and refreshes the display.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from core.inventory import list_offers, create_offer, archive_offer, InventoryError
from core.validation import ValidationError
from core.requests import list_requests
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

        self._build_offers_tab()
        self._build_requests_tab()
    def _build_offers_tab(self):
        """Create the Offers tab: a table of the current active offers."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Offers")

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", padx=5, pady=5)
        ttk.Button(buttons, text="Add offer", command=self._add_offer_dialog).pack(side="left")
        ttk.Button(buttons, text="Archive selected",
             command=self._archive_selected_offer).pack(side="left", padx=5)

        columns = ("id", "item", "category", "available", "reserved", "collected")
        headings = ("ID", "Item", "Category", "Available", "Reserved", "Collected")
        self.offers_tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for column, heading in zip(columns, headings):
            self.offers_tree.heading(column, text=heading)
            self.offers_tree.column(column, width=100, anchor="w")
        self.offers_tree.pack(fill="both", expand=True, padx=5, pady=5)

        self._refresh_offers()

    def _refresh_offers(self):
        """Reload the offers table from the current offer list."""
        self.offers_tree.delete(*self.offers_tree.get_children())
        for offer in list_offers(self.offers):
            self.offers_tree.insert("", "end", values=(
                offer.offer_id, offer.item_name, offer.category,
                offer.available, offer.reserved, offer.collected,
            ))

    def _add_offer_dialog(self):
        """Open a small form to add a new offer, then refresh the table."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add offer")
        dialog.transient(self.root)

        fields = ("Category", "Item name", "Variant (optional)", "Total quantity")
        entries = {}
        for row, label in enumerate(fields):
            ttk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=5, pady=4)
            entry = ttk.Entry(dialog)
            entry.grid(row=row, column=1, padx=5, pady=4)
            entries[label] = entry

        def submit():
            try:
                total = int(entries["Total quantity"].get().strip())
            except ValueError:
                messagebox.showerror("Add offer", "Total quantity must be a whole number.")
                return
            try:
                offer = create_offer(
                    self.offers,
                    entries["Category"].get().strip(),
                    entries["Item name"].get().strip(),
                    total,
                    entries["Variant (optional)"].get().strip(),
                )
            except ValidationError as error:
                messagebox.showerror("Add offer", str(error))
                return
            self.save()
            self._refresh_offers()
            dialog.destroy()
            messagebox.showinfo("Add offer", f"Added offer {offer.offer_id}.")

        ttk.Button(dialog, text="Add", command=submit).grid(
            row=len(fields), column=0, columnspan=2, pady=8)

    def _archive_selected_offer(self):
        """Archive the offer selected in the table, if any."""
        selection = self.offers_tree.selection()
        if not selection:
            messagebox.showinfo("Archive offer", "Select an offer first.")
            return
        offer_id = self.offers_tree.item(selection[0], "values")[0]
        try:
            archive_offer(self.offers, offer_id)
        except InventoryError as error:
            messagebox.showerror("Archive offer", str(error))
            return
        self.save()
        self._refresh_offers()
        messagebox.showinfo("Archive offer", f"Archived offer {offer_id}.")

    def _build_requests_tab(self):
        """Create the Requests tab: each request with its item lines."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Requests")

        columns = ("info", "status", "need")
        headings = ("Case ref / Item", "Status", "Need")
        self.requests_tree = ttk.Treeview(frame, columns=columns, height=12)
        self.requests_tree.heading("#0", text="Request / Line")
        self.requests_tree.column("#0", width=120, anchor="w")
        for column, heading in zip(columns, headings):
            self.requests_tree.heading(column, text=heading)
            self.requests_tree.column(column, width=160, anchor="w")
        self.requests_tree.pack(fill="both", expand=True, padx=5, pady=5)

        self._refresh_requests()

    def _refresh_requests(self):
        """Reload the requests tree: each request with its item lines beneath it."""
        self.requests_tree.delete(*self.requests_tree.get_children())
        for request in list_requests(self.requests):
            status = f"{request.status} / {request.verification} (urgency {request.urgency})"
            parent = self.requests_tree.insert(
                "", "end", text=request.request_id,
                values=(request.case_reference, status, ""))
            for line in request.items:
                need = f"requested {line.requested}, outstanding {line.outstanding}"
                self.requests_tree.insert(
                    parent, "end", text=line.requested_item_id,
                    values=(line.item_name, "", need))
def run_app(offers, requests, allocations, save):
    """Open the main window and run until the coordinator closes the window."""
    root = tk.Tk()
    DonationHubApp(root, offers, requests, allocations, save)
    root.mainloop()
    save()