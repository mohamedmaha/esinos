"""Consistent status messages."""

from rich.text import Text

STATUS = {
    "success": ("SUCCESS", "success"),
    "warning": ("WARNING", "warning"),
    "error": ("ERROR", "error"),
    "info": ("INFO", "info"),
}


def status_message(message, *, level="info"):
    """Create a styled and accessible status message."""

    if level not in STATUS:
        raise ValueError(f"Unknown status level: {level}")

    label, style = STATUS[level]

    result = Text(f"[{label}] ", style=style)
    result.append(str(message))

    return result
