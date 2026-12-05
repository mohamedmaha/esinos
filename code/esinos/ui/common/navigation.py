"""Navigation and section headings."""

from rich.rule import Rule
from rich.text import Text


def breadcrumb(*sections):
    """Build a readable navigation path."""

    result = Text("ESINOS", style="brand")

    for section in sections:
        result.append(" / ", style="muted")
        result.append(str(section))

    return result


def section_title(title, *, style="brand"):
    """Build a styled section separator."""

    return Rule(
        Text(title, style=style),
        style=style,
        align="left",
    )
