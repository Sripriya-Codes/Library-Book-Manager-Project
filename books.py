from datetime import date

import flet as ft
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

import theme as t
from database import get_session
from models import Book, Transaction

SORT_OPTIONS = {
    "newest": "Newest first",
    "title": "Title (A-Z)",
    "author": "Author (A-Z)",
    "copies": "Most copies",
}


# =====================================================================
# DATABASE FUNCTIONS (no UI code)
# =====================================================================
def _to_dict(b: Book) -> dict:
    return {
        "id": b.id, "isbn": b.isbn, "title": b.title, "author": b.author,
        "publisher": b.publisher, "category": b.category, "edition": b.edition,
        "publication_year": b.publication_year, "language": b.language,
        "total_copies": b.total_copies, "available_copies": b.available_copies,
        "shelf_number": b.shelf_number, "description": b.description,
        "is_active": bool(b.is_active),
    }


def list_books(search="", category="All", sort="newest"):
    with get_session() as db:
        q = select(Book)
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.where(or_(
                Book.title.ilike(like), Book.author.ilike(like),
                Book.isbn.ilike(like), Book.category.ilike(like),
            ))
        if category != "All":
            q = q.where(Book.category == category)
        order = {
            "newest": Book.id.desc(),
            "title": func.lower(Book.title),
            "author": func.lower(Book.author),
            "copies": Book.total_copies.desc(),
        }[sort]
        return [_to_dict(b) for b in db.scalars(q.order_by(order))]


def get_book(book_id):
    with get_session() as db:
        b = db.get(Book, book_id)
        return _to_dict(b) if b else None


def list_categories():
    with get_session() as db:
        q = (select(Book.category)
             .where(Book.category.is_not(None), Book.category != "")
             .distinct().order_by(Book.category))
        return [c for c in db.scalars(q)]


def save_book(data: dict, book_id=None):
    """Add (book_id=None) or edit a book. Returns (ok, message)."""
    title = data["title"].strip()
    author = data["author"].strip()
    if not title or not author:
        return False, "Title and author are required."

    try:
        total = int(data["total_copies"])
    except ValueError:
        return False, "Total copies must be a whole number."
    if total < 1:
        return False, "Total copies must be at least 1."

    year = None
    if data["publication_year"].strip():
        try:
            year = int(data["publication_year"])
        except ValueError:
            return False, "Publication year must be a number."
        if not 1000 <= year <= date.today().year + 1:
            return False, "Please enter a realistic publication year."

    try:
        with get_session() as db:
            if book_id is None:
                book = Book()
                db.add(book)
                book.available_copies = total  # a brand-new book: all copies available
            else:
                book = db.get(Book, book_id)
                if not book:
                    return False, "Book not found."
                issued = book.total_copies - book.available_copies
                if total < issued:
                    return False, (f"{issued} copies are currently issued, "
                                   f"so total copies cannot be below {issued}.")
                book.available_copies = total - issued

            book.title = title
            book.author = author
            book.isbn = data["isbn"].strip() or None
            book.publisher = data["publisher"].strip() or None
            book.category = data["category"].strip() or None
            book.edition = data["edition"].strip() or None
            book.publication_year = year
            book.language = data["language"].strip() or None
            book.total_copies = total
            book.shelf_number = data["shelf_number"].strip() or None
            book.description = data["description"].strip() or None
            db.flush()
        return True, "Book saved."
    except IntegrityError:
        return False, "Another book already uses this ISBN."
    except Exception as exc:
        return False, f"Could not save the book: {exc}"


def delete_book(book_id):
    """Deletes only if the book has no transactions at all (history is protected)."""
    try:
        with get_session() as db:
            book = db.get(Book, book_id)
            if not book:
                return False, "Book not found."
            active = db.scalar(select(func.count(Transaction.id)).where(
                Transaction.book_id == book_id, Transaction.status == "issued"))
            if active:
                return False, "Some copies are currently issued. Return them first."
            history = db.scalar(select(func.count(Transaction.id)).where(
                Transaction.book_id == book_id))
            if history:
                return False, ("This book has transaction history, so it cannot be deleted. "
                               "Switch it off with the Active toggle instead.")
            db.delete(book)
        return True, "Book deleted."
    except Exception as exc:
        return False, f"Could not delete the book: {exc}"


def set_active(book_id, value: bool):
    with get_session() as db:
        book = db.get(Book, book_id)
        if book:
            book.is_active = value


# =====================================================================
# PAGE (UI code)
# =====================================================================
def build(page):
    state = {"search": "", "category": "All", "sort": "newest"}
    holder = ft.Container(expand=True)  # swaps between the list view and the form view

    count_text = ft.Text("", color=t.MUTED, size=13)
    empty_text = ft.Text("No books found. Click 'Add new book' to get started.",
                         color=t.MUTED, visible=False)

    table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, size=13))
            for h in ("ID", "Title", "Category", "Author", "Copies", "Shelf", "Active", "Actions")
        ],
        rows=[],
        heading_row_color="#EEF4F5",
        data_row_min_height=60,
        column_spacing=26,
        divider_thickness=0.6,
    )

    # ---------------- handlers ----------------
    def on_search(e):
        state["search"] = e.control.value or ""
        refresh()

    def on_category(e):
        state["category"] = category_dd.value or "All"
        refresh()

    def on_sort(e):
        state["sort"] = sort_dd.value or "newest"
        refresh()

    # ---------------- filter controls ----------------
    search = ft.TextField(
        hint_text="Search title, author, ISBN, category",
        prefix_icon=ft.Icons.SEARCH,
        width=340, border_radius=12, filled=True, bgcolor=t.WHITE,
        border_color="#E1E7EA", focused_border_color=t.TEAL,
        on_change=on_search,
    )
    category_dd = ft.Dropdown(
        label="Category", width=210, border_radius=12, filled=True, bgcolor=t.WHITE,
        value="All", options=[ft.DropdownOption(key="All", text="All categories")],
        on_select=on_category,
    )
    sort_dd = ft.Dropdown(
        label="Sort by", width=190, border_radius=12, filled=True, bgcolor=t.WHITE,
        value="newest",
        options=[ft.DropdownOption(key=k, text=v) for k, v in SORT_OPTIONS.items()],
        on_select=on_sort,
    )

    # ---------------- table building ----------------
    def make_row(b):
        in_stock = b["available_copies"] > 0
        badge = ft.Container(
            ft.Text(f"{b['available_copies']} / {b['total_copies']}", size=12,
                    weight=ft.FontWeight.BOLD,
                    color=t.SUCCESS if in_stock else t.DANGER),
            padding=ft.Padding(left=12, top=4, right=12, bottom=4),
            border_radius=20,
            bgcolor="#E6F6F1" if in_stock else "#FDEAEA",
        )
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(f"#{b['id']}", color=t.MUTED)),
            ft.DataCell(ft.Container(
                ft.Text(b["title"], weight=ft.FontWeight.W_600, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS),
                width=210)),
            ft.DataCell(ft.Text(b["category"] or "-")),
            ft.DataCell(ft.Container(
                ft.Text(b["author"], max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                width=150)),
            ft.DataCell(badge),
            ft.DataCell(ft.Text(b["shelf_number"] or "-")),
            ft.DataCell(ft.Switch(
                value=b["is_active"],
                on_change=lambda e, bid=b["id"]: set_active(bid, e.control.value))),
            ft.DataCell(ft.Row([
                ft.IconButton(icon=ft.Icons.VISIBILITY_OUTLINED, tooltip="View details",
                              icon_color=t.TEAL,
                              on_click=lambda e, bk=b: show_details(bk)),
                ft.IconButton(icon=ft.Icons.EDIT_OUTLINED, tooltip="Edit",
                              icon_color=t.MUTED,
                              on_click=lambda e, bk=b: show_form(bk)),
                ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Delete",
                              icon_color=t.DANGER,
                              on_click=lambda e, bk=b: confirm_delete(bk)),
            ], spacing=0)),
        ])

    def refresh(update=True):
        books = list_books(state["search"], state["category"], state["sort"])

        options = [ft.DropdownOption(key="All", text="All categories")]
        options += [ft.DropdownOption(key=c, text=c) for c in list_categories()]
        category_dd.options = options
        if state["category"] not in [o.key for o in options]:
            state["category"] = "All"
            category_dd.value = "All"

        table.rows = [make_row(b) for b in books]
        count_text.value = f"Showing {len(books)} book(s)"
        empty_text.visible = not books
        if update:
            page.update()

    # ---------------- dialogs ----------------
    def show_details(b):
        rows = [
            ("ISBN", b["isbn"]), ("Author", b["author"]), ("Publisher", b["publisher"]),
            ("Category", b["category"]), ("Edition", b["edition"]),
            ("Year", b["publication_year"]), ("Language", b["language"]),
            ("Total copies", b["total_copies"]), ("Available", b["available_copies"]),
            ("Shelf", b["shelf_number"]), ("Description", b["description"]),
        ]
        dlg = ft.AlertDialog(
            title=ft.Text(b["title"]),
            content=ft.Column(
                [ft.Row([ft.Text(f"{k}:", weight=ft.FontWeight.BOLD, width=110),
                         ft.Text(str(v) if v not in (None, "") else "-", width=320)])
                 for k, v in rows],
                tight=True, scroll=ft.ScrollMode.AUTO, width=460,
            ),
            actions=[ft.TextButton("Close", on_click=lambda e: t.close_dialog(page, dlg))],
        )
        t.open_dialog(page, dlg)

    def confirm_delete(b):
        def do_delete(e):
            t.close_dialog(page, dlg)
            ok, message = delete_book(b["id"])
            if ok:
                refresh()
            t.toast(page, message, error=not ok)

        dlg = ft.AlertDialog(
            title=ft.Text("Delete this book?"),
            content=ft.Text(f"'{b['title']}' will be removed permanently."),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: t.close_dialog(page, dlg)),
                ft.TextButton("Delete", on_click=do_delete,
                              style=ft.ButtonStyle(color=t.DANGER)),
            ],
        )
        t.open_dialog(page, dlg)

    # ---------------- add / edit form ----------------
    def show_form(book=None):
        def val(key, default=""):
            v = book.get(key) if book else None
            return str(v) if v not in (None, "") else default

        fields = {
            "isbn": t.field("ISBN", width=300),
            "title": t.field("Book title *", width=616),
            "author": t.field("Author *", width=300),
            "publisher": t.field("Publisher", width=300),
            "category": t.field("Category", width=300),
            "edition": t.field("Edition", width=300),
            "publication_year": t.field("Publication year", width=300),
            "language": t.field("Language", width=300),
            "total_copies": t.field("Total copies *", width=300),
            "shelf_number": t.field("Shelf number", width=300),
            "description": t.field("Description", width=616),
        }
        for key, f in fields.items():
            f.value = val(key, {"language": "English", "total_copies": "1"}.get(key, ""))
        fields["description"].multiline = True
        fields["description"].min_lines = 3
        fields["description"].max_lines = 5

        error = ft.Text("", color=t.DANGER, size=13)

        def on_save(e):
            data = {k: (f.value or "") for k, f in fields.items()}
            ok, message = save_book(data, book["id"] if book else None)
            if not ok:
                error.value = message
                page.update()
                return
            show_list()
            t.toast(page, "Book updated." if book else "Book added.")

        f = fields
        form = ft.Container(
            padding=ft.Padding.all(30),
            border_radius=22,
            bgcolor=t.WHITE,
            shadow=t.shadow_soft(),
            content=ft.Column(
                [
                    ft.Text("Edit book" if book else "Add new book", size=22,
                            weight=ft.FontWeight.BOLD, color=t.TEXT),
                    ft.Row([f["isbn"], f["category"]], wrap=True, spacing=16),
                    f["title"],
                    ft.Row([f["author"], f["publisher"]], wrap=True, spacing=16),
                    ft.Row([f["edition"], f["publication_year"]], wrap=True, spacing=16),
                    ft.Row([f["language"], f["shelf_number"]], wrap=True, spacing=16),
                    ft.Row([f["total_copies"]], wrap=True, spacing=16),
                    f["description"],
                    error,
                    ft.Row([
                        ft.OutlinedButton("Cancel", on_click=lambda e: show_list(), height=48),
                        t.primary_button("Save book", on_save, width=180),
                    ], spacing=12),
                ],
                spacing=16,
            ),
        )
        holder.content = ft.Column([form], scroll=ft.ScrollMode.AUTO, expand=True)
        page.update()

    # ---------------- list view ----------------
    list_view = ft.Column(
        [
            ft.Row(
                [
                    ft.Column(
                        [ft.Text("Book Management", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
                         count_text],
                        spacing=2,
                    ),
                    t.primary_button("Add new book", lambda e: show_form(), width=180),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Row([search, category_dd, sort_dd], wrap=True, spacing=12, run_spacing=12),
            ft.Container(
                padding=ft.Padding.all(16),
                border_radius=20,
                bgcolor=t.WHITE,
                shadow=t.shadow_soft(),
                content=ft.Column([ft.Row([table], scroll=ft.ScrollMode.AUTO), empty_text]),
            ),
        ],
        spacing=18,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    def show_list():
        holder.content = list_view
        refresh()

    holder.content = list_view
    refresh(update=False)  # fill the table before the page is shown
    return holder