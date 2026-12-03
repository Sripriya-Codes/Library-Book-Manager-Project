from datetime import date, timedelta
from decimal import Decimal

import flet as ft
from sqlalchemy import func, or_, select

import settings
import theme as t
from database import get_session
from models import Book, Student, Transaction


# =====================================================================
# SMALL HELPERS
# =====================================================================
def parse_date(text, label):
    """Returns (date, None) or (None, error_message)."""
    try:
        return date.fromisoformat((text or "").strip()), None
    except ValueError:
        return None, f"{label} must look like 2026-11-15 (YYYY-MM-DD)."


def overdue_days(due: date, on_date: date) -> int:
    return max((on_date - due).days, 0)


def calc_fine(days: int, rate: float, quantity: int) -> float:
    """Fine = overdue days x fine per day x number of copies."""
    return round(days * rate * quantity, 2)


# =====================================================================
# DATABASE FUNCTIONS (no UI code)
# =====================================================================
def student_options():
    """Active students as (id, label) pairs."""
    with get_session() as db:
        q = select(Student).where(Student.status == "active").order_by(func.lower(Student.full_name))
        return [(s.id, f"{s.full_name} ({s.roll_number})") for s in db.scalars(q)]


def book_options():
    """Active books that have copies available, as (id, label) pairs."""
    with get_session() as db:
        q = (select(Book)
             .where(Book.is_active.is_(True), Book.available_copies > 0)
             .order_by(func.lower(Book.title)))
        return [(b.id, f"{b.title} - {b.author} ({b.available_copies} available)")
                for b in db.scalars(q)]


def issue_books(student_id, book_id, quantity, issue_date, due_date):
    """Issues a book. All checks and changes happen in ONE database transaction.
    Returns (ok, message)."""
    if not student_id or not book_id:
        return False, "Please select a student and a book."
    if quantity < 1:
        return False, "Number of copies must be at least 1."
    if issue_date > date.today():
        return False, "Issue date cannot be in the future."
    if due_date < issue_date:
        return False, "Due date cannot be before the issue date."

    max_books = settings.get_int("max_books")

    try:
        with get_session() as db:
            student = db.get(Student, student_id)
            if not student:
                return False, "Student not found."
            if student.status != "active":
                return False, "This student is inactive and cannot borrow books."

            # Lock the book row so two people cannot take the last copy at once
            book = db.scalar(select(Book).where(Book.id == book_id).with_for_update())
            if not book:
                return False, "Book not found."
            if not book.is_active:
                return False, "This book is switched off (inactive)."
            if quantity > book.available_copies:
                return False, f"Only {book.available_copies} copy(ies) available."

            holding = int(db.scalar(
                select(func.coalesce(func.sum(Transaction.quantity), 0)).where(
                    Transaction.student_id == student_id, Transaction.status == "issued")) or 0)
            if max_books and holding + quantity > max_books:
                return False, (f"{student.full_name} already has {holding} book(s). "
                               f"The limit is {max_books} per student.")

            book.available_copies -= quantity
            db.add(Transaction(
                student_id=student_id, book_id=book_id, quantity=quantity,
                issue_date=issue_date, due_date=due_date, status="issued", fine=0,
            ))
            return True, f"Issued {quantity} x '{book.title}' to {student.full_name}."
    except Exception as exc:
        return False, f"Could not issue the book: {exc}"


def list_issued(search=""):
    """All currently issued transactions, with overdue days and calculated fine."""
    today = date.today()
    rate = settings.get_float("fine_per_day")
    with get_session() as db:
        q = (select(Transaction, Student.full_name, Student.roll_number, Book.title)
             .join(Student, Transaction.student_id == Student.id)
             .join(Book, Transaction.book_id == Book.id)
             .where(Transaction.status == "issued"))
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.where(or_(Student.full_name.ilike(like), Student.roll_number.ilike(like),
                            Book.title.ilike(like)))
        rows = []
        for tx, name, roll, title in db.execute(q.order_by(Transaction.due_date.asc())):
            days = overdue_days(tx.due_date, today)
            rows.append({
                "id": tx.id, "student": name, "roll": roll, "title": title,
                "quantity": tx.quantity, "issue_date": tx.issue_date, "due_date": tx.due_date,
                "overdue_days": days, "fine": calc_fine(days, rate, tx.quantity),
            })
        return rows


def return_transaction(tx_id, return_date, fine):
    """Marks a transaction returned and puts the copies back. Returns (ok, message)."""
    if return_date > date.today():
        return False, "Return date cannot be in the future."
    if fine < 0:
        return False, "Fine cannot be negative."

    try:
        with get_session() as db:
            tx = db.scalar(select(Transaction).where(Transaction.id == tx_id).with_for_update())
            if not tx:
                return False, "Transaction not found."
            if tx.status != "issued":
                return False, "This book was already returned."
            if return_date < tx.issue_date:
                return False, "Return date cannot be before the issue date."

            book = db.scalar(select(Book).where(Book.id == tx.book_id).with_for_update())
            book.available_copies = min(book.total_copies, book.available_copies + tx.quantity)
            tx.return_date = return_date
            tx.fine = Decimal(str(round(fine, 2)))
            tx.status = "returned"
        return True, "Book returned successfully."
    except Exception as exc:
        return False, f"Could not process the return: {exc}"


# =====================================================================
# ISSUE BOOKS PAGE
# =====================================================================
def build_issue(page):
    loan_days = settings.get_int("loan_days")
    max_books = settings.get_int("max_books")

    student_dd = ft.Dropdown(label="Student", width=380, editable=True, enable_filter=True,
                             border_radius=12, filled=True, bgcolor=t.BG, options=[])
    book_dd = ft.Dropdown(label="Book (type to search)", width=380, editable=True, enable_filter=True,
                          border_radius=12, filled=True, bgcolor=t.BG, options=[])
    qty = t.field("Number of copies", width=180)
    issue_f = t.field("Issue date (YYYY-MM-DD)", width=220)
    due_f = t.field("Due date (YYYY-MM-DD)", width=220)
    message = ft.Text("", size=13)

    def reload_options():
        student_dd.options = [ft.DropdownOption(key=str(i), text=label) for i, label in student_options()]
        book_dd.options = [ft.DropdownOption(key=str(i), text=label) for i, label in book_options()]

    def reset_form():
        student_dd.value = None
        book_dd.value = None
        qty.value = "1"
        issue_f.value = date.today().isoformat()
        due_f.value = (date.today() + timedelta(days=loan_days)).isoformat()

    def show_message(text, error=True):
        message.value = text
        message.color = t.DANGER if error else t.SUCCESS

    def on_issue(e):
        if not student_dd.value or not book_dd.value:
            show_message("Please select a student and a book from the lists.")
            page.update()
            return
        try:
            quantity = int(qty.value)
        except (TypeError, ValueError):
            show_message("Number of copies must be a whole number.")
            page.update()
            return
        issue_d, err1 = parse_date(issue_f.value, "Issue date")
        due_d, err2 = parse_date(due_f.value, "Due date")
        if err1 or err2:
            show_message(err1 or err2)
            page.update()
            return

        ok, text = issue_books(int(student_dd.value), int(book_dd.value), quantity, issue_d, due_d)
        if ok:
            reset_form()
            reload_options()
            show_message("", error=False)
            t.toast(page, text)
        else:
            show_message(text)
        page.update()

    reload_options()
    reset_form()

    card = ft.Container(
        padding=ft.Padding.all(30),
        border_radius=22,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Column(
            [
                ft.Text("Issue a book", size=22, weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.Text(f"Default loan period: {loan_days} days. "
                        f"Maximum books per student: {max_books}.", size=13, color=t.MUTED),
                ft.Row([student_dd, book_dd], wrap=True, spacing=16, run_spacing=16),
                ft.Row([qty, issue_f, due_f], wrap=True, spacing=16, run_spacing=16),
                message,
                t.primary_button("Confirm and issue", on_issue, width=240),
            ],
            spacing=18,
        ),
    )

    return ft.Column(
        [ft.Text("Issue Books", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT), card],
        spacing=18, scroll=ft.ScrollMode.AUTO, expand=True,
    )


# =====================================================================
# RETURN BOOKS PAGE
# =====================================================================
def build_return(page):
    state = {"search": ""}
    rate = settings.get_float("fine_per_day")

    count_text = ft.Text("", color=t.MUTED, size=13)
    empty_text = ft.Text("No books are currently issued.", color=t.MUTED, visible=False)

    table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, size=13))
            for h in ("Txn", "Student", "Book", "Qty", "Issued", "Due", "Status", "Fine now", "")
        ],
        rows=[],
        heading_row_color="#EEF4F5",
        data_row_min_height=64,
        column_spacing=24,
        divider_thickness=0.6,
    )

    def on_search(e):
        state["search"] = e.control.value or ""
        refresh()

    search = ft.TextField(
        hint_text="Search by student, roll number or book",
        prefix_icon=ft.Icons.SEARCH,
        width=380, border_radius=12, filled=True, bgcolor=t.WHITE,
        border_color="#E1E7EA", focused_border_color=t.TEAL,
        on_change=on_search,
    )

    def make_row(r):
        late = r["overdue_days"] > 0
        badge = ft.Container(
            ft.Text(f"Overdue {r['overdue_days']}d" if late else "On time", size=12,
                    weight=ft.FontWeight.BOLD, color=t.DANGER if late else t.SUCCESS),
            padding=ft.Padding(left=12, top=4, right=12, bottom=4),
            border_radius=20,
            bgcolor="#FDEAEA" if late else "#E6F6F1",
        )
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(f"#{r['id']}", color=t.MUTED)),
            ft.DataCell(ft.Column([ft.Text(r["student"], weight=ft.FontWeight.W_600),
                                   ft.Text(r["roll"], size=11, color=t.MUTED)],
                                  spacing=0, alignment=ft.MainAxisAlignment.CENTER)),
            ft.DataCell(ft.Container(
                ft.Text(r["title"], max_lines=1, overflow=ft.TextOverflow.ELLIPSIS), width=190)),
            ft.DataCell(ft.Text(str(r["quantity"]))),
            ft.DataCell(ft.Text(str(r["issue_date"]))),
            ft.DataCell(ft.Text(str(r["due_date"]))),
            ft.DataCell(badge),
            ft.DataCell(ft.Text(f"{r['fine']:.2f}")),
            ft.DataCell(ft.TextButton("Return", icon=ft.Icons.KEYBOARD_RETURN,
                                      on_click=lambda e, rec=r: open_return(rec))),
        ])

    def refresh(update=True):
        rows = list_issued(state["search"])
        table.rows = [make_row(r) for r in rows]
        count_text.value = f"{len(rows)} issued transaction(s)"
        empty_text.visible = not rows
        if update:
            page.update()

    def open_return(r):
        return_f = t.field("Return date (YYYY-MM-DD)", width=230)
        return_f.value = date.today().isoformat()
        fine_f = t.field("Fine to charge (you can edit)", width=230)
        info = ft.Text("", size=13)
        error = ft.Text("", color=t.DANGER, size=13)

        def recalc(e=None, update=True):
            d, err = parse_date(return_f.value, "Return date")
            if err:
                info.value = err
            else:
                days = overdue_days(r["due_date"], d)
                fine = calc_fine(days, rate, r["quantity"])
                fine_f.value = f"{fine:.2f}"
                info.value = (f"Overdue by {days} day(s): {days} x {rate} per day x "
                              f"{r['quantity']} copy(ies) = {fine:.2f}") if days else \
                             "Returned on time. No fine."
            if update:
                page.update()

        return_f.on_change = recalc
        recalc(update=False)

        def confirm(e):
            d, err = parse_date(return_f.value, "Return date")
            if err:
                error.value = err
                page.update()
                return
            try:
                fine = float(fine_f.value or 0)
            except ValueError:
                error.value = "Fine must be a number."
                page.update()
                return
            ok, text = return_transaction(r["id"], d, fine)
            if not ok:
                error.value = text
                page.update()
                return
            t.close_dialog(page, dlg)
            refresh()
            t.toast(page, text)

        dlg = ft.AlertDialog(
            title=ft.Text("Return book"),
            content=ft.Column(
                [
                    ft.Text(f"{r['title']}  x{r['quantity']}", weight=ft.FontWeight.BOLD),
                    ft.Text(f"Borrowed by {r['student']} ({r['roll']})"),
                    ft.Text(f"Issued {r['issue_date']}   |   Due {r['due_date']}", color=t.MUTED),
                    return_f, info, fine_f, error,
                ],
                tight=True, width=420, spacing=12,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: t.close_dialog(page, dlg)),
                ft.Button("Confirm return", on_click=confirm,
                          style=ft.ButtonStyle(bgcolor=t.TEAL_DARK, color=t.WHITE)),
            ],
        )
        t.open_dialog(page, dlg)

    refresh(update=False)

    return ft.Column(
        [
            ft.Column([ft.Text("Return Books", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
                       count_text], spacing=2),
            search,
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