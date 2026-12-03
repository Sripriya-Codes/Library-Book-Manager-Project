import flet as ft
from sqlalchemy import select

import backup
import theme as t
from database import IS_POSTGRES, get_session
from models import Setting

DEFAULTS = {
    "library_name": "BookNest Library",
    "library_address": "",
    "contact_info": "",
    "loan_days": "14",
    "fine_per_day": "5",
    "max_books": "5",
}


# =====================================================================
# DATA FUNCTIONS
# =====================================================================
def get_all() -> dict:
    """Saved values, with defaults filling anything not saved yet."""
    values = dict(DEFAULTS)
    with get_session() as db:
        for row in db.scalars(select(Setting)):
            if row.key in DEFAULTS:
                values[row.key] = row.value or ""
    return values


def get_int(key: str) -> int:
    try:
        return int(float(get_all()[key]))
    except ValueError:
        return int(float(DEFAULTS[key]))


def get_float(key: str) -> float:
    try:
        return float(get_all()[key])
    except ValueError:
        return float(DEFAULTS[key])


def save_all(values: dict):
    """Saves only known keys."""
    with get_session() as db:
        for key, value in values.items():
            if key not in DEFAULTS:
                continue
            row = db.get(Setting, key)
            if row:
                row.value = str(value)
            else:
                db.add(Setting(key=key, value=str(value)))


# =====================================================================
# PAGE
# =====================================================================
def _card(*controls):
    return ft.Container(
        padding=ft.Padding.all(26),
        border_radius=22,
        bgcolor=t.WHITE,
        shadow=t.shadow_soft(),
        content=ft.Column(list(controls), spacing=16),
    )


def build(page):
    current = get_all()

    f_name = t.field("Library name", width=400)
    f_address = t.field("Library address", width=400)
    f_contact = t.field("Contact information (phone / email)", width=400)
    f_loan = t.field("Default loan duration (days)", width=250)
    f_fine = t.field("Fine per day (per copy)", width=250)
    f_max = t.field("Maximum books per student", width=250)
    for field, key in ((f_name, "library_name"), (f_address, "library_address"),
                       (f_contact, "contact_info"), (f_loan, "loan_days"),
                       (f_fine, "fine_per_day"), (f_max, "max_books")):
        field.value = current[key]

    error = ft.Text("", color=t.DANGER, size=13)

    def on_save(e):
        try:
            loan = int(f_loan.value)
            fine = float(f_fine.value)
            max_books = int(f_max.value)
        except (TypeError, ValueError):
            error.value = "Loan days, fine and maximum books must be numbers."
            page.update()
            return
        if loan < 1 or max_books < 1 or fine < 0:
            error.value = "Loan days and maximum books must be at least 1; fine cannot be negative."
            page.update()
            return
        save_all({
            "library_name": f_name.value.strip(), "library_address": f_address.value.strip(),
            "contact_info": f_contact.value.strip(), "loan_days": loan,
            "fine_per_day": fine, "max_books": max_books,
        })
        error.value = ""
        t.toast(page, "Settings saved.")
        page.update()

    # ---------------- backup / restore ----------------
    backup_dd = ft.Dropdown(label="Choose a backup file", width=460, border_radius=12,
                            filled=True, bgcolor=t.BG, options=[])

    def reload_backups():
        names = backup.list_backups()
        backup_dd.options = [ft.DropdownOption(key=n, text=n) for n in names]
        if backup_dd.value not in names:
            backup_dd.value = None

    def on_backup(e):
        try:
            path = backup.create_backup()
            reload_backups()
            backup_dd.value = path.name
            t.toast(page, f"Backup saved: {path.name}")
        except Exception as exc:
            t.toast(page, f"Backup failed: {exc}", error=True)
        page.update()

    def on_restore(e):
        name = backup_dd.value
        if not name:
            t.toast(page, "Please choose a backup file first.", error=True)
            return
        info = backup.backup_info(name)
        if not info:
            t.toast(page, "That file is not a valid BookNest backup.", error=True)
            return
        created, counts = info

        def do_restore(ev):
            t.close_dialog(page, dlg)
            ok, text = backup.restore_backup(name)
            reload_backups()
            t.toast(page, text, error=not ok)
            page.update()

        dlg = ft.AlertDialog(
            title=ft.Text("Restore this backup?"),
            content=ft.Column(
                [
                    ft.Text(f"File: {name}"),
                    ft.Text(f"Created: {created}"),
                    ft.Text("Contains: " + ", ".join(f"{v} {k}" for k, v in counts.items())),
                    ft.Text("All current books, students, transactions and settings will be "
                            "REPLACED by this backup. A safety backup of the current data is "
                            "saved first.", color=t.DANGER),
                ],
                tight=True, width=440, spacing=10,
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda ev: t.close_dialog(page, dlg)),
                ft.TextButton("Yes, restore", on_click=do_restore,
                              style=ft.ButtonStyle(color=t.DANGER)),
            ],
        )
        t.open_dialog(page, dlg)

    reload_backups()

    db_name = "PostgreSQL (shared, Prisma)" if IS_POSTGRES else "SQLite (local demo file)"

    return ft.Column(
        [
            ft.Text("Settings", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
            _card(
                ft.Text("Library details and rules", size=18, weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.Row([f_name, f_address], wrap=True, spacing=16, run_spacing=16),
                f_contact,
                ft.Row([f_loan, f_fine, f_max], wrap=True, spacing=16, run_spacing=16),
                error,
                t.primary_button("Save settings", on_save, width=200),
            ),
            _card(
                ft.Text("Database backup and restore", size=18, weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.Text(f"Connected database: {db_name}", size=13, color=t.MUTED),
                ft.Text("Backups are saved in the 'backups' folder next to the app. They contain "
                        "books, students, transactions and settings (not login accounts).",
                        size=13, color=t.MUTED),
                ft.Row([
                    t.primary_button("Create backup now", on_backup, width=220),
                ]),
                ft.Row([
                    backup_dd,
                    ft.OutlinedButton("Restore selected backup", on_click=on_restore, height=50),
                ], wrap=True, spacing=16, run_spacing=12),
            ),
        ],
        spacing=20, scroll=ft.ScrollMode.AUTO, expand=True,
    )