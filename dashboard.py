from datetime import date, timedelta

import flet as ft
from sqlalchemy import desc, func, select

import theme as t
from database import get_session
from models import Book, Student, Transaction


def get_stats():
    """Reads all dashboard numbers in one database session."""
    today = date.today()
    with get_session() as db:
        def count(q):
            return int(db.scalar(q) or 0)

        issued_q = select(func.coalesce(func.sum(Transaction.quantity), 0)).where(
            Transaction.status == "issued"
        )

        stats = {
            "titles": count(select(func.count(Book.id))),
            "copies": count(select(func.coalesce(func.sum(Book.total_copies), 0))),
            "available": count(select(func.coalesce(func.sum(Book.available_copies), 0))),
            "students": count(select(func.count(Student.id))),
            "issued": count(issued_q),
            "overdue": count(issued_q.where(Transaction.due_date < today)),
        }

        stats["recent_books"] = [
            (r.title, r.author)
            for r in db.execute(
                select(Book.title, Book.author).order_by(Book.id.desc()).limit(5)
            )
        ]

        stats["recent_tx"] = [
            (r.student, r.title, r.issue_date, r.status)
            for r in db.execute(
                select(
                    Student.full_name.label("student"),
                    Book.title.label("title"),
                    Transaction.issue_date.label("issue_date"),
                    Transaction.status.label("status"),
                )
                .select_from(Transaction)
                .join(Student, Transaction.student_id == Student.id)
                .join(Book, Transaction.book_id == Book.id)
                .order_by(Transaction.id.desc())
                .limit(5)
            )
        ]

        borrowed = func.sum(Transaction.quantity).label("borrowed")
        stats["top_books"] = [
            (r.title, int(r.borrowed))
            for r in db.execute(
                select(Book.title.label("title"), borrowed)
                .select_from(Transaction)
                .join(Book, Transaction.book_id == Book.id)
                .group_by(Book.id, Book.title)
                .order_by(desc("borrowed"))
                .limit(5)
            )
        ]

        # Copies issued per day for the last 7 days
        start = today - timedelta(days=6)
        per_day = {
            r.d: int(r.n)
            for r in db.execute(
                select(Transaction.issue_date.label("d"), func.sum(Transaction.quantity).label("n"))
                .where(Transaction.issue_date >= start)
                .group_by(Transaction.issue_date)
            )
        }
        stats["activity"] = [
            (start + timedelta(days=i), per_day.get(start + timedelta(days=i), 0))
            for i in range(7)
        ]
    return stats


def _stat_card(icon, label, value, color):
    card = ft.Container(
        width=250,
        padding=ft.Padding.all(20),
        border_radius=20,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Row(
            [
                ft.Container(
                    ft.Icon(icon, color=t.WHITE, size=26),
                    width=54, height=54, border_radius=16, bgcolor=color,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    [
                        ft.Text(label, size=13, color=t.MUTED),
                        ft.Text(str(value), size=28, weight=ft.FontWeight.BOLD, color=t.TEXT),
                    ],
                    spacing=0,
                ),
            ],
            spacing=16,
        ),
    )
    return t.lift_on_hover(card)


def _list_card(title, lines, empty_text):
    items = lines if lines else [ft.Text(empty_text, size=13, color=t.MUTED)]
    return ft.Container(
        width=380,
        padding=ft.Padding.all(22),
        border_radius=20,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Column(
            [ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=t.TEXT), *items],
            spacing=12,
        ),
    )


def _line(main, sub=None, trailing=None):
    left = [ft.Text(main, size=14, weight=ft.FontWeight.W_600, color=t.TEXT, max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS)]
    if sub:
        left.append(ft.Text(sub, size=12, color=t.MUTED, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS))
    row = [ft.Column(left, spacing=0, expand=True)]
    if trailing:
        row.append(ft.Text(trailing, size=12, color=t.TEAL_DARK, weight=ft.FontWeight.BOLD))
    return ft.Row(row)


def _activity_chart(activity):
    """Simple bar chart: copies issued per day, last 7 days."""
    peak = max([n for _, n in activity] + [1])
    bars = []
    for day, n in activity:
        height = max(6, int(n / peak * 110))
        bars.append(
            ft.Column(
                [
                    ft.Text(str(n), size=11, color=t.MUTED),
                    ft.Container(width=38, height=height, border_radius=8, bgcolor=t.TEAL),
                    ft.Text(day.strftime("%a"), size=11, color=t.MUTED),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=4,
            )
        )
    return ft.Container(
        padding=ft.Padding.all(22),
        border_radius=20,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Column(
            [
                ft.Text("Book issue activity (last 7 days)", size=16,
                        weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.Row(bars, alignment=ft.MainAxisAlignment.SPACE_AROUND,
                       vertical_alignment=ft.CrossAxisAlignment.END),
            ],
            spacing=16,
        ),
    )


def build(page):
    try:
        s = get_stats()
    except Exception as exc:
        return ft.Text(f"Could not load the dashboard: {exc}", color=t.DANGER)

    cards = ft.Row(
        [
            _stat_card(ft.Icons.MENU_BOOK_OUTLINED, "Total Books (titles)", s["titles"], t.TEAL),
            _stat_card(ft.Icons.LIBRARY_BOOKS_OUTLINED, "Total Book Copies", s["copies"], t.PURPLE),
            _stat_card(ft.Icons.PEOPLE_OUTLINE, "Students / Members", s["students"], t.PINK),
            _stat_card(ft.Icons.SWAP_HORIZ, "Currently Issued", s["issued"], t.ORANGE),
            _stat_card(ft.Icons.CHECK_CIRCLE_OUTLINE, "Available Books", s["available"], t.SUCCESS),
            _stat_card(ft.Icons.WARNING_AMBER_ROUNDED, "Overdue Books", s["overdue"], t.DANGER),
        ],
        wrap=True, spacing=20, run_spacing=20,
    )

    ratio = (s["available"] / s["copies"]) if s["copies"] else 0
    availability = ft.Container(
        padding=ft.Padding.all(22),
        border_radius=20,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Column(
            [
                ft.Text("Available vs issued copies", size=16, weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.ProgressBar(value=ratio, color=t.TEAL, bgcolor="#E3ECEE", height=12),
                ft.Text(
                    f"{s['available']} available  |  {s['issued']} issued  |  {s['copies']} total copies",
                    size=13, color=t.MUTED,
                ),
            ],
            spacing=12,
        ),
    )

    recent_books = _list_card(
        "Recently Added Books",
        [_line(title, author) for title, author in s["recent_books"]],
        "No books yet. Add some in Book Management.",
    )
    recent_tx = _list_card(
        "Recent Transactions",
        [_line(book, student, str(d)) for student, book, d, status in s["recent_tx"]],
        "No transactions yet.",
    )
    top_books = _list_card(
        "Most Borrowed Books",
        [_line(title, trailing=f"{n}x") for title, n in s["top_books"]],
        "Nothing borrowed yet.",
    )

    return ft.Column(
        [
            ft.Text("Dashboard", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
            cards,
            ft.Row([availability, _activity_chart(s["activity"])], wrap=True, spacing=20, run_spacing=20),
            ft.Row([recent_books, recent_tx, top_books], wrap=True, spacing=20, run_spacing=20),
        ],
        spacing=20,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )