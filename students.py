import re

import flet as ft
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

import theme as t
from database import get_session
from models import Book, Student, Transaction

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# =====================================================================
# DATABASE FUNCTIONS (no UI code)
# =====================================================================
def _to_dict(s: Student) -> dict:
    return {
        "id": s.id, "full_name": s.full_name, "roll_number": s.roll_number,
        "department": s.department, "email": s.email, "phone": s.phone,
        "address": s.address, "registered_on": str(s.registered_on or ""),
        "status": s.status or "active",
    }


def list_students(search="", status="All"):
    with get_session() as db:
        q = select(Student)
        if search.strip():
            like = f"%{search.strip()}%"
            q = q.where(or_(
                Student.full_name.ilike(like), Student.roll_number.ilike(like),
                Student.department.ilike(like), Student.email.ilike(like),
                Student.phone.ilike(like),
            ))
        if status != "All":
            q = q.where(Student.status == status)
        return [_to_dict(s) for s in db.scalars(q.order_by(Student.id.desc()))]


def save_student(data: dict, student_id=None):
    """Add (student_id=None) or edit. Returns (ok, message)."""
    name = data["full_name"].strip()
    roll = data["roll_number"].strip()
    if not name or not roll:
        return False, "Full name and roll number are required."
    email = data["email"].strip()
    if email and not EMAIL_PATTERN.match(email):
        return False, "Please enter a valid email address."
    phone = data["phone"].strip()
    if phone and not re.fullmatch(r"[0-9+\-\s()]{7,20}", phone):
        return False, "Phone number may contain digits, spaces, + - ( ) only."

    try:
        with get_session() as db:
            if student_id is None:
                s = Student()
                db.add(s)
                s.status = "active"
            else:
                s = db.get(Student, student_id)
                if not s:
                    return False, "Student not found."
            s.full_name = name
            s.roll_number = roll
            s.department = data["department"].strip() or None
            s.email = email or None
            s.phone = phone or None
            s.address = data["address"].strip() or None
            db.flush()
        return True, "Student saved."
    except IntegrityError:
        return False, "A student with this roll number already exists."
    except Exception as exc:
        return False, f"Could not save the student: {exc}"


def delete_student(student_id):
    """Only students with no transactions at all can be deleted."""
    try:
        with get_session() as db:
            s = db.get(Student, student_id)
            if not s:
                return False, "Student not found."
            outstanding = db.scalar(select(func.count(Transaction.id)).where(
                Transaction.student_id == student_id, Transaction.status == "issued"))
            if outstanding:
                return False, "This student still has books issued. Return them first."
            history = db.scalar(select(func.count(Transaction.id)).where(
                Transaction.student_id == student_id))
            if history:
                return False, ("This student has transaction history, so they cannot be deleted. "
                               "Switch them off with the Active toggle instead.")
            db.delete(s)
        return True, "Student deleted."
    except Exception as exc:
        return False, f"Could not delete the student: {exc}"


def set_active(student_id, value: bool):
    with get_session() as db:
        s = db.get(Student, student_id)
        if s:
            s.status = "active" if value else "inactive"


def student_activity(student_id):
    """Returns (currently_issued, latest_history) for one student."""
    with get_session() as db:
        q = (select(Transaction, Book.title)
             .join(Book, Transaction.book_id == Book.id)
             .where(Transaction.student_id == student_id)
             .order_by(Transaction.id.desc()))
        rows = [{
            "title": title, "quantity": tx.quantity, "issue_date": tx.issue_date,
            "due_date": tx.due_date, "return_date": tx.return_date, "status": tx.status,
        } for tx, title in db.execute(q)]
    current = [r for r in rows if r["status"] == "issued"]
    return current, rows[:10]


# =====================================================================
# PAGE (UI code)
# =====================================================================
def build(page):
    state = {"search": "", "status": "All"}
    holder = ft.Container(expand=True)

    count_text = ft.Text("", color=t.MUTED, size=13)
    empty_text = ft.Text("No students found. Click 'Register student' to add one.",
                         color=t.MUTED, visible=False)

    table = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, size=13))
            for h in ("ID", "Name", "Roll No.", "Department", "Email", "Phone", "Active", "Actions")
        ],
        rows=[],
        heading_row_color="#EEF4F5",
        data_row_min_height=60,
        column_spacing=26,
        divider_thickness=0.6,
    )

    def on_search(e):
        state["search"] = e.control.value or ""
        refresh()

    def on_status(e):
        state["status"] = status_dd.value or "All"
        refresh()

    search = ft.TextField(
        hint_text="Search name, roll number, department, email",
        prefix_icon=ft.Icons.SEARCH,
        width=360, border_radius=12, filled=True, bgcolor=t.WHITE,
        border_color="#E1E7EA", focused_border_color=t.TEAL,
        on_change=on_search,
    )
    status_dd = ft.Dropdown(
        label="Status", width=180, border_radius=12, filled=True, bgcolor=t.WHITE,
        value="All",
        options=[ft.DropdownOption(key="All", text="All students"),
                 ft.DropdownOption(key="active", text="Active"),
                 ft.DropdownOption(key="inactive", text="Inactive")],
        on_select=on_status,
    )

    def make_row(s):
        return ft.DataRow(cells=[
            ft.DataCell(ft.Text(f"#{s['id']}", color=t.MUTED)),
            ft.DataCell(ft.Container(
                ft.Text(s["full_name"], weight=ft.FontWeight.W_600, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS), width=170)),
            ft.DataCell(ft.Text(s["roll_number"])),
            ft.DataCell(ft.Text(s["department"] or "-")),
            ft.DataCell(ft.Container(
                ft.Text(s["email"] or "-", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                width=170)),
            ft.DataCell(ft.Text(s["phone"] or "-")),
            ft.DataCell(ft.Switch(
                value=s["status"] == "active",
                on_change=lambda e, sid=s["id"]: set_active(sid, e.control.value))),
            ft.DataCell(ft.Row([
                ft.IconButton(icon=ft.Icons.VISIBILITY_OUTLINED, tooltip="View details",
                              icon_color=t.TEAL, on_click=lambda e, st=s: show_details(st)),
                ft.IconButton(icon=ft.Icons.EDIT_OUTLINED, tooltip="Edit",
                              icon_color=t.MUTED, on_click=lambda e, st=s: show_form(st)),
                ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Delete",
                              icon_color=t.DANGER, on_click=lambda e, st=s: confirm_delete(st)),
            ], spacing=0)),
        ])

    def refresh(update=True):
        students = list_students(state["search"], state["status"])
        table.rows = [make_row(s) for s in students]
        count_text.value = f"Showing {len(students)} student(s)"
        empty_text.visible = not students
        if update:
            page.update()

    # ---------------- dialogs ----------------
    def show_details(s):
        current, history = student_activity(s["id"])
        info = [("Roll number", s["roll_number"]), ("Department", s["department"]),
                ("Email", s["email"]), ("Phone", s["phone"]), ("Address", s["address"]),
                ("Registered", s["registered_on"]), ("Status", s["status"])]
        controls = [
            ft.Row([ft.Text(f"{k}:", weight=ft.FontWeight.BOLD, width=110),
                    ft.Text(v or "-", width=360)])
            for k, v in info
        ]
        controls.append(ft.Divider())
        controls.append(ft.Text("Currently issued books", weight=ft.FontWeight.BOLD))
        if current:
            controls += [ft.Text(f"- {c['title']} x{c['quantity']}  (due {c['due_date']})")
                         for c in current]
        else:
            controls.append(ft.Text("None", color=t.MUTED))
        controls.append(ft.Divider())
        controls.append(ft.Text("Transaction history (latest 10)", weight=ft.FontWeight.BOLD))
        if history:
            controls += [
                ft.Text(f"- {h['title']} x{h['quantity']}: issued {h['issue_date']}, "
                        + (f"returned {h['return_date']}" if h["return_date"] else "not returned yet"))
                for h in history
            ]
        else:
            controls.append(ft.Text("No transactions yet", color=t.MUTED))

        dlg = ft.AlertDialog(
            title=ft.Text(s["full_name"]),
            content=ft.Column(controls, tight=True, scroll=ft.ScrollMode.AUTO,
                              width=520, height=440, spacing=8),
            actions=[ft.TextButton("Close", on_click=lambda e: t.close_dialog(page, dlg))],
        )
        t.open_dialog(page, dlg)

    def confirm_delete(s):
        def do_delete(e):
            t.close_dialog(page, dlg)
            ok, message = delete_student(s["id"])
            if ok:
                refresh()
            t.toast(page, message, error=not ok)

        dlg = ft.AlertDialog(
            title=ft.Text("Delete this student?"),
            content=ft.Text(f"{s['full_name']} will be removed permanently."),
            actions=[
                ft.TextButton("Cancel", on_click=lambda e: t.close_dialog(page, dlg)),
                ft.TextButton("Delete", on_click=do_delete, style=ft.ButtonStyle(color=t.DANGER)),
            ],
        )
        t.open_dialog(page, dlg)

    # ---------------- add / edit form ----------------
    def show_form(student=None):
        fields = {
            "full_name": t.field("Full name *", width=300),
            "roll_number": t.field("Roll number *", width=300),
            "department": t.field("Class / Department", width=300),
            "email": t.field("Email", width=300),
            "phone": t.field("Phone number", width=300),
            "address": t.field("Address", width=616),
        }
        for key, f in fields.items():
            v = student.get(key) if student else None
            f.value = v or ""
        fields["address"].multiline = True
        fields["address"].min_lines = 2
        fields["address"].max_lines = 4

        error = ft.Text("", color=t.DANGER, size=13)

        def on_save(e):
            data = {k: (f.value or "") for k, f in fields.items()}
            ok, message = save_student(data, student["id"] if student else None)
            if not ok:
                error.value = message
                page.update()
                return
            show_list()
            t.toast(page, "Student updated." if student else "Student registered.")

        f = fields
        form = ft.Container(
            padding=ft.Padding.all(30),
            border_radius=22,
            bgcolor=t.WHITE,
            shadow=t.shadow_soft(),
            content=ft.Column(
                [
                    ft.Text("Edit student" if student else "Register student", size=22,
                            weight=ft.FontWeight.BOLD, color=t.TEXT),
                    ft.Row([f["full_name"], f["roll_number"]], wrap=True, spacing=16),
                    ft.Row([f["department"], f["email"]], wrap=True, spacing=16),
                    ft.Row([f["phone"]], wrap=True, spacing=16),
                    f["address"],
                    error,
                    ft.Row([
                        ft.OutlinedButton("Cancel", on_click=lambda e: show_list(), height=48),
                        t.primary_button("Save student", on_save, width=190),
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
                        [ft.Text("Student Management", size=26, weight=ft.FontWeight.BOLD, color=t.TEXT),
                         count_text],
                        spacing=2,
                    ),
                    t.primary_button("Register student", lambda e: show_form(), width=190),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Row([search, status_dd], wrap=True, spacing=12, run_spacing=12),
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
    refresh(update=False)
    return holder