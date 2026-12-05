
"""Responsive terminal layout components for ESINOS.

This module provides reusable visual components shared by
the application menus, dashboards, and simulation reports.

Responsibilities include:

    - ESINOS wordmark generation.
    - Interactive terminal capability detection.
    - Branded screen headers.
    - Responsive performance metric cards.
    - Proportional utilization bars.
    - Consistent process color assignment.

Components return Rich renderables without printing directly.
"""

import os
import sys
from collections.abc import Iterable, Mapping
from typing import TextIO

from rich import box
from rich.align import Align
from rich.console import Group
from rich.constrain import Constrain as _ESINOSWidthConstraint
from rich.panel import Panel
from rich.style import StyleType
from rich.table import Table
from rich.text import Text


# ============================================================
# RESPONSIVE LAYOUT CONFIGURATION
# ============================================================


MAX_LAYOUT_WIDTH = 112

TWO_COLUMN_WIDTH = 64
FOUR_COLUMN_WIDTH = 104

FULL_WORDMARK_WIDTH = 72


# ============================================================
# ESINOS VISUAL IDENTITY
# ============================================================


# Fixed 5 x 5 binary glyphs.
# A value of 1 represents a filled cell, while 0 represents
# an empty cell. Every letter uses identical dimensions.
GLYPHS = {
    "E": (
        "11111",
        "10000",
        "11110",
        "10000",
        "11111",
    ),
    "S": (
        "11111",
        "10000",
        "11111",
        "00001",
        "11111",
    ),
    "I": (
        "11111",
        "00100",
        "00100",
        "00100",
        "11111",
    ),
    "N": (
        "10001",
        "11001",
        "10101",
        "10011",
        "10001",
    ),
    "O": (
        "01110",
        "10001",
        "10001",
        "10001",
        "01110",
    ),
}


# Process colors are assigned in first-occurrence order.
# The palette cycles when more than eight processes are present.
PROCESS_COLORS = (
    "#60A5FA",
    "#C084FC",
    "#2DD4BF",
    "#FBBF24",
    "#F472B6",
    "#818CF8",
    "#A3E635",
    "#FB923C",
)


# ============================================================
# WORDMARK GENERATION
# ============================================================


def wordmark(*, gap: int = 1) -> str:
    """Build the fixed-grid ESINOS wordmark.

    Args:
        gap: Number of spaces separating consecutive letters.

    Returns:
        A five-line wordmark constructed from block characters.

    Raises:
        ValueError: If the gap is smaller than one.
    """
    if gap < 1:
        raise ValueError("Gap must be positive.")

    separator = " " * gap
    rows: list[str] = []

    for row in range(5):
        line = separator.join(
            GLYPHS[letter][row]
            for letter in "ESINOS"
        )

        rows.append(
            line.replace("1", "█").replace("0", " ")
        )

    return "\n".join(rows)


# ============================================================
# TERMINAL CAPABILITY DETECTION
# ============================================================


def supports_visuals(
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    environ: Mapping[str, str] | None = None,
) -> bool:
    """Determine whether interactive visual rendering is supported.

    Visual rendering requires interactive input and output streams.

    The NO_COLOR environment variable and dumb terminals disable
    the visual interface.

    Optional streams and environment mappings allow deterministic
    testing without relying on the actual terminal configuration.
    """
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    environ = os.environ if environ is None else environ

    if "NO_COLOR" in environ:
        return False

    if environ.get("TERM") == "dumb":
        return False

    # Streams without an isatty() method are treated as
    # non-interactive.
    return (
        getattr(stdin, "isatty", lambda: False)()
        and getattr(stdout, "isatty", lambda: False)()
    )


# ============================================================
# RESPONSIVE SCREEN HEADER
# ============================================================


def screen_header(
    title: str,
    subtitle: str = "",
    *,
    accent: StyleType = "brand",
    width: int = 100,
    branded: bool = False,
) -> Panel:
    """Build a centered screen header with optional ESINOS branding.

    Wide branded layouts display the full block-based wordmark.
    Narrow layouts use a compact textual representation.

    Args:
        title: Main screen heading.
        subtitle: Optional secondary description.
        accent: Style applied to the header and its border.
        width: Available terminal width in columns.
        branded: Whether to display the ESINOS wordmark.

    Returns:
        A rounded Rich panel containing the header elements.
    """
    elements: list[Text | Align] = []

    if branded:
        if width >= FULL_WORDMARK_WIDTH:
            # Prevent automatic wrapping from distorting the logo.
            logo = Text(
                wordmark(gap=2),
                style=accent,
                justify="left",
                no_wrap=True,
                overflow="crop",
            )

            elements.append(Align.center(logo, pad=False))

        else:
            # Use a compact wordmark on narrower terminals.
            elements.append(
                Text(
                    "E S I N O S",
                    style=accent,
                    justify="center",
                )
            )

        elements.append(Text(""))

    elements.append(
        Text(
            title,
            style="bold" if branded else accent,
            justify="center",
        )
    )

    if subtitle:
        elements.append(
            Text(
                subtitle,
                style="muted",
                justify="center",
            )
        )

    return Panel(
        Group(*elements),
        border_style=accent,
        box=box.ROUNDED,
        padding=(1, 1),
    )


# ============================================================
# RESPONSIVE PERFORMANCE CARDS
# ============================================================


def metric_strip(
    metrics: Iterable[tuple[object, object]],
    *,
    width: int = 100,
    accent: StyleType = "brand",
) -> _ESINOSWidthConstraint:
    """Build a responsive grid of performance metric cards.

    Layout breakpoints:
        Below 64 columns: one card per row.
        From 64 columns: two cards per row.
        From 104 columns: four cards per row.

    The number of columns never exceeds the number of metrics.
    The rendered component is constrained to a maximum width
    of 112 terminal columns.

    Args:
        metrics: Iterable of metric label-value pairs.
        width: Available terminal width.
        accent: Style applied to metric values.

    Returns:
        A width-constrained Rich renderable.
    """
    metrics = list(metrics)
    layout_width = min(width, MAX_LAYOUT_WIDTH)

    if not metrics:
        return _ESINOSWidthConstraint(
            Text("No metrics available.", style="muted"),
            width=layout_width,
        )

    # Select the appropriate number of responsive columns.
    columns = (
        4 if width >= FOUR_COLUMN_WIDTH
        else 2 if width >= TWO_COLUMN_WIDTH
        else 1
    )

    columns = min(columns, len(metrics))

    grid = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    # Give every metric card an equal share of the row width.
    for _ in range(columns):
        grid.add_column(ratio=1)

    cards = [
        Panel(
            Group(
                Text(str(label), style="muted"),
                Text(str(value), style=accent),
            ),
            border_style="border",
            box=box.ROUNDED,
            padding=(0, 1),
        )
        for label, value in metrics
    ]

    # Group cards into rows and pad incomplete rows with
    # empty renderables to preserve the grid structure.
    for index in range(0, len(cards), columns):
        row = cards[index:index + columns]

        row += [
            Text("")
            for _ in range(columns - len(row))
        ]

        grid.add_row(*row)

    # Preserve the responsive width constraint introduced
    # during the terminal layout regression fixes.
    return _ESINOSWidthConstraint(
        grid,
        width=layout_width,
    )


# ============================================================
# UTILIZATION BAR
# ============================================================


def ratio_bar(
    used: int | float,
    total: int | float,
    *,
    width: int = 30,
    style: StyleType = "brand",
) -> Text:
    """Build a proportional utilization bar.

    Filled cells represent the used portion of the resource.
    Remaining cells represent the unused portion.

    The percentage is displayed with two decimal places.

    Raises:
        ValueError: If the total is non-positive, the used value
            is outside the valid range, or the width is non-positive.
    """
    if total <= 0:
        raise ValueError("Total must be positive.")

    if not 0 <= used <= total:
        raise ValueError("Invalid utilization value.")

    if width < 1:
        raise ValueError("Width must be positive.")

    ratio = used / total
    filled = round(ratio * width)

    result = Text()

    result.append("█" * filled, style=style)
    result.append("░" * (width - filled), style="muted")
    result.append(f" {ratio:.2%}")

    return result


# ============================================================
# PROCESS COLOR ASSIGNMENT
# ============================================================


def process_palette(
    pids: Iterable[str | None],
) -> dict[str, str]:
    """Assign deterministic colors to process identifiers.

    Duplicate identifiers are removed while preserving their
    first-occurrence order.

    Idle intervals, represented by None, are excluded.

    The color palette cycles when the number of unique
    processes exceeds the number of available colors.
    """
    unique_pids = dict.fromkeys(
        pid for pid in pids if pid is not None
    )

    return {
        pid: PROCESS_COLORS[index % len(PROCESS_COLORS)]
        for index, pid in enumerate(unique_pids)
    }
