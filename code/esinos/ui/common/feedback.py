"""Centralized terminal feedback for ESINOS."""

import builtins

from esinos.ui.common import console as console_api

from esinos.ui.common.messages import status_message


_REAL_INPUT = builtins.input
_REAL_PRINT = builtins.print

LEVELS = frozenset({
    "success",
    "info",
    "warning",
    "error",
})


def safe_feedback_text(message):
    """Escape nonprintable characters in visual feedback."""

    if not isinstance(message, str):
        raise TypeError("Feedback must be a string.")

    return "".join(
        character
        if character.isprintable()
        else repr(character)[1:-1]
        for character in message
    )


def build_feedback(message, *, level="info"):
    """Reuse the original semantic message renderer."""

    if level not in LEVELS:
        raise ValueError("Unknown feedback level.")

    return status_message(
        safe_feedback_text(message),
        level=level,
    )


def emit_feedback(
    input_fn,
    output_fn,
    level,
    message,
):
    """Display semantic feedback or preserve legacy output."""

    # Preserve injected callbacks and automated tests.

    if (
        input_fn is not _REAL_INPUT
        or output_fn is not _REAL_PRINT
    ):
        return output_fn(message)

    console = console_api.get_interactive_console(
        input_fn,
        output_fn,
    )

    # Preserve NO_COLOR, redirected streams
    # and unsupported terminal configurations.

    if console is None:
        return output_fn(message)

    # Keep intentional leading blank lines.
    # Escape any remaining control characters.

    body = message.lstrip("\n")

    blank_lines = len(message) - len(body)

    for _ in range(blank_lines):
        console.print()

    console.print(
        build_feedback(body, level=level),
        width=min(console.width, 112),
    )
