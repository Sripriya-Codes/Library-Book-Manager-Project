import flet as ft

# ---- Colors (from your screenshot + color1 + color2 images) ----
NAVY = "#140F2D"
AQUA = "#2EFFD8"
PURPLE = "#7B4BB7"
PINK = "#F055B5"
ORANGE = "#F0A858"
TEAL_DARK = "#0B5C5B"
TEAL = "#0E7C7B"
BG = "#F4F7F8"
TEXT = "#1B2430"
MUTED = "#6B7785"
WHITE = "#FFFFFF"
DANGER = "#D64545"
SUCCESS = "#1FA971"


# ---- Gradients ----
def gradient_pink():
    """color2 image: navy -> purple -> pink -> orange."""
    return ft.LinearGradient(
        begin=ft.Alignment.TOP_LEFT,
        end=ft.Alignment.BOTTOM_RIGHT,
        colors=[NAVY, PURPLE, PINK, ORANGE],
    )


def gradient_aqua():
    """color1 image: navy -> aqua."""
    return ft.LinearGradient(
        begin=ft.Alignment.TOP_CENTER,
        end=ft.Alignment.BOTTOM_CENTER,
        colors=[NAVY, "#12304A", "#1C6B6E", AQUA],
    )


def gradient_sidebar():
    return ft.LinearGradient(
        begin=ft.Alignment.TOP_CENTER,
        end=ft.Alignment.BOTTOM_CENTER,
        colors=[NAVY, "#0F3D4C", TEAL_DARK],
    )


# ---- Shadows ----
def shadow_3d():
    """Layered shadow gives the floating '3D' feel."""
    return [
        ft.BoxShadow(blur_radius=40, color="#40000000", offset=ft.Offset(0, 20)),
        ft.BoxShadow(blur_radius=8, color="#26000000", offset=ft.Offset(0, 4)),
    ]


def shadow_soft():
    """Light shadow for cards inside the app."""
    return [ft.BoxShadow(blur_radius=20, color="#14000000", offset=ft.Offset(0, 6))]


# ---- Animations ----
def prepare(control):
    """Call BEFORE showing a control: starts invisible and slightly low."""
    control.opacity = 0
    control.offset = ft.Offset(0, 0.06)
    control.animate_opacity = ft.Animation(600, ft.AnimationCurve.EASE_OUT)
    control.animate_offset = ft.Animation(600, ft.AnimationCurve.EASE_OUT)
    return control


def play(control):
    """Call AFTER it is on screen: fades in and slides up."""
    control.opacity = 1
    control.offset = ft.Offset(0, 0)


def lift_on_hover(container):
    """Container grows slightly when the mouse is over it."""
    container.scale = 1
    container.animate_scale = ft.Animation(250, ft.AnimationCurve.EASE_OUT)

    def _hover(e):
        container.scale = 1.06 if str(e.data).lower() == "true" else 1
        container.update()

    container.on_hover = _hover
    return container


# ---- Dialogs and toasts (work on old and new Flet) ----
def open_dialog(page, dialog):
    if hasattr(page, "show_dialog"):
        page.show_dialog(dialog)
    else:
        page.open(dialog)


def close_dialog(page, dialog=None):
    if hasattr(page, "pop_dialog"):
        page.pop_dialog()
    else:
        page.close(dialog)


def toast(page, message, error=False):
    """Small message at the bottom of the screen."""
    snack = ft.SnackBar(
        content=ft.Text(message, color=WHITE),
        bgcolor=DANGER if error else SUCCESS,
    )
    open_dialog(page, snack)


# ---- Form helpers ----
def field(label, icon=None, password=False, width=380):
    return ft.TextField(
        label=label,
        prefix_icon=icon,
        password=password,
        can_reveal_password=password,
        width=width,
        border_radius=12,
        filled=True,
        bgcolor=BG,
        border_color="#E1E7EA",
        focused_border_color=TEAL,
        cursor_color=TEAL,
    )


def primary_button(text, on_click, width=380):
    return ft.Button(
        text,
        on_click=on_click,
        width=width,
        height=50,
        style=ft.ButtonStyle(
            bgcolor=TEAL_DARK,
            color=WHITE,
            shape=ft.RoundedRectangleBorder(radius=12),
        ),
    )