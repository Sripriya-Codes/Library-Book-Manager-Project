from datetime import date

import flet as ft
from sqlalchemy import or_, select

import reports
import theme as t
from database import get_session
from models import Book, Student, Transaction

SORT_OPTIONS = {"newest": "Newest first", "oldest": "Oldest first", "due": "Due date (soonest)"}
STATUS_OPTIONS = {"All": "All statuses", "issued": "Issued (on time)",
                  "overdue": "Overdue", "returned": "Returned"}


def query_transactions(search="", status="All", date_from=None, date_to=None, sort="newest"):
    today = date.today()
    with get_session() as db:
        q = (select(Transaction, Student.full_name, Book.title)
             .join(Student, Transaction.student_id == Student.id)
             .join(Book, Transaction.book_id == Book.id))
        text = search.strip()
        if text:
            like = f"%{text}%"
            conditions = [Student.full_name.ilike(like), Student.roll_number.ilike(like),
                          Book.title.ilike(like)]
            if text.isdigit():
                conditions.append(Transaction.id == int(text))
            q = q.where(or_(*conditions))
        if status == "returned":
            q = q.where(Transaction.status == "returned")
        elif status == "issued":
            q = q.where(Transaction.status == "issued", Transaction.due_date >= today)
        elif status == "overdue":
            q = q.where(Transaction.status == "issued", Transaction.due_date < today)
        if date_from:
            q = q.where(Transaction.issue_date >= date_from)
        if date_to:
            q = q.where(Transaction.issue_date <= date_to)
        order = {"newest": Transaction.id.desc(), "oldest": Transaction.id.asc(),
                 "due": Transaction.due_date.asc()}[sort]

        rows = []
        for tx, name, title in db.execute(q.order_by(order)):
            if tx.status == "returned":
                label = "Returned"
            elif tx.due_date < today:
                label = "Overdue"
            else:
                label = "Issued"
            rows.append({
                "id": tx.id, "student": name, "title": title, "quantity": tx.quantity,
                "issue_date": tx.issue_date, "due_date": tx.due_date,
                "return_date": tx.return_date, "fine": float(tx.fine or 0), "status": label,
            })
        return rows


def build(page):
    state = {"search": "", "status": "All", "sort": "newest", "from": None, "to": None, "rows": []}

    count_text = ft.Text("", color=t.MUTED, size=13)
    empty_text = ft.Text("No transactions match your filters.", color=t.MUTED, visible=False)
    date_error = ft.Text("", color=t.DANGER, size=13)

    table = ft.DataTable(
        columns=[ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, size=13))
                 for h in ("ID", "Student", "Book", "Qty", "Issue date", "Due date",
                           "Return date", "Fine", "Status")],
        rows=[], heading_row_color="#EEF4F5", data_row_min_height=56,
        column_spacing=24, divider_thickness=0.6,
    )

    colours = {"Returned": ("#E6F6F1", t.SUCCESS), "Overdue": ("#FDEAEA", t.DANGER),
               "Issued": ("#E8F0FE", "#2F5BEA")}

    def make_row(r):
        bg, fg = colours[r["status"]]
        badge = ft.Container(
            ft.Text(r["status"], size=12, weight=ft.FontWeight.BOLD, color=fg),
            padding=ft.Padding(left=12, top=4, right=12, bottom=4),
            border_radius=20, bgcolor=bg,
        )
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(f"#{r['id']}", color=t.MUTED)),
            ft.DataCell(ft.Text(r["student"], weight=ft.FontWeight.W_600)),
            ft.DataCell(ft.Container(
                ft.Text(r["title"], max_lines=1, overflow=ft.TextOverflow.ELLIPSIS), width=190)),
            ft.DataCell(ft.Text(str(r["quantity"]))),
            ft.DataCell(ft.Text(str(r["issue_date"]))),
            ft.DataCell(ft.Text(str(r["due_date"]))),
            ft.DataCell(ft.Text(str(r["return_date"] or "-"))),
            ft.DataCell(ft.Text(f"{r['fine']:.2f}")),
            ft.DataCell(badge),
        ])

    def refresh(update=True):
        rows = query_transactions(state["search"], state["status"], state["from"],
                                  state["to"], state["sort"])
        state["rows"] = rows
        table.rows = [make_row(r) for r in rows]
        count_text.value = f"Showing {len(rows)} transaction(s)"
        empty_text.visible = not rows
        if update:
            page.update()

    def on_search(e):
        state["search"] = e.control.value or ""
        refresh()

    def on_status(e):
        state["status"] = status_dd.value or "All"
        refresh()

    def on_sort(e):
        state["sort"] = sort_dd.value or "newest"
        refresh()

    def on_dates(e):
        problems = []
        for key, field, label in (("from", from_f, "From"), ("to", to_f, "To")):
            text = (field.value or "").strip()
            if not text:
                state[key] = None
                continue
            try:
                state[key] = date.fromisoformat(text)
            except ValueError:
                state[key] = None
                problems.append(f"'{label}' must look like 2026-11-15.")
        if state["from"] and state["to"] and state["from"] > state["to"]:
            problems.append("'From' date is after 'To' date.")
        date_error.value = " ".join(problems)
        if problems:
            page.update()
            return
        refresh()

    box = dict(border_radius=12, filled=True, bgcolor=t.WHITE)
    search = ft.TextField(hint_text="Search student, roll no., book or ID", prefix_icon=ft.Icons.SEARCH,
                          width=320, border_color="#E1E7EA", focused_border_color=t.TEAL,
                          on_change=on_search, **box)
    status_dd = ft.Dropdown(label="Status", width=190, value="All", on_select=on_status,
                            options=[ft.DropdownOption(key=k, text=v) for k, v in STATUS_OPTIONS.items()],
                            **box)
    sort_dd = ft.Dropdown(label="Sort by", width=190, value="newest", on_select=on_sort,
                          options=[ft.DropdownOption(key=k, text=v) for k, v in SORT_OPTIONS.items()],
                          **box)
    from_f = ft.TextField(label="Issued from (YYYY-MM-DD)", width=210, border_color="#E1E7EA",
                          focused_border_color=t.TEAL, on_change=on_dates, **box)
    to_f = ft.TextField(label="Issued to (YYYY-MM-DD)", width=210, border_color="#E1E7EA",
                        focused_border_color=t.TEAL, on_change=on_dates, **box)

    def on_export(e):
        if not state["rows"]:
            t.toast(page, "There is nothing to export.", error=True)
            return
        cols = ["ID", "Student", "Book", "Qty", "Issue date", "Due date", "Return date", "Fine", "Status"]
        data = [[r["id"], r["student"], r["title"], r["quantity"], r["issue_date"], r["due_date"],
                 r["return_date"] or "", f"{r['fine']:.2f}", r["status"]] for r in state["rows"]]
        path = reports.export_csv("transactions", cols, data)
        t.toast(page, f"Saved: exports\\{path.name}")
        reports.open_folder(path.parent)

    refresh(update=False)

    return ft.Column(
        [
            ft.Row([
                ft.Column([ft.Text("Transaction History", size=26, weight=ft.FontWeight.BOLD,
                                   color=t.TEXT), count_text], spacing=2),
                ft.Button("Export CSV", icon=ft.Icons.DOWNLOAD, on_click=on_export, height=50,
                          style=ft.ButtonStyle(bgcolor=t.TEAL_DARK, color=t.WHITE,
                                               shape=ft.RoundedRectangleBorder(radius=12))),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            ft.Row([search, status_dd, sort_dd], wrap=True, spacing=12, run_spacing=12),
            ft.Row([from_f, to_f], wrap=True, spacing=12, run_spacing=12),
            date_error,
            ft.Container(
                padding=ft.Padding.all(16),
                border_radius=20,
                bgcolor=t.WHITE,
                shadow=t.shadow_soft(),
                content=ft.Column([ft.Row([table], scroll=ft.ScrollMode.AUTO), empty_text]),
            ),
        ],
        spacing=16, scroll=ft.ScrollMode.AUTO, expand=True,
    )