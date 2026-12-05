"""Reusable terminal presentation components."""

from rich import box
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def make_panel(title, content, *, style="brand"):
    """Create a titled ESINOS panel."""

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


def make_metrics(metrics):
    """Create a compact table of performance indicators."""

    table = Table(
        box=box.SIMPLE,
        show_header=True,
        header_style="brand",
        expand=True,
    )

    table.add_column("Metric")
    table.add_column("Value", justify="right")

    for label, value in metrics:
        table.add_row(
            Text(str(label)),
            Text(str(value), style="metric"),
        )

    return table
