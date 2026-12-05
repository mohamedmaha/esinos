
"""Reusable navigation and section headings for ESINOS.

This module provides consistent navigation paths and section
separators across menus, dashboards, and simulation reports.

Components return Rich renderables without printing directly.
"""

from rich.rule import Rule
from rich.style import StyleType
from rich.text import Text


def breadcrumb(*sections: object) -> Text:
    """Build a navigation path starting from the ESINOS root.

    Args:
        *sections: Ordered navigation sections, converted to text.

    Returns:
        A Rich Text object representing the complete navigation path.

    Example:
        breadcrumb("Memory", "Virtual Memory")
        produces "ESINOS / Memory / Virtual Memory".
    """
    result = Text("ESINOS", style="brand")

    # Preserve section order and use muted navigation separators.
    for section in sections:
        result.append(" / ", style="muted")
        result.append(str(section))

    return result


def section_title(
    title: str,
    *,
    style: StyleType = "brand",
) -> Rule:
    """Build a styled, left-aligned section separator.

    Args:
        title: Section heading displayed as literal text.
        style: Rich style applied to the heading and separator.

    Returns:
        A Rich Rule using the requested semantic style.
    """
    return Rule(
        Text(title, style=style),
        style=style,
        align="left",
    )
