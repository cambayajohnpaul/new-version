"""Menu bar: File / Edit / View / Tools / Help, backups, keyboard shortcuts and the About window."""
import os
import shutil
import tkinter as tk
from datetime import datetime
from decimal import Decimal, InvalidOperation
from tkinter import filedialog, messagebox, ttk

from constants import DATA_FILE, HEADS, PRIMARY_COLOR, TAB_BG, fmt
from data import DataMixin
from exports import write_pdf, write_xlsx

APP_NAME = "Accounting App"
APP_VERSION = "1.0"
BACKUP_LIMIT = 20     # newest backups kept
BACKUP_DIR = os.path.join(os.path.dirname(DATA_FILE), "backups")
BACKUP_PREFIX = "accounting_data-"

ABOUT_BLUE = "#0f6cbd"
ABOUT_BLUE_DARK = "#0b5a9e"



class MenuMixin(DataMixin):
    # ================= menu bar =================
    def build_menu(self, nb):
        self.nb = nb
        bar = tk.Menu(self.root)
        self.root.config(menu=bar)

        # File
        file_menu = tk.Menu(bar, tearoff=0)
        export_menu = tk.Menu(file_menu, tearoff=0)
        export_menu.add_command(label="Export CSV", command=self.export_worksheet_csv)
        export_menu.add_command(label="Export Excel", command=self.export_worksheet_excel)
        export_menu.add_command(label="Export PDF", command=self.export_worksheet_pdf)
        export_menu.add_separator()
        export_menu.add_command(label="Export Ledger CSV", command=self.export_ledger_csv)
        file_menu.add_cascade(label="Export", menu=export_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        bar.add_cascade(label="File", menu=file_menu)

        # Edit
        edit_menu = tk.Menu(bar, tearoff=0)
        edit_menu.add_command(label="New Entry", accelerator="Ctrl+N", command=self.new_entry)
        edit_menu.add_separator()
        edit_menu.add_command(label="Delete Entry", accelerator="Del", command=self.delete_selected_entry)
        edit_menu.add_command(label="Select All Entries", accelerator="Ctrl+A", command=self.select_all_entries)
        edit_menu.add_separator()
        edit_menu.add_command(label="Search Journal", accelerator="Ctrl+F", command=self.focus_search)
        bar.add_cascade(label="Edit", menu=edit_menu)

        # View
        view_menu = tk.Menu(bar, tearoff=0)
        view_menu.add_command(label="Refresh", accelerator="F5", command=self.refresh)
        bar.add_cascade(label="View", menu=view_menu)

        # Tools
        tools_menu = tk.Menu(bar, tearoff=0)
        tools_menu.add_command(label="Validate Data", command=self.validate_data)
        tools_menu.add_command(label="Backup Manager...", command=self.backup_manager)
        bar.add_cascade(label="Tools", menu=tools_menu)

        # Help
        help_menu = tk.Menu(bar, tearoff=0)
        help_menu.add_command(label="Keyboard Shortcuts", command=self.show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self.show_about)
        bar.add_cascade(label="Help", menu=help_menu)

        self.root.bind_all("<Control-n>", lambda _: self._shortcut(self.new_entry))
        self.root.bind_all("<Control-N>", lambda _: self._shortcut(self.new_entry))  # Caps Lock on
        self.root.bind_all("<Delete>", lambda _: self._shortcut(self.delete_selected_entry, skip_text_fields=True))
        self.root.bind_all("<F5>", lambda _: self._shortcut(self.refresh))
        for key in ("<Control-f>", "<Control-F>"):
            self.root.bind_all(key, lambda _: self._shortcut(self.focus_search))
        for key in ("<Control-a>", "<Control-A>"):
            self.root.bind_all(key, lambda _: self._shortcut(self.select_all_entries, skip_text_fields=True))

    def _shortcut(self, action, skip_text_fields=False):
        """Run a keyboard shortcut only from the main window (and not while typing, if asked)."""
        try:
            widget = self.root.focus_get()
        except KeyError:  # combobox pop-up lists can confuse focus_get
            widget = None
        if widget is not None and widget.winfo_toplevel() is not self.root:
            return
        if skip_text_fields and isinstance(widget, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text)):
            return
        action()

    # ================= File > Export =================
    def _worksheet_table(self):
        self.refresh_worksheet()
        headers = ["Account Name"] + HEADS
        rows = [([name] + list(cells), tag in ("total", "grand")) for name, cells, tag in self.ws_rows]
        return headers, rows

    def export_worksheet_excel(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="worksheet.xlsx",
                                            filetypes=[("Excel workbook", "*.xlsx")])
        if not path:
            return
        headers, rows = self._worksheet_table()
        try:
            write_xlsx(path, "Worksheet", headers, rows)
        except OSError as err:
            return messagebox.showerror("Export failed", str(err))
        messagebox.showinfo("Export", f"Worksheet exported to {os.path.basename(path)}")

    def export_worksheet_pdf(self):
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile="worksheet.pdf",
                                            filetypes=[("PDF file", "*.pdf")])
        if not path:
            return
        headers, rows = self._worksheet_table()
        text_rows = [([values[0]] + [fmt(v) for v in values[1:]], bold) for values, bold in rows]
        try:
            write_pdf(path, "Accounting Worksheet", headers, text_rows)
        except OSError as err:
            return messagebox.showerror("Export failed", str(err))
        messagebox.showinfo("Export", f"Worksheet exported to {os.path.basename(path)}")

    # ================= Edit =================
    def new_entry(self):
        self.nb.select(0)
        self.cb_dr.focus_set()

    def delete_selected_entry(self):
        tab = self.nb.index("current")
        if tab == 0:
            self.delete_journal_entry()
        elif tab == 1:
            self.delete_ledger_entry()
        else:
            messagebox.showinfo("Delete", "Open the Journal or Ledger tab and select an entry first.")

    # ================= Tools =================
    def validate_data(self):
        names = set(self.all_account_names())
        problems = []
        for i, e in enumerate(self.entries, 1):
            try:
                amount = Decimal(e["amount"])
                if not amount.is_finite() or amount <= 0:
                    problems.append(f"Entry {i}: the amount must be greater than 0.")
            except (InvalidOperation, KeyError, TypeError):
                problems.append(f"Entry {i}: the amount is not a valid number.")
            for side in ("debit", "credit"):
                if e.get(side) not in names:
                    problems.append(f"Entry {i}: the {side} account '{e.get(side)}' does not exist.")
            if e.get("debit") == e.get("credit"):
                problems.append(f"Entry {i}: the debit and credit accounts are the same.")
        if not problems:
            _, ok = self.compute_worksheet()
            unbalanced = [name for name, balanced in ok.items() if not balanced]
            if unbalanced:
                problems.append("Worksheet columns out of balance: " + ", ".join(unbalanced))
        if not problems:
            return messagebox.showinfo("Validation", "All entries valid.")
        shown = "\n".join(problems[:12])
        extra = f"\n...and {len(problems) - 12} more." if len(problems) > 12 else ""
        messagebox.showwarning("Validation", f"{len(problems)} problem(s) found:\n\n{shown}{extra}")

    # ---------- backups ----------
    def save(self):
        """Back up the previous data file, then save as usual."""
        self._backup_current_file()
        return super().save()

    def _list_backups(self):
        """Backup file paths, newest first."""
        try:
            names = [n for n in os.listdir(BACKUP_DIR) if n.startswith(BACKUP_PREFIX) and n.endswith(".json")]
        except OSError:
            return []
        return [os.path.join(BACKUP_DIR, n) for n in sorted(names, reverse=True)]

    @staticmethod
    def _same_content(first, second):
        try:
            with open(first, "rb") as a, open(second, "rb") as b:
                return a.read() == b.read()
        except OSError:
            return False

    def _backup_current_file(self, force=False):
        """Copy the data file into the backups folder. Returns True if a backup was made."""
        if getattr(self, "_data_load_failed", False) or not os.path.isfile(DATA_FILE):
            return False
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            existing = self._list_backups()
            if not force and existing and self._same_content(DATA_FILE, existing[0]):
                return False
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            shutil.copy2(DATA_FILE, os.path.join(BACKUP_DIR, f"{BACKUP_PREFIX}{stamp}.json"))
            for old in self._list_backups()[BACKUP_LIMIT:]:
                os.remove(old)
            return True
        except OSError:
            return False  # a failed backup must never block saving

    def backup_manager(self):
        backups = self._list_backups()
        if not backups:
            return messagebox.showinfo("Backup Manager", "No backups found.")
        latest = datetime.fromtimestamp(os.path.getmtime(backups[0])).strftime("%b %d, %Y  %I:%M:%S %p")
        if not messagebox.askyesno(
                "Backup Manager",
                f"Backups found: {len(backups)}\nLatest: {latest}\n\n"
                "Restore the latest backup?\nYour current data is backed up first."):
            return
        self._restore_backup(backups[0])

    def _restore_backup(self, backup_path):
        try:
            with open(backup_path, "rb") as f:
                content = f.read()  # read first: backing up below may rotate this file out
            self._backup_current_file()
            temp_path = DATA_FILE + ".restore.tmp"
            with open(temp_path, "wb") as f:
                f.write(content)
            os.replace(temp_path, DATA_FILE)
        except OSError as err:
            return messagebox.showerror("Restore failed", str(err))
        self.load()
        self.refresh()
        messagebox.showinfo("Backup Manager", "Backup restored.")

    # ================= Help =================
    def show_shortcuts(self):
        messagebox.showinfo(
            "Keyboard Shortcuts",
            "Keyboard Shortcuts:\n\n"
            "Ctrl + N     - New Entry (focus debit account)\n"
            "Ctrl + F      - Search (Journal tab)\n"
            "Del            - Delete selected entries\n"
            "F5             - Refresh\n"
            "Enter         - Submit form (when editing)\n"
            "Escape       - Close dialogs\n"
            "Tab            - Navigate fields\n"
            "Click          - Unlock field for editing\n"
            "Click outside - Lock all fields\n"
            "Ctrl + click  - Select entries, one at a time\n"
            "Shift + click - Select a range of entries\n"
            "Ctrl + A      - Select all entries\n\n"
            "Note: Data saves automatically on every change.")

    def show_about(self):
        dlg = self._open_dialog(f"About {APP_NAME}")
        body = ttk.Frame(dlg, padding=(26, 20))
        body.pack(fill="both", expand=True)
        heading = ("Segoe UI", 10, "bold")
        wrap = 620

        ttk.Label(body, text=APP_NAME, foreground=PRIMARY_COLOR, font=("Segoe UI", 18, "bold")).pack()
        ttk.Label(body, text="Journal  \u2022  Ledger  \u2022  Balance Sheet", foreground=PRIMARY_COLOR,
                  font=heading).pack(pady=(2, 10))
        ttk.Separator(body).pack(fill="x", pady=4)

        ttk.Label(body, text="Developers", foreground=PRIMARY_COLOR, font=heading).pack(anchor="w", pady=(6, 2))
        ttk.Label(body, text="BSIT 2nd Year, 1st Semester - Group 2").pack(anchor="w")
        ttk.Separator(body).pack(fill="x", pady=8)

        ttk.Label(body, text="About the Application", foreground=PRIMARY_COLOR,
                  font=heading).pack(anchor="w", pady=(0, 2))
        ttk.Label(body, wraplength=wrap, justify="left",
                  text="Accounting App turns your transactions into finished figures. " \
                  "Journal entries are posted to the ledger as soon as you save them, and the worksheet updates by itself, " \
                  "so you can check that debits and credits balance and share the results as a file.").pack(anchor="w")
        ttk.Separator(body).pack(fill="x", pady=8)

        ttk.Label(body, text="Key Features", foreground=PRIMARY_COLOR, font=heading).pack(anchor="w", pady=(0, 2))
        features = (
            "Zero-setup: runs on just Python, with Excel and PDF export built in.",
            "Complete accounting cycle: Journal \u2192 Ledger \u2192 12-Column Worksheet.",
            f"Automatic backups on every save (newest {BACKUP_LIMIT} kept).",
            "Data validation and corruption recovery with backup guidance.",
            "Edit entries by double-clicking them in the Journal.",
            "Search and filter Journal transactions instantly (Ctrl+F).",
            "Cached ledger for fast performance.",
            "Export to CSV, Excel (.xlsx), and PDF.",
        )
        ttk.Label(body, text="\n".join("\u2022 " + f for f in features), justify="left",
                  wraplength=wrap).pack(anchor="w")
        ttk.Separator(body).pack(fill="x", pady=8)

        footer = ttk.Frame(body)
        footer.pack(fill="x")
        ttk.Label(footer, text=f"Version {APP_VERSION}  |  Data saved to {os.path.basename(DATA_FILE)}",
                  font=("Segoe UI", 8)).pack(side="left")
        tk.Button(footer, text="Close", command=dlg.destroy, background=ABOUT_BLUE, foreground="white",
                  activebackground=ABOUT_BLUE_DARK, activeforeground="white", relief="flat", borderwidth=0,
                  font=("Segoe UI", 10, "bold"), padx=26, pady=6, cursor="hand2").pack(side="right")
        self._show_dialog(dlg)

    # ================= dialog helpers =================
    def _open_dialog(self, title):
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.transient(self.root)
        dlg.resizable(False, False)
        dlg.configure(background=TAB_BG)
        return dlg

    def _show_dialog(self, dlg):
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dlg.winfo_reqheight()) // 3
        dlg.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        dlg.bind("<Escape>", lambda _: dlg.destroy())
        dlg.wait_visibility()
        dlg.grab_set()
        dlg.focus_set()