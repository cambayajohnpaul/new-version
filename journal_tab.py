"""Tab 1: Journal Entry screen."""
import tkinter as tk
from datetime import datetime
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk

from constants import ASSET, TYPES, fmt, DATE_PARSE, DATE_FORMAT_DT, DATETIME_PARSE


class JournalMixin:
    def build_journal(self, nb):
        tab = ttk.Frame(nb, padding=10)
        nb.add(tab, text="  Journal  ")
        form = ttk.LabelFrame(tab, text="New transaction", padding=10)
        form.pack(fill="x")

        self.v_date = tk.StringVar(value=DATE_FORMAT_DT(DATE_PARSE(None)))
        self.v_dr, self.v_cr, self.v_amt, self.v_desc = (tk.StringVar() for _ in range(4))
        self.v_adj = tk.BooleanVar()
        self.e_date = ttk.Entry(form, textvariable=self.v_date, width=13)
        self.cb_dr = ttk.Combobox(form, textvariable=self.v_dr, width=30)
        self.cb_cr = ttk.Combobox(form, textvariable=self.v_cr, width=30)
        self.e_amt = ttk.Entry(form, textvariable=self.v_amt, width=14, justify="right")
        self.e_desc = ttk.Entry(form, textvariable=self.v_desc, width=36)
        fields = [("Date", self.e_date), ("Debit account", self.cb_dr), ("Credit account", self.cb_cr),
                  ("Amount", self.e_amt), ("Description", self.e_desc)]
        for c, (label, w) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=0, column=c, sticky="w", padx=4)
            w.grid(row=1, column=c, sticky="ew", padx=4, pady=(2, 6))
            w.bind("<Return>", lambda _: self.add_entry())
        for cb in (self.cb_dr, self.cb_cr):
            cb.bind("<KeyRelease>", self.filter_accounts)
        for c in (1, 2):
            form.columnconfigure(c, weight=1)
        form.columnconfigure(4, weight=2)

        bar = ttk.Frame(form)
        bar.grid(row=2, column=0, columnspan=5, sticky="ew")
        ttk.Checkbutton(bar, text="Adjusting entry (goes to the Adjustments columns)",
                        variable=self.v_adj).pack(side="left", padx=4)
        ttk.Button(bar, text="Add Entry", style="Accent.TButton", command=self.add_entry).pack(side="right", padx=4)

        self.status = tk.StringVar(value="Pick or type the accounts, enter the amount, then press Enter.")
        ttk.Label(tab, textvariable=self.status, foreground="#555").pack(anchor="w", pady=(6, 4))

        # Search bar (Ctrl+F): filters the journal while you type.
        search = ttk.Frame(tab)
        search.pack(fill="x", pady=(0, 4))
        ttk.Label(search, text="Search:").pack(side="left", padx=(0, 6))
        self.v_search = tk.StringVar()
        self.e_search = ttk.Entry(search, textvariable=self.v_search, width=34)
        self.e_search.pack(side="left")
        ttk.Button(search, text="Clear", command=self.clear_search).pack(side="left", padx=6)
        self.v_search_info = tk.StringVar()
        ttk.Label(search, textvariable=self.v_search_info).pack(side="left", padx=6)
        self.e_search.bind("<Escape>", lambda _: self.clear_search())

        self.jt = self.make_tree(tab, ("date", "part", "dr", "cr"), ("Date", "Particulars", "Dr", "Cr"),
                                 (150, 520, 130, 130), left=("date", "part"), selectmode="extended")
        self.jt.bind("<Double-1>", self.on_journal_double_click)
        self.v_search.trace_add("write", lambda *_: self.refresh_journal())
        self.jt.tag_configure("adj", background="#fff3cd", font=("Segoe UI", 10, "bold"))
        self.jt.tag_configure("desc", foreground="#666", font=("Segoe UI", 9, "italic"))
        self.jt.tag_configure("rev", background="#e0f7fa", foreground="#006064")
        self.jt.tag_configure("exp", background="#fdf0f0", foreground="#c62828")
        self.jt.tag_configure("asset", background="#e8f4f8", foreground="#0277bd")
        self.jt.tag_configure("badge", foreground="#333", font=("Segoe UI", 8, "bold"))

        btns = ttk.Frame(tab)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Delete Selected Entry", command=self.delete_journal_entry).pack(side="left")
        ttk.Button(btns, text="Reset All", command=self.reset_all).pack(side="left", padx=8)
        ttk.Label(btns, text="Double-click an entry to edit it.").pack(side="left", padx=8)
        self.setup_field_locking()

    # ---------- locked fields: click a field to unlock it, click outside to lock them all ----------
    def setup_field_locking(self):
        self._form_fields = (self.e_date, self.cb_dr, self.cb_cr, self.e_amt, self.e_desc)
        for w in self._form_fields:
            w.bind("<FocusIn>", lambda e: e.widget.state(["!readonly"]), add="+")
            w.bind("<FocusOut>", lambda e: e.widget.state(["readonly"]), add="+")
            w.state(["readonly"])
        self.root.bind_all("<Button-1>", self._click_outside, add="+")

    def lock_form(self):
        for w in self._form_fields:
            w.state(["readonly"])

    def _click_outside(self, event):
        try:
            widget = event.widget
            if widget.winfo_toplevel() is not self.root:
                return
            # Only plain, non-focusable widgets need help; tables, fields and buttons move the focus themselves.
            if widget.winfo_class() in ("TLabel", "TFrame", "TLabelframe", "TNotebook", "Canvas", "TButton",
                                        "TCheckbutton"):
                self.root.focus_set()
                self.lock_form()
        except (tk.TclError, AttributeError, KeyError):
            pass

    # ---------- search ----------
    def focus_search(self):
        self.nb.select(0)
        self.e_search.focus_set()
        self.e_search.selection_range(0, "end")

    def clear_search(self):
        self.v_search.set("")

    def _entry_matches(self, e, terms):
        text = " ".join((DATE_FORMAT_DT(e["date"]), e["date"].isoformat(), e["debit"], e["credit"],
                         e["amount"], fmt(Decimal(e["amount"])), e.get("desc", ""),
                         "adjusting adj" if e["adj"] else "")).lower()
        return all(t in text for t in terms)

    def get_account_type(self, account_name):
        """Return account type for visual styling."""
        return self.types().get(account_name, "OTHER")

    def filter_accounts(self, ev):
        if ev.keysym in ("Up", "Down", "Left", "Right", "Return", "Tab", "Escape", "Shift_L", "Shift_R"):
            return
        t = ev.widget.get().strip().lower()
        names = self.all_account_names()
        ev.widget["values"] = [n for n in names if t in n.lower()]

    def ask_type(self, name):
        dlg = tk.Toplevel(self.root)
        dlg.title("New account")
        dlg.transient(self.root)
        dlg.resizable(False, False)
        dlg.geometry(f"+{self.root.winfo_rootx() + 420}+{self.root.winfo_rooty() + 260}")
        ttk.Label(dlg, text=f'"{name}" is not in the list.\nWhat type of account is it?',
                  padding=14, justify="center").pack()
        var = tk.StringVar(value=ASSET)
        cb = ttk.Combobox(dlg, textvariable=var, values=TYPES, state="readonly", width=24)
        cb.pack(padx=14)
        res = {"v": None}

        def ok(_=None):
            res["v"] = var.get()
            dlg.destroy()

        ttk.Button(dlg, text="OK", style="Accent.TButton", command=ok).pack(pady=14)
        dlg.bind("<Return>", lambda _: ok())
        dlg.bind("<Escape>", lambda _: dlg.destroy())
        cb.focus_set()
        dlg.wait_visibility()
        dlg.grab_set()
        dlg.wait_window()
        return res["v"]

    def resolve(self, raw):
        """Match typed text to a known account (any case) or ask for the type of a new one."""
        for n in self.all_account_names():
            if n.lower() == raw.lower():
                return n
        t = self.ask_type(raw)
        if t is None:
            return None
        self.custom[raw] = t
        return raw

    def check_entry_fields(self, d, dr_raw, cr_raw, amount_text, parent=None):
        """Validate the form values. Returns (date, amount, debit, credit) or None after showing an error."""
        dr_raw, cr_raw = " ".join(dr_raw.split()), " ".join(cr_raw.split())
        try:
            txt = amount_text.replace(",", "").replace("₱", "").replace("$", "").strip()
            amt = Decimal(txt)
            if not amt.is_finite() or amt <= 0:
                raise InvalidOperation
            amt = amt.quantize(Decimal("0.01"))
        except InvalidOperation:
            messagebox.showerror("Amount", "Enter a valid amount greater than 0.", parent=parent)
            return None
        if not (d.strip() and dr_raw and cr_raw):
            messagebox.showerror("Missing info", "Date, debit account and credit account are required.", parent=parent)
            return None
        if dr_raw.lower() == cr_raw.lower():
            messagebox.showerror("Same account", "Debit and credit accounts must be different.", parent=parent)
            return None
        try:
            entry_date = DATE_PARSE(d.strip())
        except ValueError as err:
            messagebox.showerror("Date", str(err), parent=parent)
            return None
        return entry_date, amt, dr_raw, cr_raw

    def add_entry(self):
        d = self.v_date.get().strip()
        checked = self.check_entry_fields(d, self.v_dr.get(), self.v_cr.get(), self.v_amt.get())
        if checked is None:
            return
        entry_date, amt, dr_raw, cr_raw = checked
        # Keep the time of day so entries on the same date stay in the order they were added.
        entry_datetime = datetime.combine(entry_date, datetime.now().time())
        custom_before = self.custom.copy()
        dr = self.resolve(dr_raw)
        if not dr:
            return
        cr = self.resolve(cr_raw)
        if not cr:
            self.custom = custom_before
            return
        self.entries.append({
            "date": entry_date,
            "debit": dr,
            "credit": cr,
            "amount": str(amt),
            "desc": self.v_desc.get().strip(),
            "adj": self.v_adj.get(),
            "datetime": entry_datetime
        })
        if not self.save():
            self.entries.pop()
            self.custom = custom_before
            return
        self.refresh()
        for v in (self.v_dr, self.v_cr, self.v_amt, self.v_desc):
            v.set("")
        self.status.set(f"Added: Dr {dr}  /  Cr {cr}  -  {fmt(amt)}")
        self.cb_dr.focus_set()

    def _selected_entries(self, tree, lookup):
        """Unique entries behind the selected rows (a row, its credit line and its note are one entry)."""
        picked = {}
        for iid in tree.selection():
            entry = lookup.get(iid)
            if entry is not None:
                picked[id(entry)] = entry
        return list(picked.values())

    def delete_entries(self, picked):
        if not picked:
            return
        question = "Delete this entry?" if len(picked) == 1 else f"Delete these {len(picked)} entries?"
        if not messagebox.askyesno("Delete entry", question):
            return
        old = self.entries
        ids = {id(e) for e in picked}
        self.entries = [e for e in old if id(e) not in ids]
        if not self.save():
            self.entries = old
            return
        self.refresh()

    def delete_journal_entry(self):
        if not self.jt.selection():
            return messagebox.showinfo("Delete", "Click an entry in the journal first.")
        picked = self._selected_entries(self.jt, self._journal_entry_by_row)
        if not picked:
            return messagebox.showinfo("Delete", "Select a transaction row, not a table heading.")
        self.delete_entries(picked)

    def select_all_entries(self):
        """Ctrl+A: select every row of the Journal or Ledger table."""
        if self.nb.index("current") == 0:
            self.jt.selection_set(self.jt.get_children())
        elif self.nb.index("current") == 1:
            rows = list(self._ledger_entry_by_row)
            if rows:
                self.lt.selection_set(rows)

    # ---------- edit an entry (double-click) ----------
    def on_journal_double_click(self, event):
        iid = self.jt.identify_row(event.y)
        entry = self._journal_entry_by_row.get(iid)
        if entry is not None:
            self.edit_journal_entry(entry)
            return "break"

    def edit_journal_entry(self, entry):
        dlg = tk.Toplevel(self.root)
        dlg.title("Edit entry")
        dlg.transient(self.root)
        dlg.resizable(False, False)
        dlg.geometry(f"+{self.root.winfo_rootx() + 300}+{self.root.winfo_rooty() + 200}")
        body = ttk.Frame(dlg, padding=14)
        body.pack()
        names = self.all_account_names()
        v_date = tk.StringVar(value=DATE_FORMAT_DT(entry["date"]))
        v_dr, v_cr = tk.StringVar(value=entry["debit"]), tk.StringVar(value=entry["credit"])
        v_amt, v_desc = tk.StringVar(value=entry["amount"]), tk.StringVar(value=entry.get("desc", ""))
        v_adj = tk.BooleanVar(value=entry["adj"])
        rows = (("Date", ttk.Entry(body, textvariable=v_date, width=32)),
                ("Debit account", ttk.Combobox(body, textvariable=v_dr, values=names, width=30)),
                ("Credit account", ttk.Combobox(body, textvariable=v_cr, values=names, width=30)),
                ("Amount", ttk.Entry(body, textvariable=v_amt, width=32)),
                ("Description", ttk.Entry(body, textvariable=v_desc, width=32)))
        for r, (label, widget) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=r, column=0, sticky="w", pady=4, padx=(0, 10))
            widget.grid(row=r, column=1, sticky="ew", pady=4)
        ttk.Checkbutton(body, text="Adjusting entry", variable=v_adj).grid(row=5, column=1, sticky="w", pady=4)

        def save_edit(_=None):
            checked = self.check_entry_fields(v_date.get(), v_dr.get(), v_cr.get(), v_amt.get(), parent=dlg)
            if checked is None:
                return
            entry_date, amt, dr_raw, cr_raw = checked
            custom_before = self.custom.copy()
            dr = self.resolve(dr_raw)
            cr = self.resolve(cr_raw) if dr else None
            dlg.grab_set()
            if not dr or not cr:
                self.custom = custom_before
                return
            before = dict(entry)
            entry.update(date=entry_date, datetime=datetime.combine(entry_date, entry["datetime"].time()),
                         debit=dr, credit=cr, amount=str(amt), desc=v_desc.get().strip(), adj=v_adj.get())
            if not self.save():
                entry.clear()
                entry.update(before)
                self.custom = custom_before
                return
            dlg.destroy()
            self.refresh()
            self.status.set(f"Updated: Dr {dr}  /  Cr {cr}  -  {fmt(amt)}")

        bar = ttk.Frame(body)
        bar.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(bar, text="Cancel", command=dlg.destroy).pack(side="right")
        ttk.Button(bar, text="Save", style="Accent.TButton", command=save_edit).pack(side="right", padx=8)
        dlg.bind("<Return>", save_edit)
        dlg.bind("<Escape>", lambda _: dlg.destroy())
        dlg.wait_visibility()
        dlg.grab_set()

    def reset_all(self):
        if messagebox.askyesno("Reset all", "Delete ALL entries and custom accounts? This cannot be undone."):
            old_entries, old_custom = self.entries, self.custom
            old_load_failed = getattr(self, "_data_load_failed", False)
            self.entries, self.custom = [], {}
            self._data_load_failed = False
            if not self.save():
                self.entries, self.custom = old_entries, old_custom
                self._data_load_failed = old_load_failed
                return
            self.refresh()

    def refresh_journal(self):
        self.jt.delete(*self.jt.get_children())
        self._journal_entry_by_row = {}
        sorted_entries = sorted(enumerate(self.entries),
                                key=lambda item: (item[1].get("datetime", item[1].get("date", "")), item[0]),
                                reverse=True)
        terms = self.v_search.get().lower().split()
        if terms:
            sorted_entries = [item for item in sorted_entries if self._entry_matches(item[1], terms)]
            self.v_search_info.set(f"Showing {len(sorted_entries)} of {len(self.entries)} entries")
        else:
            self.v_search_info.set("")
        for index, e in sorted_entries:
            a = Decimal(e["amount"])
            tag = ("adj",) if e["adj"] else ()
            when = DATE_FORMAT_DT(e["date"]) + ("  (adj)" if e["adj"] else "")
            dr_type = self.get_account_type(e["debit"])
            cr_type = self.get_account_type(e["credit"])
            dr_tag = tag + (("asset",) if dr_type == "Asset" else ())
            cr_tag = tag + (("rev",) if cr_type == "Revenue" else
                            ("exp",) if cr_type == "Expense" else
                            ("asset",) if cr_type == "Asset" else ())
            debit_iid, credit_iid = f"entry_{index}_dr", f"entry_{index}_cr"
            self.jt.insert("", "end", iid=debit_iid, values=(when, e["debit"], fmt(a), ""), tags=dr_tag)
            self.jt.insert("", "end", iid=credit_iid,
                           values=("", "      " + e["credit"], "", fmt(a)), tags=cr_tag)
            self._journal_entry_by_row[debit_iid] = e
            self._journal_entry_by_row[credit_iid] = e
            if e["desc"]:
                desc_iid = f"entry_{index}_desc"
                self.jt.insert("", "end", iid=desc_iid, values=("", f"      ({e['desc']})", "", ""),
                               tags=tag + ("desc",))
                self._journal_entry_by_row[desc_iid] = e
        kids = self.jt.get_children()
        if kids:
            self.jt.see(kids[0])