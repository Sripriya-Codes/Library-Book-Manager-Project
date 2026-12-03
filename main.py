import asyncio
import importlib

import flet as ft

import screens
import theme as t
from models import init_db

# key -> (label, icon, module name, function name)
# Pages whose module/function does not exist yet show a "coming soon" screen.
PAGES = [
    ("dashboard", "Dashboard", ft.Icons.DASHBOARD_OUTLINED, "dashboard", "build"),
    ("books", "Book Management", ft.Icons.MENU_BOOK_OUTLINED, "books", "build"),
    ("students", "Student Management", ft.Icons.PEOPLE_OUTLINE, "students", "build"),
    ("issue", "Issue Books", ft.Icons.SWAP_HORIZ, "circulation", "build_issue"),
    ("return", "Return Books", ft.Icons.KEYBOARD_RETURN, "circulation", "build_return"),
    ("history", "Transaction History", ft.Icons.HISTORY, "transactions", "build"),
    ("reports", "Reports", ft.Icons.BAR_CHART, "reports", "build"),
    ("settings", "Settings", ft.Icons.SETTINGS_OUTLINED, "settings", "build"),
]


async def main(page: ft.Page):
    page.title = "BookNest - Library Book Manager"
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=t.TEAL_DARK)
    page.window.width = 1360
    page.window.height = 820
    page.window.min_width = 960
    page.window.min_height = 650

    state = {"user": None}  # who is logged in right now

    # Create tables if they don't exist yet (never deletes anything)
    try:
        init_db()
    except Exception as exc:
        print("Database setup problem:", exc)

    # ------------------------------------------------------------------
    # Switching between full screens with a fade-in
    # ------------------------------------------------------------------
    async def show(root, animated):
        page.clean()
        page.add(root)
        page.update()
        await asyncio.sleep(0.05)  # lets the first frame draw so the animation is visible
        t.play(animated)
        page.update()

    async def go_landing(e=None):
        await show(*screens.build_landing(go_login, go_signup))

    async def go_login(e=None):
        await show(*screens.build_auth(page, False, go_login, go_signup, go_landing, on_auth_success))

    async def go_signup(e=None):
        await show(*screens.build_auth(page, True, go_login, go_signup, go_landing, on_auth_success))

    async def on_auth_success(user):
        state["user"] = user
        await go_app()

    async def do_logout(e=None):
        state["user"] = None
        await go_landing()

    # ------------------------------------------------------------------
    # The app (sidebar + pages)
    # ------------------------------------------------------------------
    def message_view(icon, title, text, colour=t.MUTED):
        return ft.Column(
            [
                ft.Icon(icon, size=60, color=colour),
                ft.Text(title, size=24, weight=ft.FontWeight.BOLD, color=t.TEXT),
                ft.Text(text, color=t.MUTED, selectable=True),
            ],
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def build_page(key):
        _, label, _, module_name, func_name = next(p for p in PAGES if p[0] == key)
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name != module_name:
                return message_view(ft.Icons.ERROR_OUTLINE, "Missing package", str(exc), t.DANGER)
            module = None
        builder = getattr(module, func_name, None)
        if builder is None:
            return message_view(ft.Icons.CONSTRUCTION, label, "This page is built in the next step.")
        try:
            return builder(page)
        except Exception as exc:
            return message_view(ft.Icons.ERROR_OUTLINE, f"Could not open {label}", str(exc), t.DANGER)

    async def go_app(e=None):
        user = state["user"]
        holder = ft.Container(expand=True, padding=ft.Padding.all(32))
        menu_col = ft.Column(spacing=6)

        async def navigate(key):
            menu_col.controls = [menu_item(k, lbl, icon, k == key) for k, lbl, icon, _, _ in PAGES]
            wrapper = t.prepare(ft.Container(content=build_page(key), expand=True))
            holder.content = wrapper
            page.update()
            await asyncio.sleep(0.05)
            t.play(wrapper)
            page.update()

        def make_click(key):
            async def _click(e):
                await navigate(key)
            return _click

        def menu_item(key, label, icon, selected):
            colour = t.WHITE if selected else "#B3FFFFFF"
            return ft.Container(
                padding=ft.Padding(left=16, top=12, right=16, bottom=12),
                border_radius=12,
                bgcolor="#2EFFFFFF" if selected else None,
                ink=True,
                on_click=make_click(key),
                content=ft.Row(
                    [ft.Icon(icon, color=colour, size=20), ft.Text(label, size=14, color=colour)],
                    spacing=14,
                ),
            )

        sidebar = ft.Container(
            width=260,
            padding=ft.Padding.all(20),
            gradient=t.gradient_sidebar(),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Icon(ft.Icons.AUTO_STORIES, color=t.AQUA, size=30),
                            ft.Text("BookNest", size=22, weight=ft.FontWeight.BOLD, color=t.WHITE),
                        ],
                        spacing=10,
                    ),
                    ft.Container(height=14),
                    menu_col,
                    ft.Container(expand=True),
                    ft.Row(
                        [
                            ft.CircleAvatar(
                                content=ft.Text(user["name"][0].upper(), color=t.WHITE),
                                bgcolor=t.TEAL, radius=16,
                            ),
                            ft.Text(user["name"], size=13, color=t.WHITE, max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                        ],
                        spacing=10,
                    ),
                    ft.TextButton("Log out", icon=ft.Icons.LOGOUT, on_click=do_logout,
                                  style=ft.ButtonStyle(color="#FFB3B3")),
                    ft.Text(
                        "© 2026 BookNest. All rights reserved.\nDesigned and developed by D. Sripriya",
                        size=11,
                        color="#99FFFFFF",
                        width=220,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                spacing=6,
                expand=True,
            ),
        )

        root = ft.Container(
            expand=True,
            bgcolor=t.BG,
            content=ft.Row([sidebar, holder], spacing=0, expand=True),
        )

        page.clean()
        page.add(root)
        page.update()
        await navigate("dashboard")

    # First screen
    await go_landing()


ft.run(main)