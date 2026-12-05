
"""Reusable terminal presentation components for ESINOS.

This module centralizes the creation of styled panels and
performance metric tables to maintain a consistent visual
identity across the terminal interface.

Components return Rich renderables without printing directly,
allowing callers to control where and how they are displayed.
"""

from collections.abc import Iterable

from rich import box
from rich.console import RenderableType
from rich.panel import Panel
from rich.style import StyleType
from rich.table import Table
from rich.text import Text


# ============================================================
# TITLED PANEL
# ============================================================


def make_panel(
    title: str,
    content: RenderableType,
    *,
    style: StyleType = "brand",
) -> Panel:
    """Create a styled ESINOS panel.

    Args:
        title: Panel heading displayed in the upper-left corner.
        content: Text or another Rich-compatible renderable.
        style: Rich style applied to the title and border.

    Returns:
        A rounded panel with consistent internal padding.
    """

    # Render plain strings literally without interpreting Rich markup.
    if isinstance(content, str):
        content = Text(content)

    return Panel(
        content,
        title=Text(title, style=style),
        title_align="left",
        border_style=style,
        box=box.ROUNDED,
        padding=(1, 2),
    )


# ============================================================
# PERFORMANCE METRICS TABLE
# ============================================================


def make_metrics(
    metrics: Iterable[tuple[object, object]],
) -> Table:
    """Create a compact table of performance indicators.

    Args:
        metrics: Iterable of label-value pairs.

    Returns:
        A two-column Rich table with right-aligned metric values.

    Rows preserve the original input order. Labels and values
    are converted to plain text before rendering.
    """

    table = Table(
        box=box.SIMPLE,
        show_header=True,
        header_style="brand",
        expand=True,
    )

    table.add_column("Metric")
    table.add_column("Value", justify="right")

    # Convert values to Text objects to preserve literal content.
    for label, value in metrics:
        table.add_row(
            Text(str(label)),
            Text(str(value), style="metric"),
        )

    return table
