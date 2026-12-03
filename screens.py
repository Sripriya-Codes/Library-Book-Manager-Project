# screens.py
# Landing page, login and signup screens.

import flet as ft

import auth
import theme as t


def _mini_card(icon, label, value, color, left, top, angle):
    card = ft.Container(
        left=left,
        top=top,
        width=230,
        padding=ft.Padding.all(18),
        border_radius=20,
        bgcolor="#F2FFFFFF",
        shadow=t.shadow_3d(),
        rotate=ft.Rotate(angle=angle),
        content=ft.Row(
            [
                ft.Container(
                    ft.Icon(icon, color=t.WHITE, size=24),
                    width=48, height=48, border_radius=14, bgcolor=color,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    [
                        ft.Text(label, size=12, color=t.MUTED),
                        ft.Text(value, size=22, weight=ft.FontWeight.BOLD, color=t.TEXT),
                    ],
                    spacing=0,
                ),
            ],
            spacing=14,
        ),
    )
    return t.lift_on_hover(card)


def _feature_card(icon, title, text):
    card = ft.Container(
        width=300,
        padding=ft.Padding.all(26),
        border_radius=22,
        bgcolor="#26FFFFFF",
        border=ft.Border.all(1, "#40FFFFFF"),
        shadow=t.shadow_3d(),
        content=ft.Column(
            [
                ft.Icon(icon, color=t.WHITE, size=34),
                ft.Text(title, size=18, weight=ft.FontWeight.BOLD, color=t.WHITE),
                ft.Text(text, size=14, color="#E6FFFFFF"),
            ],
            spacing=10,
        ),
    )
    return t.lift_on_hover(card)


def build_landing(go_login, go_signup):
    """Returns (root, animated_part)."""
    nav = ft.Row(
        [
            ft.Row(
                [
                    ft.Icon(ft.Icons.AUTO_STORIES, color=t.WHITE, size=32),
                    ft.Text("BookNest", size=24, weight=ft.FontWeight.BOLD, color=t.WHITE),
                ],
                spacing=10,
            ),
            ft.Row(
                [
                    ft.TextButton("Log in", on_click=go_login, style=ft.ButtonStyle(color=t.WHITE)),
                    ft.Button(
                        "Sign up",
                        on_click=go_signup,
                        style=ft.ButtonStyle(
                            bgcolor=t.WHITE, color=t.NAVY,
                            shape=ft.RoundedRectangleBorder(radius=12),
                        ),
                    ),
                ],
                spacing=8,
            ),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )

    hero_left = ft.Column(
        [
            ft.Container(
                ft.Text("Library management, made simple", size=13, color=t.WHITE),
                padding=ft.Padding(left=14, top=6, right=14, bottom=6),
                border_radius=30,
                bgcolor="#26FFFFFF",
            ),
            ft.Text(
                "Your library,\nbeautifully organised.",
                size=52, weight=ft.FontWeight.BOLD, color=t.WHITE,
            ),
            ft.Text(
                "Add books, register students, issue and return in seconds, "
                "and see everything on one clean dashboard.",
                size=17, color="#E6FFFFFF", width=480,
            ),
            ft.Row(
                [
                    ft.Button(
                        "Get started free",
                        on_click=go_signup,
                        height=52,
                        style=ft.ButtonStyle(
                            bgcolor=t.WHITE, color=t.NAVY,
                            shape=ft.RoundedRectangleBorder(radius=14),
                        ),
                    ),
                    ft.OutlinedButton(
                        "I have an account",
                        on_click=go_login,
                        height=52,
                        style=ft.ButtonStyle(
                            color=t.WHITE,
                            side=ft.BorderSide(1, t.WHITE),
                            shape=ft.RoundedRectangleBorder(radius=14),
                        ),
                    ),
                ],
                spacing=14,
            ),
        ],
        spacing=20,
    )

    hero_right = ft.Stack(
        [
            _mini_card(ft.Icons.MENU_BOOK_OUTLINED, "Total books", "2,000", t.TEAL, 10, 10, -0.06),
            _mini_card(ft.Icons.SWAP_HORIZ, "Issued today", "48", t.PINK, 110, 110, 0.05),
            _mini_card(ft.Icons.CHECK_CIRCLE_OUTLINE, "Available", "1,600", t.PURPLE, 20, 210, -0.03),
        ],
        width=380,
        height=330,
    )

    hero = ft.Row(
        [hero_left, hero_right],
        alignment=ft.MainAxisAlignment.CENTER,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        wrap=True,
        spacing=60,
        run_spacing=40,
    )

    features = ft.Row(
        [
            _feature_card(ft.Icons.MENU_BOOK_OUTLINED, "Book management",
                          "Track every title and every copy, with search and filters."),
            _feature_card(ft.Icons.PEOPLE_OUTLINE, "Student records",
                          "Register members and see what each one has borrowed."),
            _feature_card(ft.Icons.SWAP_HORIZ, "Issue and return",
                          "Due dates, overdue alerts and fines calculated for you."),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        wrap=True,
        spacing=24,
        run_spacing=24,
    )

    footer = ft.Container(
        padding=ft.Padding(left=0, top=50, right=0, bottom=0),
        content=ft.Row(
            [
                ft.Text(
                    "© 2026 BookNest. All rights reserved. Designed and developed by D. Sripriya.",
                    size=13,
                    color="#CCFFFFFF",
                    text_align=ft.TextAlign.CENTER,
                )
            ],
            alignment=ft.MainAxisAlignment.CENTER,
        ),
    )

    body = t.prepare(
        ft.Container(
            padding=ft.Padding(left=48, top=28, right=48, bottom=48),
            content=ft.Column(
                [nav, ft.Container(height=30), hero, ft.Container(height=50), features, footer],
                spacing=0,
            ),
        )
    )
  
    root = ft.Container(
        expand=True,
        gradient=t.gradient_pink(),
        content=ft.Column([body], scroll=ft.ScrollMode.AUTO, expand=True),
    )
    return root, body


def build_auth(page, signup, go_login, go_signup, go_landing, on_success):
    """Login or signup screen. on_success(user) is an async function."""
    name = t.field("Full name", ft.Icons.PERSON_OUTLINE)
    email = t.field("Email", ft.Icons.EMAIL_OUTLINED)
    password = t.field("Password", ft.Icons.LOCK_OUTLINE, password=True)
    confirm = t.field("Confirm password", ft.Icons.LOCK_OUTLINE, password=True)
    error = ft.Text("", color=t.DANGER, size=13, width=380)

    async def submit(e):
        if signup:
            ok, message, user = auth.signup(name.value, email.value, password.value, confirm.value)
        else:
            ok, message, user = auth.login(email.value, password.value)
        if not ok:
            error.value = message
            page.update()
            return
        await on_success(user)

    fields = [name, email, password, confirm] if signup else [email, password]
    fields[-1].on_submit = submit  # pressing Enter submits

    title = "Create your account" if signup else "Welcome back"
    subtitle = "Join BookNest in a few seconds" if signup else "Log in to manage your library"
    switch_text = "Already have an account?" if signup else "New here?"
    switch_label = "Log in" if signup else "Create an account"

    card = t.prepare(
        ft.Container(
            width=460,
            padding=ft.Padding.all(40),
            border_radius=28,
            bgcolor=t.WHITE,
            shadow=t.shadow_3d(),
            content=ft.Column(
                [
                    ft.Container(
                        ft.Icon(ft.Icons.AUTO_STORIES, color=t.WHITE, size=30),
                        width=60, height=60, border_radius=18,
                        gradient=t.gradient_sidebar(),
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Text(title, size=28, weight=ft.FontWeight.BOLD, color=t.TEXT),
                    ft.Text(subtitle, size=14, color=t.MUTED),
                    ft.Container(height=6),
                    *fields,
                    error,
                    t.primary_button("Sign up" if signup else "Log in", submit),
                    ft.Row(
                        [
                            ft.Text(switch_text, size=13, color=t.MUTED),
                            ft.TextButton(switch_label, on_click=go_login if signup else go_signup),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=0,
                    ),
                    ft.TextButton("Back to home", icon=ft.Icons.ARROW_BACK, on_click=go_landing),
                ],
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
        )
    )

    root = ft.Container(
        expand=True,
        gradient=t.gradient_aqua(),
        content=ft.Column(
            [ft.Container(card, padding=ft.Padding.all(24))],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    return root, card