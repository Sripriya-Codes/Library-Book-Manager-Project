import csv
import os
from datetime import date, datetime
from pathlib import Path

import flet as ft
from sqlalchemy import func, select

import circulation
import theme as t
from database import get_session
from models import Book, Student, Transaction

EXPORT_DIR = Path(__file__).parent / "exports"


# =====================================================================
# EXPORT HELPERS
# =====================================================================
def export_csv(prefix, columns, rows) -> Path:
    """Saves a CSV (opens fine in Excel) into the 'exports' folder."""
    EXPORT_DIR.mkdir(exist_ok=True)
    path = EXPORT_DIR / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def open_folder(path):
    try:
        if hasattr(os, "startfile"):  # Windows
            os.startfile(path)
    except Exception:
        pass


def _s(value):
    return "" if value is None else str(value)


# =====================================================================
# REPORT QUERIES: each returns (columns, rows)
# =====================================================================
def report_total_books():
    cols = ["Book ID", "ISBN", "Title", "Author", "Category", "Total copies", "Available", "Shelf"]
    with get_session() as db:
        rows = [[b.id, b.isbn, b.title, b.author, b.category, b.total_copies,
                 b.available_copies, b.shelf_number]
                for b in db.scalars(select(Book).order_by(func.lower(Book.title)))]
    return cols, rows


def report_available_books():
    cols = ["Book ID", "Title", "Author", "Category", "Available", "Total copies", "Shelf"]
    with get_session() as db:
        q = select(Book).where(Book.available_copies > 0).order_by(func.lower(Book.title))
        rows = [[b.id, b.title, b.author, b.category, b.available_copies, b.total_copies,
                 b.shelf_number] for b in db.scalars(q)]
    return cols, rows


def report_issued():
    cols = ["Txn", "Student", "Roll no.", "Book", "Qty", "Issue date", "Due date"]
    rows = [[r["id"], r["student"], r["roll"], r["title"], r["quantity"],
             r["issue_date"], r["due_date"]] for r in circulation.list_issued()]
    return cols, rows


def report_overdue():
    cols = ["Txn", "Student", "Roll no.", "Book", "Qty", "Due date", "Days overdue", "Fine now"]
    rows = [[r["id"], r["student"], r["roll"], r["title"], r["quantity"], r["due_date"],
             r["overdue_days"], f"{r['fine']:.2f}"]
            for r in circulation.list_issued() if r["overdue_days"] > 0]
    return cols, rows


def report_student_activity():
    cols = ["Roll no.", "Student", "Department", "Total borrowed", "Holding now",
            "Returned", "Overdue now", "Fines charged"]
    today = date.today()
    with get_session() as db:
        students = list(db.scalars(select(Student).order_by(func.lower(Student.full_name))))
        stats = {s.id: {"borrowed": 0, "holding": 0, "returned": 0, "overdue": 0, "fines": 0.0}
                 for s in students}
        for tx in db.scalars(select(Transaction)):
            st = stats.get(tx.student_id)
            if st is None:
                continue
            st["borrowed"] += tx.quantity
            st["fines"] += float(tx.fine or 0)
            if tx.status == "issued":
                st["holding"] += tx.quantity
                if tx.due_date < today:
                    st["overdue"] += tx.quantity
            else:
                st["returned"] += tx.quantity
        rows = [[s.roll_number, s.full_name, s.department, stats[s.id]["borrowed"],
                 stats[s.id]["holding"], stats[s.id]["returned"], stats[s.id]["overdue"],
                 f"{stats[s.id]['fines']:.2f}"] for s in students]
    return cols, rows


def report_issue_history():
    cols = ["Txn", "Book", "Student", "Qty", "Issue date", "Due date", "Return date", "Fine", "Status"]
    with get_session() as db:
        q = (select(Transaction, Student.full_name, Book.title)
             .join(Student, Transaction.student_id == Student.id)
             .join(Book, Transaction.book_id == Book.id)
             .order_by(Transaction.id.desc()))
        rows = [[tx.id, title, name, tx.quantity, tx.issue_date, tx.due_date, tx.return_date,
                 f"{float(tx.fine or 0):.2f}", tx.status] for tx, name, title in db.execute(q)]
    return cols, rows


def report_most_borrowed():
    cols = ["Rank", "Book", "Author", "Times issued", "Copies issued"]
    with get_session() as db:
        copies = func.sum(Transaction.quantity).label("copies")
        times = func.count(Transaction.id).label("times")
        q = (select(Book.title.label("title"), Book.author.label("author"), copies, times)
             .select_from(Transaction).join(Book, Transaction.book_id == Book.id)
             .group_by(Book.id, Book.title, Book.author)
             .order_by(copies.desc()).limit(20))
        rows = [[i, r.title, r.author, int(r.times), int(r.copies)]
                for i, r in enumerate(db.execute(q), start=1)]
    return cols, rows


def report_monthly():
    cols = ["Month", "Copies issued", "Copies returned", "Fines charged"]
    months = {}
    with get_session() as db:
        for tx in db.scalars(select(Transaction)):
            m = tx.issue_date.strftime("%Y-%m")
            months.setdefault(m, {"issued": 0, "returned": 0, "fines": 0.0})["issued"] += tx.quantity
            if tx.return_date:
                m2 = tx.return_date.strftime("%Y-%m")
                entry = months.setdefault(m2, {"issued": 0, "returned": 0, "fines": 0.0})
                entry["returned"] += tx.quantity
                entry["fines"] += float(tx.fine or 0)
    rows = [[m, v["issued"], v["returned"], f"{v['fines']:.2f}"]
            for m, v in sorted(months.items(), reverse=True)]
    return cols, rows


REPORTS = {
    "total": ("Total Books Report", report_total_books),
    "available": ("Available Books Report", report_available_books),
    "issued": ("Issued Books Report", report_issued),
    "overdue": ("Overdue Books Report", report_overdue),
    "students": ("Student Activity Report", report_student_activity),
    "history": ("Book Issue History", report_issue_history),
    "borrowed": ("Most Borrowed Books", report_most_borrowed),
    "monthly": ("Monthly Issue and Return Summary", report_monthly),
}


# =====================================================================
# PAGE
# =====================================================================
def build(page):
    state = {"key": "total", "columns": [], "rows": []}

    count_text = ft.Text("", color=t.MUTED, size=13)
    empty_text = ft.Text("This report has no data yet.", color=t.MUTED, visible=False)
    table = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(""))],
        rows=[],
        heading_row_color="#EEF4F5",
        data_row_min_height=48,
        column_spacing=28,
        divider_thickness=0.6,
    )

    def load(update=True):
        label, func_ = REPORTS[state["key"]]
        try:
            columns, rows = func_()
        except Exception as exc:
            columns, rows = ["Error"], [[str(exc)]]
        state["columns"], state["rows"] = columns, rows
        table.columns = [ft.DataColumn(ft.Text(c, weight=ft.FontWeight.BOLD, size=13)) for c in columns]
        table.rows = [ft.DataRow(cells=[ft.DataCell(ft.Text(_s(v))) for v in row]) for row in rows]
        count_text.value = f"{label}: {len(rows)} row(s)"
        empty_text.visible = not rows
        if update:
            page.update()

    def on_select(e):
        state["key"] = report_dd.value or "total"
        load()

    report_dd = ft.Dropdown(
        label="Report", width=360, border_radius=12, filled=True, bgcolor=t.WHITE,
        value="total",
        options=[ft.DropdownOption(key=k, text=v[0]) for k, v in REPORTS.items()],
        on_select=on_select,
    )

    def on_export(e):
        if not state["rows"]:
            t.toast(page, "There is nothing to export.", error=True)
            return
        path = export_csv(state["key"], state["columns"], state["rows"])
        t.toast(page, f"Saved: exports\\{path.name}")
        open_folder(path.parent)

    load(update=False)

    return ft.Column(
        [
            ft.Column([ft.Text("Reports", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
                       count_text], spacing=2),
            ft.Row([
                report_dd,
                ft.OutlinedButton("Refresh", icon=ft.Icons.REFRESH, on_click=lambda e: load(), height=50),
                ft.Button("Export CSV", icon=ft.Icons.DOWNLOAD, on_click=on_export, height=50,
                          style=ft.ButtonStyle(bgcolor=t.TEAL_DARK, color=t.WHITE,
                                               shape=ft.RoundedRectangleBorder(radius=12))),
            ], wrap=True, spacing=12, run_spacing=12),
            ft.Container(
                padding=ft.Padding.all(16),
                border_radius=20,
                bgcolor=t.WHITE,
                shadow=t.shadow_soft(),
                content=ft.Column([ft.Row([table], scroll=ft.ScrollMode.AUTO), empty_text]),
            ),
        ],
        spacing=18, scroll=ft.ScrollMode.AUTO, expand=True,
    )