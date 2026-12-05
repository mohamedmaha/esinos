
"""Central terminal configuration for ESINOS.

This module provides consistently configured Rich consoles,
plain-text rendering for testing, and interactive terminal
detection.

Visual components share the ESINOS theme while retaining
compatibility with redirected output and non-interactive sessions.
"""

import builtins
from collections.abc import Callable
from io import StringIO
from typing import TextIO

from rich.console import Console, RenderableType

from esinos.ui.common.theme import ESINOS_THEME


# ============================================================
# CONSOLE CREATION
# ============================================================


def create_console(
    *,
    file: TextIO | None = None,
    plain: bool = False,
    width: int | None = None,
) -> Console:
    """Create a consistently configured ESINOS console.

    Args:
        file: Optional text output stream. Defaults to standard output.
        plain: Disable terminal colors and styling when enabled.
        width: Optional console width in terminal columns.

    Returns:
        A Rich console configured with the shared ESINOS theme.
    """
    return Console(
        file=file,
        width=width,
        theme=ESINOS_THEME,
        force_terminal=False if plain else None,
        color_system=None if plain else "auto",
        no_color=True if plain else None,

        # Prevent automatic interpretation of presentation content.
        markup=False,
        highlight=False,
        emoji=False,
    )


# ============================================================
# PLAIN-TEXT RENDERING
# ============================================================


def render_plain(
    renderable: RenderableType,
    *,
    width: int = 100,
) -> str:
    """Render a Rich component as plain text without ANSI styling.

    Output is captured in memory instead of being printed to
    the terminal.

    A fixed console width provides predictable rendering for
    automated tests and layout verification.

    Args:
        renderable: Rich-compatible component to render.
        width: Rendering width in terminal columns.

    Returns:
        The complete rendered text, including line breaks.
    """
    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=width,
    )

    console.print(renderable)

    return buffer.getvalue()


# ============================================================
# INTERACTIVE TERMINAL DETECTION
# ============================================================


def get_interactive_console(
    input_fn: Callable[..., str],
    output_fn: Callable[..., None],
    *,
    minimum_width: int = 48,
) -> Console | None:
    """Return a console suitable for an interactive ESINOS session.

    Visual rendering is enabled only when:

        - Standard input and output functions are used.
        - The terminal supports visual rendering.
        - The available width meets the minimum requirement.

    Custom input and output callbacks retain the plain-text
    interface, preserving compatibility with automated tests.

    Returns:
        A configured Rich console, or None when visual rendering
        is unavailable.
    """
    # Keep this import local to avoid eager coupling with layout.
    from esinos.ui.common.layout import supports_visuals

    # Custom callbacks indicate that the caller controls interaction.
    if input_fn is not builtins.input:
        return None

    if output_fn is not builtins.print:
        return None

    # Respect terminal capabilities and environment configuration.
    if not supports_visuals():
        return None

    console = create_console()

    # Narrow terminals use the plain-text fallback interface.
    if console.width < minimum_width:
        return None

    return console
