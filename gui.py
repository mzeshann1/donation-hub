"""Graphical interface (Tkinter) for the Community Donation Hub.

Builds the main window over the shared core services. Like the text interface, it
holds no business rules of its own: it shows data, takes the coordinator's input,
calls the core services, and refreshes the display.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime, timezone

from core.inventory import list_offers, create_offer, update_offer, archive_offer, get_offer, search_offers, InventoryError
from core.validation import ValidationError, CATEGORIES
from core.requests import list_requests, create_request, update_request, verify_request, cancel_request, get_request, search_requests, RequestError
from core.allocations import reserve, collect, release, release_request_reservations, expire, AllocationError
from core.matching import rank_candidates
from core.models import AllocationStatus
from core.reports import shortage_report, summary_report, expiring_offers
from core.storage import write_shortage_csv


class DonationHubApp:
    """The main application window for the coordinator."""

    def __init__(self, root, offers, requests, allocations, save):
        self.root = root
        self.offers = offers
        self.requests = requests
        self.allocations = allocations
        self.save = save

        root.title("Community Donation Hub")
        root.geometry("720x540")

        heading = ttk.Label(root, text="Community Donation Hub",
                            font=("TkDefaultFont", 15, "bold"))
        heading.pack(pady=10)

        # One tab per area of work.
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=10)

        self._build_offers_tab()
        self._build_requests_tab()
        self._build_matching_tab()
        self._build_reports_tab()

        self.tabs.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _on_tab_changed(self, event):
        """When the coordinator switches tabs, refresh the data that tab shows."""
        selected = self.tabs.tab(self.tabs.select(), "text")
        if selected == "Reports":
            self._refresh_reports()
        elif selected == "Matching & Reservations":
            self._refresh_reservations()

    def _build_offers_tab(self):
        """Create the Offers tab: a table of the current active offers."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Offers")

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", padx=5, pady=5)
        ttk.Button(buttons, text="Add offer", command=self._add_offer_dialog).pack(side="left")
        ttk.Button(buttons, text="Edit selected",
                   command=self._edit_selected_offer).pack(side="left", padx=5)
        ttk.Button(buttons, text="Archive selected",
                   command=self._archive_selected_offer).pack(side="left", padx=5)

        search_bar = ttk.Frame(frame)
        search_bar.pack(fill="x", padx=5, pady=(0, 5))
        ttk.Label(search_bar, text="Search:").pack(side="left")
        self.offer_search = ttk.Entry(search_bar, width=18)
        self.offer_search.pack(side="left", padx=5)
        ttk.Label(search_bar, text="Category:").pack(side="left")
        self.offer_category_filter = ttk.Combobox(
            search_bar, width=14, state="readonly",
            values=["(any)"] + list(CATEGORIES))
        self.offer_category_filter.set("(any)")
        self.offer_category_filter.pack(side="left", padx=5)
        ttk.Button(search_bar, text="Search", command=self._search_offers).pack(side="left")
        ttk.Button(search_bar, text="Show all",
                   command=self._clear_offer_search).pack(side="left", padx=5)

        columns = ("id", "item", "category", "available", "reserved", "collected")
        headings = ("ID", "Item", "Category", "Available", "Reserved", "Collected")
        self.offers_tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for column, heading in zip(columns, headings):
            self.offers_tree.heading(column, text=heading)
            self.offers_tree.column(column, width=100, anchor="w")
        self.offers_tree.pack(fill="both", expand=True, padx=5, pady=5)

        self._refresh_offers()

    def _refresh_offers(self):
        """Reload the offers table with every active offer."""
        self._fill_offers_tree(list_offers(self.offers))

    def _fill_offers_tree(self, offers):
        """Show the given offers in the table (shared by refresh and search)."""
        self.offers_tree.delete(*self.offers_tree.get_children())
        for offer in offers:
            self.offers_tree.insert("", "end", values=(
                offer.offer_id, offer.item_name, offer.category,
                offer.available, offer.reserved, offer.collected,
            ))

    def _search_offers(self):
        """Filter the offers table by the search text and category filter."""
        category = self.offer_category_filter.get()
        if category == "(any)":
            category = None
        results = search_offers(self.offers, keyword=self.offer_search.get(),
                                category=category)
        self._fill_offers_tree(results)

    def _clear_offer_search(self):
        """Clear the offer search controls and show all active offers again."""
        self.offer_search.delete(0, "end")
        self.offer_category_filter.set("(any)")
        self._refresh_offers()

    def _add_offer_dialog(self):
        """Open a small form to add a new offer, then refresh the table."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add offer")
        dialog.transient(self.root)

        fields = ("Category", "Item name", "Variant (optional)", "Total quantity",
                  "Expiry (YYYY-MM-DD)")
        entries = {}
        for row, label in enumerate(fields):
            ttk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=5, pady=4)
            if label == "Category":
                widget = ttk.Combobox(dialog, values=list(CATEGORIES), state="readonly")
            else:
                widget = ttk.Entry(dialog)
            widget.grid(row=row, column=1, padx=5, pady=4)
            entries[label] = widget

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
                    expiry_date=entries["Expiry (YYYY-MM-DD)"].get().strip() or None,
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

    def _edit_selected_offer(self):
        """Open a form to edit the selected offer's item details (not its quantities)."""
        selection = self.offers_tree.selection()
        if not selection:
            messagebox.showinfo("Edit offer", "Select an offer first.")
            return
        offer_id = self.offers_tree.item(selection[0], "values")[0]
        try:
            offer = get_offer(self.offers, offer_id)
        except InventoryError as error:
            messagebox.showerror("Edit offer", str(error))
            return

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Edit offer {offer_id}")
        dialog.transient(self.root)

        ttk.Label(dialog, text="Category").grid(row=0, column=0, sticky="w", padx=5, pady=4)
        category = ttk.Combobox(dialog, values=list(CATEGORIES), state="readonly")
        category.set(offer.category)
        category.grid(row=0, column=1, padx=5, pady=4)

        ttk.Label(dialog, text="Item name").grid(row=1, column=0, sticky="w", padx=5, pady=4)
        item_name = ttk.Entry(dialog)
        item_name.insert(0, offer.item_name)
        item_name.grid(row=1, column=1, padx=5, pady=4)

        ttk.Label(dialog, text="Variant (optional)").grid(row=2, column=0, sticky="w", padx=5, pady=4)
        variant = ttk.Entry(dialog)
        variant.insert(0, offer.variant)
        variant.grid(row=2, column=1, padx=5, pady=4)

        def submit():
            try:
                update_offer(
                    self.offers,
                    offer_id,
                    category=category.get().strip(),
                    item_name=item_name.get().strip(),
                    variant=variant.get().strip(),
                )
            except (InventoryError, ValidationError) as error:
                messagebox.showerror("Edit offer", str(error))
                return
            self.save()
            self._refresh_offers()
            dialog.destroy()
            messagebox.showinfo("Edit offer", f"Updated offer {offer_id}.")

        ttk.Button(dialog, text="Save", command=submit).grid(
            row=3, column=0, columnspan=2, pady=8)

    def _build_requests_tab(self):
        """Create the Requests tab: each request with its item lines."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Requests")

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", padx=5, pady=5)
        ttk.Button(buttons, text="Add request", command=self._add_request_dialog).pack(side="left")
        ttk.Button(buttons, text="Edit selected",
                   command=self._edit_selected_request).pack(side="left", padx=5)
        ttk.Button(buttons, text="Verify selected",
                   command=self._verify_selected_request).pack(side="left", padx=5)
        ttk.Button(buttons, text="Cancel selected",
                   command=self._cancel_selected_request).pack(side="left")

        search_bar = ttk.Frame(frame)
        search_bar.pack(fill="x", padx=5, pady=(0, 5))
        ttk.Label(search_bar, text="Search:").pack(side="left")
        self.request_search = ttk.Entry(search_bar, width=18)
        self.request_search.pack(side="left", padx=5)
        ttk.Label(search_bar, text="Status:").pack(side="left")
        self.request_status_filter = ttk.Combobox(
            search_bar, width=18, state="readonly",
            values=["(any)", "open", "partially_fulfilled", "fulfilled"])
        self.request_status_filter.set("(any)")
        self.request_status_filter.pack(side="left", padx=5)
        self.request_verified_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(search_bar, text="Verified only",
                        variable=self.request_verified_only).pack(side="left", padx=5)
        ttk.Button(search_bar, text="Search", command=self._search_requests).pack(side="left")
        ttk.Button(search_bar, text="Show all",
                   command=self._clear_request_search).pack(side="left", padx=5)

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
        """Reload the requests tree with every active request."""
        self._fill_requests_tree(list_requests(self.requests))

    def _fill_requests_tree(self, requests):
        """Show the given requests in the tree, each with its item lines beneath it."""
        self.requests_tree.delete(*self.requests_tree.get_children())
        for request in requests:
            status = f"{request.status} / {request.verification} (urgency {request.urgency})"
            parent = self.requests_tree.insert(
                "", "end", text=request.request_id,
                values=(request.case_reference, status, ""))
            for line in request.items:
                need = f"requested {line.requested}, outstanding {line.outstanding}"
                self.requests_tree.insert(
                    parent, "end", text=line.requested_item_id,
                    values=(line.item_name, "", need))

    def _search_requests(self):
        """Filter the requests tree by search text, status and verified-only."""
        status = self.request_status_filter.get()
        if status == "(any)":
            status = None
        results = search_requests(self.requests, keyword=self.request_search.get(),
                                  status=status,
                                  verified_only=self.request_verified_only.get())
        self._fill_requests_tree(results)

    def _clear_request_search(self):
        """Clear the request search controls and show all active requests again."""
        self.request_search.delete(0, "end")
        self.request_status_filter.set("(any)")
        self.request_verified_only.set(False)
        self._refresh_requests()

    def _add_request_dialog(self):
        """Open a form to add a request with one or more item lines."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add request")
        dialog.transient(self.root)

        header_fields = ("Case reference", "Postcode area", "Urgency (1-3)", "Referral source")
        header = {}
        for row, label in enumerate(header_fields):
            ttk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=5, pady=3)
            if label == "Urgency (1-3)":
                widget = ttk.Combobox(dialog, values=("1", "2", "3"), state="readonly")
            else:
                widget = ttk.Entry(dialog)
            widget.grid(row=row, column=1, padx=5, pady=3)
            header[label] = widget

        ttk.Label(dialog, text="Item lines").grid(row=4, column=0, columnspan=2, pady=(10, 2))

        line_fields = ("Category", "Item name", "Variant (optional)", "Requested quantity")
        line_inputs = {}
        for offset, label in enumerate(line_fields):
            ttk.Label(dialog, text=label).grid(row=5 + offset, column=0, sticky="w", padx=5, pady=2)
            if label == "Category":
                widget = ttk.Combobox(dialog, values=list(CATEGORIES), state="readonly")
            else:
                widget = ttk.Entry(dialog)
            widget.grid(row=5 + offset, column=1, padx=5, pady=2)
            line_inputs[label] = widget

        lines = []
        added = tk.Listbox(dialog, height=4, width=44)
        added.grid(row=9, column=0, columnspan=2, padx=5, pady=5)

        def add_line():
            try:
                requested = int(line_inputs["Requested quantity"].get().strip())
            except ValueError:
                messagebox.showerror("Add request", "Requested quantity must be a whole number.")
                return
            line = {
                "category": line_inputs["Category"].get().strip(),
                "item_name": line_inputs["Item name"].get().strip(),
                "variant": line_inputs["Variant (optional)"].get().strip(),
                "requested": requested,
            }
            lines.append(line)
            added.insert("end", f"{line['item_name']} ({line['category']}) x{requested}")
            for label, widget in line_inputs.items():
                if label == "Category":
                    widget.set("")
                else:
                    widget.delete(0, "end")

        def submit():
            try:
                urgency = int(header["Urgency (1-3)"].get().strip())
            except ValueError:
                messagebox.showerror("Add request", "Urgency must be a whole number (1-3).")
                return
            try:
                request = create_request(
                    self.requests,
                    header["Case reference"].get().strip(),
                    header["Postcode area"].get().strip(),
                    urgency,
                    header["Referral source"].get().strip(),
                    lines,
                )
            except ValidationError as error:
                messagebox.showerror("Add request", str(error))
                return
            self.save()
            self._refresh_requests()
            dialog.destroy()
            messagebox.showinfo(
                "Add request",
                f"Added request {request.request_id} with {len(request.items)} line(s).")

        ttk.Button(dialog, text="Add line", command=add_line).grid(row=10, column=0, pady=6)
        ttk.Button(dialog, text="Create request", command=submit).grid(row=10, column=1, pady=6)

    def _selected_request_id(self):
        """Return the request id for the current selection (a request row or one of its lines)."""
        selection = self.requests_tree.selection()
        if not selection:
            return None
        item = selection[0]
        parent = self.requests_tree.parent(item)
        request_row = parent if parent else item
        return self.requests_tree.item(request_row, "text")

    def _edit_selected_request(self):
        """Open a form to edit the selected request's details (not its item lines)."""
        request_id = self._selected_request_id()
        if request_id is None:
            messagebox.showinfo("Edit request", "Select a request first.")
            return
        try:
            request = get_request(self.requests, request_id)
        except RequestError as error:
            messagebox.showerror("Edit request", str(error))
            return

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Edit request {request_id}")
        dialog.transient(self.root)

        ttk.Label(dialog, text="Case reference").grid(row=0, column=0, sticky="w", padx=5, pady=4)
        case_reference = ttk.Entry(dialog)
        case_reference.insert(0, request.case_reference)
        case_reference.grid(row=0, column=1, padx=5, pady=4)

        ttk.Label(dialog, text="Postcode area").grid(row=1, column=0, sticky="w", padx=5, pady=4)
        postcode_area = ttk.Entry(dialog)
        postcode_area.insert(0, request.postcode_area)
        postcode_area.grid(row=1, column=1, padx=5, pady=4)

        ttk.Label(dialog, text="Urgency (1-3)").grid(row=2, column=0, sticky="w", padx=5, pady=4)
        urgency = ttk.Combobox(dialog, values=("1", "2", "3"), state="readonly")
        urgency.set(str(request.urgency))
        urgency.grid(row=2, column=1, padx=5, pady=4)

        ttk.Label(dialog, text="Referral source").grid(row=3, column=0, sticky="w", padx=5, pady=4)
        referral_source = ttk.Entry(dialog)
        referral_source.insert(0, request.referral_source)
        referral_source.grid(row=3, column=1, padx=5, pady=4)

        def submit():
            try:
                update_request(
                    self.requests,
                    request_id,
                    case_reference=case_reference.get().strip(),
                    postcode_area=postcode_area.get().strip(),
                    urgency=int(urgency.get().strip()),
                    referral_source=referral_source.get().strip(),
                )
            except (RequestError, ValidationError) as error:
                messagebox.showerror("Edit request", str(error))
                return
            self.save()
            self._refresh_requests()
            dialog.destroy()
            messagebox.showinfo("Edit request", f"Updated request {request_id}.")

        ttk.Button(dialog, text="Save", command=submit).grid(
            row=4, column=0, columnspan=2, pady=8)

    def _verify_selected_request(self):
        """Verify the request selected in the tree."""
        request_id = self._selected_request_id()
        if request_id is None:
            messagebox.showinfo("Verify request", "Select a request first.")
            return
        try:
            verify_request(self.requests, request_id)
        except RequestError as error:
            messagebox.showerror("Verify request", str(error))
            return
        self.save()
        self._refresh_requests()
        messagebox.showinfo("Verify request", f"Verified request {request_id}.")

    def _cancel_selected_request(self):
        """Release the selected request's reservations, then cancel it."""
        request_id = self._selected_request_id()
        if request_id is None:
            messagebox.showinfo("Cancel request", "Select a request first.")
            return
        try:
            release_request_reservations(self.offers, self.requests, self.allocations, request_id)
            cancel_request(self.requests, request_id)
        except (RequestError, AllocationError) as error:
            messagebox.showerror("Cancel request", str(error))
            return
        self.save()
        self._refresh_requests()
        self._refresh_offers()
        self._refresh_reservations()
        messagebox.showinfo(
            "Cancel request",
            f"Cancelled request {request_id} and released its reservations.")

    def _build_matching_tab(self):
        """Create the Matching & Reservations tab: matches for an offer and active reservations."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Matching & Reservations")

        match_bar = ttk.Frame(frame)
        match_bar.pack(fill="x", padx=5, pady=5)
        ttk.Label(match_bar, text="Offer id:").pack(side="left")
        self.match_offer_combo = ttk.Combobox(match_bar, width=12, state="readonly")
        self.match_offer_combo["postcommand"] = self._refresh_match_offers
        self.match_offer_combo.pack(side="left", padx=5)
        ttk.Button(match_bar, text="Show matches", command=self._show_matches).pack(side="left")

        match_columns = ("request", "line", "score", "detail", "outstanding")
        match_headings = ("Request", "Line", "Score", "Detail", "Outstanding")
        self.matches_tree = ttk.Treeview(frame, columns=match_columns, show="headings", height=6)
        for column, heading in zip(match_columns, match_headings):
            self.matches_tree.heading(column, text=heading)
            self.matches_tree.column(column, width=110, anchor="w")
        self.matches_tree.pack(fill="both", expand=True, padx=5, pady=5)
        ttk.Button(frame, text="Reserve selected match",
                   command=self._reserve_selected_match).pack(anchor="w", padx=5)

        ttk.Label(frame, text="Active reservations").pack(anchor="w", padx=5)
        res_columns = ("offer", "line", "reserved", "collected", "status")
        res_headings = ("Offer", "Line", "Reserved", "Collected", "Status")
        self.reservations_tree = ttk.Treeview(frame, columns=res_columns, height=6)
        self.reservations_tree.heading("#0", text="Allocation")
        self.reservations_tree.column("#0", width=90, anchor="w")
        for column, heading in zip(res_columns, res_headings):
            self.reservations_tree.heading(column, text=heading)
            self.reservations_tree.column(column, width=90, anchor="w")
        self.reservations_tree.pack(fill="both", expand=True, padx=5, pady=5)

        res_buttons = ttk.Frame(frame)
        res_buttons.pack(fill="x", padx=5, pady=5)
        ttk.Button(res_buttons, text="Collect selected",
                   command=self._collect_selected_reservation).pack(side="left")
        ttk.Button(res_buttons, text="Release selected",
                   command=self._release_selected_reservation).pack(side="left", padx=5)
        ttk.Button(res_buttons, text="Run expiry check",
                   command=self._run_expiry_check).pack(side="left", padx=5)

        self._refresh_reservations()

    def _refresh_match_offers(self):
        """Fill the offer-id dropdown with the ids of the current active offers.

        Tk runs this (via postcommand) just before the list opens, so the choices
        always match the offers that exist right now.
        """
        self.match_offer_combo["values"] = [
            offer.offer_id for offer in list_offers(self.offers)
        ]

    def _show_matches(self):
        """Rank the request lines the entered offer could help, like the CLI."""
        self.matches_tree.delete(*self.matches_tree.get_children())
        offer_id = self.match_offer_combo.get().strip()
        try:
            offer = get_offer(self.offers, offer_id)
        except InventoryError as error:
            messagebox.showerror("Matches", str(error))
            return
        candidates = rank_candidates(offer, self.requests, datetime.now(timezone.utc))
        if not candidates:
            messagebox.showinfo("Matches", "No eligible requests for this offer.")
            return
        for c in candidates:
            detail = f"urgency {c.urgency}, waited {c.waiting_days}d, area {c.area_bonus}"
            self.matches_tree.insert("", "end", values=(
                c.request.request_id, c.line.requested_item_id, c.score, detail,
                c.line.outstanding))

    def _refresh_reservations(self):
        """Reload the reservations tree with the active allocations."""
        self.reservations_tree.delete(*self.reservations_tree.get_children())
        active = (AllocationStatus.RESERVED, AllocationStatus.PARTIALLY_COLLECTED)
        for allocation in self.allocations:
            if allocation.status in active:
                self.reservations_tree.insert(
                    "", "end", text=allocation.allocation_id,
                    values=(allocation.offer_id, allocation.requested_item_id,
                            allocation.reserved_remaining, allocation.collected,
                            allocation.status))

    def _reserve_selected_match(self):
        """Reserve stock from the entered offer against the selected match line."""
        offer_id = self.match_offer_combo.get().strip()
        selection = self.matches_tree.selection()
        if not offer_id or not selection:
            messagebox.showinfo("Reserve", "Enter an offer id and select a match row first.")
            return
        requested_item_id = self.matches_tree.item(selection[0], "values")[1]
        quantity = simpledialog.askinteger("Reserve", "Quantity to reserve:",
                                           parent=self.root, minvalue=1)
        if quantity is None:
            return
        try:
            allocation = reserve(self.offers, self.requests, self.allocations,
                                 offer_id, requested_item_id, quantity)
        except AllocationError as error:
            messagebox.showerror("Reserve", str(error))
            return
        self.save()
        self._refresh_offers()
        self._refresh_reservations()
        self.matches_tree.delete(*self.matches_tree.get_children())
        messagebox.showinfo("Reserve", f"Reserved {quantity} as {allocation.allocation_id}.")

    def _collect_selected_reservation(self):
        """Collect a quantity from the selected reservation."""
        selection = self.reservations_tree.selection()
        if not selection:
            messagebox.showinfo("Collect", "Select a reservation first.")
            return
        allocation_id = self.reservations_tree.item(selection[0], "text")
        quantity = simpledialog.askinteger("Collect", "Quantity to collect:",
                                           parent=self.root, minvalue=1)
        if quantity is None:
            return
        try:
            collect(self.offers, self.requests, self.allocations, allocation_id, quantity)
        except AllocationError as error:
            messagebox.showerror("Collect", str(error))
            return
        self.save()
        self._refresh_offers()
        self._refresh_requests()
        self._refresh_reservations()
        messagebox.showinfo("Collect", f"Collected {quantity} from {allocation_id}.")

    def _release_selected_reservation(self):
        """Release the selected reservation, returning its remaining reserved stock."""
        selection = self.reservations_tree.selection()
        if not selection:
            messagebox.showinfo("Release", "Select a reservation first.")
            return
        allocation_id = self.reservations_tree.item(selection[0], "text")
        try:
            release(self.offers, self.allocations, allocation_id)
        except AllocationError as error:
            messagebox.showerror("Release", str(error))
            return
        self.save()
        self._refresh_offers()
        self._refresh_reservations()
        messagebox.showinfo("Release", f"Released {allocation_id}.")

    def _run_expiry_check(self):
        """Release any reservations whose 48-hour deadline has passed, right now.

        The same expiry runs once at start-up; this lets the coordinator trigger it
        during a session without restarting, so overdue stock returns to available.
        """
        released = expire(self.offers, self.allocations, datetime.now(timezone.utc))
        self.save()
        self._refresh_offers()
        self._refresh_reservations()
        if released:
            ids = ", ".join(a.allocation_id for a in released)
            messagebox.showinfo("Expiry check",
                                f"Released {len(released)} overdue reservation(s): {ids}.")
        else:
            messagebox.showinfo("Expiry check",
                                "No reservations have passed their 48-hour deadline.")

    def _build_reports_tab(self):
        """Create the Reports tab: a shortages table and a summary."""
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text="Reports")

        report_btns = ttk.Frame(frame)
        report_btns.pack(fill="x", padx=5, pady=5)
        ttk.Button(report_btns, text="Refresh reports",
                   command=self._refresh_reports).pack(side="left")
        ttk.Button(report_btns, text="Export shortage report",
                   command=self._export_shortage).pack(side="left", padx=5)

        ttk.Label(frame, text="Shortages").pack(anchor="w", padx=5)
        columns = ("item", "category", "demand", "available", "shortage")
        headings = ("Item", "Category", "Demand", "Available", "Short")
        self.shortages_tree = ttk.Treeview(frame, columns=columns, show="headings", height=7)
        for column, heading in zip(columns, headings):
            self.shortages_tree.heading(column, text=heading)
            self.shortages_tree.column(column, width=110, anchor="w")
        self.shortages_tree.pack(fill="both", expand=True, padx=5, pady=5)

        ttk.Label(frame, text="Summary").pack(anchor="w", padx=5)
        self.summary_label = ttk.Label(frame, justify="left", anchor="w")
        self.summary_label.pack(fill="x", padx=5, pady=5)

        ttk.Label(frame, text="Food-expiry warnings").pack(anchor="w", padx=5)
        expiry_columns = ("flag", "offer", "item", "expiry", "available", "reserved")
        expiry_headings = ("Status", "Offer", "Item", "Expiry", "Available", "Reserved")
        self.expiry_tree = ttk.Treeview(frame, columns=expiry_columns, show="headings", height=6)
        for column, heading in zip(expiry_columns, expiry_headings):
            self.expiry_tree.heading(column, text=heading)
            self.expiry_tree.column(column, width=90, anchor="w")
        self.expiry_tree.pack(fill="both", expand=True, padx=5, pady=5)

        self._refresh_reports()

    def _refresh_reports(self):
        """Recompute the shortage report and summary from the current data."""
        self.shortages_tree.delete(*self.shortages_tree.get_children())
        for row in shortage_report(self.offers, self.requests):
            if row["shortage"] > 0:
                self.shortages_tree.insert("", "end", values=(
                    row["item_name"], row["category"], row["demand"],
                    row["available"], row["shortage"]))
        summary = summary_report(self.offers, self.requests)
        self.summary_label.config(text=(
            f"Active offers: {summary['offers_active']}\n"
            f"Stock - available {summary['stock_available']}, "
            f"reserved {summary['stock_reserved']}, collected {summary['stock_collected']}\n"
            f"Requests - open {summary['requests_open']}, "
            f"fulfilled {summary['requests_fulfilled']}, cancelled {summary['requests_cancelled']}\n"
            f"Total outstanding demand: {summary['outstanding_quantity']}"))

        self.expiry_tree.delete(*self.expiry_tree.get_children())
        warnings = expiring_offers(self.offers, datetime.now(timezone.utc))
        for flag_label, rows in (("EXPIRED", warnings["expired"]),
                                 ("Expiring", warnings["expiring"])):
            for row in rows:
                self.expiry_tree.insert("", "end", values=(
                    flag_label, row["offer_id"], row["item_name"],
                    row["expiry_date"].date(), row["available"], row["reserved"]))

    def _export_shortage(self):
        """Export the current shortage report (rows with a shortage) to a CSV file."""
        rows = [row for row in shortage_report(self.offers, self.requests)
                if row["shortage"] > 0]
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export shortage report",
            defaultextension=".csv", initialfile="shortage_report.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        try:
            count = write_shortage_csv(path, rows)
        except OSError as error:
            messagebox.showerror("Export", str(error))
            return
        messagebox.showinfo("Export", f"Exported {count} shortage row(s) to {path}.")


def run_app(offers, requests, allocations, save):
    """Open the main window and run until the coordinator closes the window."""
    root = tk.Tk()
    DonationHubApp(root, offers, requests, allocations, save)
    root.mainloop()
    save()
