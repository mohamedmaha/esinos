
"""Reusable semantic status messages for ESINOS.

This module provides consistent visual formatting for success,
warning, error, and informational messages.

Each status combines an explicit textual label with a semantic
style defined by the shared ESINOS terminal theme.
"""

from rich.text import Text


# Map each status level to its display label and theme style.
STATUS: dict[str, tuple[str, str]] = {
    "success": ("SUCCESS", "success"),
    "warning": ("WARNING", "warning"),
    "error": ("ERROR", "error"),
    "info": ("INFO", "info"),
}


def status_message(
    message: object,
    *,
    level: str = "info",
) -> Text:
    """Create a styled and accessible status message.

    Args:
        message: Content to display, converted to plain text.
        level: Semantic status level defined in STATUS.

    Returns:
        A Rich Text object containing the status label and message.

    Raises:
        ValueError: If the status level is unsupported.
    """
    if level not in STATUS:
        raise ValueError(f"Unknown status level: {level}")

    label, style = STATUS[level]

    # Explicit labels keep messages understandable without colors.
    result = Text(f"[{label}] ", style=style)

    # Append literal text without interpreting Rich markup.
    result.append(str(message))

    return result
