
"""Centralized semantic terminal feedback for ESINOS.

This module provides consistent success, information, warning,
and error messages throughout the terminal interface.

Interactive sessions use Rich-based semantic feedback, while
custom callbacks and unsupported terminal configurations retain
the original plain-text output behavior.

Nonprintable characters are escaped before visual rendering
to prevent unintended terminal control sequences.
"""

import builtins
from collections.abc import Callable
from typing import Any

from rich.text import Text

from esinos.ui.common import console as console_api
from esinos.ui.common.messages import status_message


# ============================================================
# FEEDBACK CONFIGURATION
# ============================================================


# Preserve references to the original built-in interaction functions.
_REAL_INPUT = builtins.input
_REAL_PRINT = builtins.print

LEVELS = frozenset({
    "success",
    "info",
    "warning",
    "error",
})


# ============================================================
# SAFE TEXT RENDERING
# ============================================================


def safe_feedback_text(message: str) -> str:
    """Escape nonprintable characters in visual feedback.

    Printable characters are preserved, while control characters
    are converted to their escaped textual representations.

    Args:
        message: Original feedback message.

    Returns:
        A sanitized string suitable for visual terminal rendering.

    Raises:
        TypeError: If the message is not a string.
    """
    if not isinstance(message, str):
        raise TypeError("Feedback must be a string.")

    return "".join(
        character
        if character.isprintable()
        else repr(character)[1:-1]
        for character in message
    )


# ============================================================
# SEMANTIC FEEDBACK CONSTRUCTION
# ============================================================


def build_feedback(
    message: str,
    *,
    level: str = "info",
) -> Text:
    """Build a styled semantic feedback message.

    Supported levels are success, info, warning, and error.

    Message sanitization is performed before delegating rendering
    to the shared status message component.

    Args:
        message: Feedback content.
        level: Semantic feedback level.

    Returns:
        A styled Rich Text object.

    Raises:
        ValueError: If the feedback level is unsupported.
        TypeError: If the message is not a string.
    """
    if level not in LEVELS:
        raise ValueError("Unknown feedback level.")

    return status_message(
        safe_feedback_text(message),
        level=level,
    )


# ============================================================
# FEEDBACK DISPLAY AND FALLBACK
# ============================================================


def emit_feedback(
    input_fn: Callable[..., str],
    output_fn: Callable[..., Any],
    level: str,
    message: str,
) -> Any:
    """Display semantic feedback or preserve plain-text output.

    Rich rendering is used only for supported interactive sessions
    with the original built-in input and output functions.

    Custom callbacks, redirected output, narrow terminals, and
    unsupported terminal configurations retain legacy behavior.

    Args:
        input_fn: Function used to receive user input.
        output_fn: Function used to display plain-text output.
        level: Semantic feedback level.
        message: Feedback content.

    Returns:
        The output callback's result when using plain-text output,
        or None after successful Rich rendering.
    """

    # Preserve injected callbacks and automated test behavior.
    if (
        input_fn is not _REAL_INPUT
        or output_fn is not _REAL_PRINT
    ):
        return output_fn(message)

    console = console_api.get_interactive_console(
        input_fn,
        output_fn,
    )

    # Respect terminal capabilities and environment settings.
    if console is None:
        return output_fn(message)

    # Preserve intentional leading line breaks separately.
    # All remaining nonprintable characters are escaped by
    # build_feedback().
    body = message.lstrip("\n")
    blank_lines = len(message) - len(body)

    for _ in range(blank_lines):
        console.print()

    # Limit feedback rendering to the shared maximum UI width.
    console.print(
        build_feedback(body, level=level),
        width=min(console.width, 112),
    )
