"""Central terminal configuration."""

from io import StringIO

from rich.console import Console

from esinos.ui.common.theme import ESINOS_THEME


def create_console(*, file=None, plain=False, width=None):
    """Create a consistently configured ESINOS console."""

    return Console(
        file=file,
        width=width,
        theme=ESINOS_THEME,
        force_terminal=False if plain else None,
        color_system=None if plain else "auto",
        no_color=True if plain else None,
        markup=False,
        highlight=False,
        emoji=False,
    )


def render_plain(renderable, *, width=100):
    """Render a component as text without ANSI colors."""

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=width,
    )

    console.print(renderable)

    return buffer.getvalue()
