"""Tab 3: Worksheet / Balance Sheet screen."""
import tkinter as tk
from decimal import Decimal
from tkinter import filedialog, messagebox, ttk

from constants import HEADS, PRIMARY_COLOR, SECTION, SECTION_COL, TREEVIEW_SELECT, ZERO, fmt, DATE_FORMAT_DT
from data import DataMixin

# Group titles shown above each Dr / Cr pair (same order as HEADS).
WS_GROUPS = ("Trial Balance", "Adjustments", "Adjusted Trial Balance",
             "Income Statement", "Owner's Equity", "Balance Sheet")

# Grid-line look: thin grey lines between cells, stronger ones between column groups,
# and a blue line under the heading.
WS_ROW_HEIGHT = 28
WS_LINE = "#e1e6ea"
WS_GROUP_LINE = "#c5d0d9"
WS_HEADER_LINE = "#2f6fb2"


class WorksheetMixin(DataMixin):
    def build_worksheet(self, nb):
        tab = ttk.Frame(nb, padding=10)
        nb.add(tab, text="  Worksheet  ")
        self.ws_ledger_data = []
        # The balanced-columns check is still computed on every refresh; Tools > Validate Data
        # reports it.
        self.ws_status = tk.StringVar()
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="Export CSV", command=self.export_worksheet_csv).pack(side="left", padx=(0, 8))
        ttk.Button(top, text="Export Excel", command=self.export_worksheet_excel).pack(side="left", padx=(0, 8))
        ttk.Button(top, text="Export PDF", command=self.export_worksheet_pdf).pack(side="left")
        cols = ("acct",) + tuple(f"c{i}" for i in range(12))
        self.wt = self.make_tree(tab, cols, ["Account Name"] + ["Dr", "Cr"] * 6, [260] + [100] * 12,
                                 left=("acct",), hscroll=True)
        style = ttk.Style()
        style.configure("Ws.Treeview", rowheight=WS_ROW_HEIGHT, background="#ffffff", fieldbackground="#ffffff")
        style.map("Ws.Treeview", background=[("selected", TREEVIEW_SELECT)], foreground=[("selected", "white")])
        style.configure("Ws.Treeview.Heading", background="#ffffff", foreground=PRIMARY_COLOR,
                        font=("Segoe UI", 10), padding=(8, 6), relief="flat")
        style.map("Ws.Treeview.Heading", background=[("active", "#f3f6f8")], foreground=[("active", PRIMARY_COLOR)])
        self.wt.configure(style="Ws.Treeview")
        bold = ("Segoe UI", 10, "bold")
        self.wt.tag_configure("odd", background="#ffffff")
        self.wt.tag_configure("even", background="#ffffff")
        self.wt.tag_configure("total", background="#e1e9ef", font=bold)
        self.wt.tag_configure("grand", background="#a8c0cd", font=bold)
        self.build_worksheet_group_header()
        self.build_worksheet_grid()

    def build_worksheet_grid(self):
        """Draw the cell lines: one under every row, one between every column, stronger lines
        between the column groups and a blue line under the heading.

        A Treeview has no grid lines of its own, so 1-pixel frames are placed on top of it.
        Rows scroll by whole rows, so the horizontal lines never need to move vertically;
        the vertical lines follow the horizontal scroll position.
        """
        tree = self.wt
        pool = self._ws_lines = []

        def redraw(_=None):
            width, height = tree.winfo_width(), tree.winfo_height()
            if width <= 1 or height <= 1:
                return
            used = 0

            def put(x, y, w, h, color):
                nonlocal used
                if used == len(pool):
                    pool.append(tk.Frame(tree, borderwidth=0, highlightthickness=0))
                line = pool[used]
                used += 1
                line.configure(background=color)
                line.place(x=x, y=y, width=w, height=h)
                line.lift()

            head = 0  # the first visible row starts right under the heading
            for item in tree.get_children():
                box = tree.bbox(item)
                if box:
                    head = box[1]
                    break
            head = head or WS_ROW_HEIGHT + 4
            y = head + WS_ROW_HEIGHT - 1
            while y < height:
                put(0, y, width, 1, WS_LINE)
                y += WS_ROW_HEIGHT
            widths = [int(tree.column(c, "width")) for c in tree["columns"]]
            edge = -tree.xview()[0] * (sum(widths) or 1)
            for i, w in enumerate(widths):
                edge += w
                if 0 <= edge <= width:
                    put(int(edge) - 1, 0, 1, height, WS_GROUP_LINE if i % 2 == 0 else WS_LINE)
            put(0, head - 1, width, 2, WS_HEADER_LINE)
            for spare in pool[used:]:
                spare.place_forget()

        self.redraw_worksheet_grid = redraw
        tree.bind("<Configure>", lambda e: tree.after_idle(redraw), add="+")
        tree.after_idle(redraw)

    def build_worksheet_group_header(self):
        """Group titles (Trial Balance, Adjustments, ...) drawn above their Dr / Cr columns.

        A Treeview cannot span a heading over two columns, so a small canvas sits on top of
        the table and is redrawn whenever the columns scroll, resize or the window changes.
        """
        tree = self.wt
        box = tree.master
        height = 26
        canvas = tk.Canvas(box, height=height, background="#ffffff", highlightthickness=0)
        canvas.pack(side="top", fill="x", before=box.pack_slaves()[0])
        xbar = next(w for w in box.winfo_children()
                    if isinstance(w, ttk.Scrollbar) and str(w.cget("orient")) == "horizontal")

        def draw(_=None):
            canvas.delete("all")
            widths = [int(tree.column(c, "width")) for c in tree["columns"]]
            offset = tree.xview()[0] * (sum(widths) or 1)
            x = widths[0] - offset
            for i, title in enumerate(WS_GROUPS):
                w = widths[1 + 2 * i] + widths[2 + 2 * i]
                canvas.create_rectangle(x, 0, x + w, height, fill="#ffffff", outline=WS_GROUP_LINE)
                canvas.create_text(x + w / 2, height / 2, text=title, fill=PRIMARY_COLOR,
                                   font=("Segoe UI", 9, "bold"))
                x += w

        def on_scroll(first, last):
            xbar.set(first, last)
            draw()
            if hasattr(self, "redraw_worksheet_grid"):
                self.redraw_worksheet_grid()

        tree.configure(xscrollcommand=on_scroll)
        for event in ("<Configure>", "<B1-Motion>", "<ButtonRelease-1>"):
            tree.bind(event, lambda e: tree.after_idle(draw), add="+")
        tree.after_idle(draw)

    def compute_worksheet(self):
        types, names = self.types(), self.all_account_names()
        tb = {n: [ZERO, ZERO] for n in names}
        adj = {n: [ZERO, ZERO] for n in names}
        for e in self.entries:
            a = Decimal(e["amount"])
            t = adj if e["adj"] else tb
            t[e["debit"]][0] += a
            t[e["credit"]][1] += a

        def split(x):  # net balance -> (Dr, Cr)
            return (x, None) if x > 0 else (None, -x) if x < 0 else (None, None)

        rows = []
        for i, n in enumerate(names):
            tnet = tb[n][0] - tb[n][1]
            anet = tnet + adj[n][0] - adj[n][1]
            c = [None] * 12
            c[0], c[1] = split(tnet)
            c[2], c[3] = adj[n][0] or None, adj[n][1] or None
            c[4], c[5] = split(anet)
            k = SECTION_COL[SECTION[types[n]]]
            c[k], c[k + 1] = c[4], c[5]
            rows.append((n, c, "odd" if i % 2 else ""))

        total = [sum((r[1][j] or ZERO for r in rows), ZERO) for j in range(12)]
        rows.append(("TOTAL", total, "total"))

        ni = total[7] - total[6]  # revenue - expenses
        ni_row = [None] * 12
        if ni >= 0:
            ni_row[6] = ni_row[9] = ni
        else:
            ni_row[7] = ni_row[8] = -ni
        rows.append(("NET INCOME" if ni >= 0 else "NET LOSS", ni_row, "total"))

        ec = (total[9] + (ni_row[9] or ZERO)) - (total[8] + (ni_row[8] or ZERO))
        ec_row = [None] * 12
        if ec >= 0:
            ec_row[8] = ec_row[11] = ec
        else:
            ec_row[9] = ec_row[10] = -ec
        rows.append(("ENDING OWNER'S CAPITAL", ec_row, "total"))

        grand = [None] * 6 + [sum((r[j] or ZERO for r in (total, ni_row, ec_row)), ZERO) for j in range(6, 12)]
        rows.append(("GRAND TOTAL", grand, "grand"))
        ok = {"TB": total[0] == total[1], "ADJ": total[2] == total[3], "ATB": total[4] == total[5],
              "IS": grand[6] == grand[7], "OE": grand[8] == grand[9], "BS": grand[10] == grand[11]}
        return rows, ok

    def compute_ledger(self):
        """Return ledger data for CSV export: list of (date, debit, credit, amount, desc, adj) tuples."""
        ledger = []
        for e in self.entries:
            dr = e.get("debit", "")
            cr = e.get("credit", "")
            when = DATE_FORMAT_DT(e["date"])
            ledger.append((when, dr, cr, e["amount"], e.get("desc", ""), e["adj"]))
        return ledger

    def export_ledger_csv(self):
        """Export ledger transactions to CSV (all accounts or filtered by account)."""
        if not self.ws_ledger_data:
            return messagebox.showinfo("Export", "No ledger data to export.")
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="ledger.csv",
                                            filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        rows = [
            [row[0], row[1], row[2], fmt(Decimal(row[3])), row[4], row[5]]
            for row in self.ws_ledger_data
        ]
        self.write_csv_file(
            path,
            ["Date", "Debit Account", "Credit Account", "Amount", "Description", "Adjusting"],
            rows,
            "Ledger",
        )

    def export_worksheet_csv(self):
        """Export worksheet to CSV."""
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="worksheet.csv",
                                            filetypes=[("CSV file", "*.csv")])
        if not path:
            return
        rows = [[name] + [fmt(cell) for cell in cells] for name, cells, _ in self.ws_rows]
        self.write_csv_file(path, ["Account Name"] + HEADS, rows, "Worksheet")

    def refresh_worksheet(self):
        rows, ok = self.compute_worksheet()
        self.ws_rows = rows
        self.ws_ledger_data = self.compute_ledger()
        self.wt.delete(*self.wt.get_children())
        for name, cells, tag in rows:
            self.wt.insert("", "end", values=[name] + [fmt(c) for c in cells], tags=(tag,) if tag else ())
        self.ws_status.set("Columns balanced:   " + "   ".join(f"{k} {'✓' if v else '✗'}" for k, v in ok.items()))
        if hasattr(self, "redraw_worksheet_grid"):
            self.wt.after_idle(self.redraw_worksheet_grid)