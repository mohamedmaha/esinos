"""Premium reusable ESINOS terminal components."""

import os
import sys

from rich import box
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from rich.constrain import Constrain as _ESINOSWidthConstraint


# Fixed 5 x 5 glyphs.
# Every letter has exactly the same dimensions.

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


def wordmark(*, gap=1):
    """Build a fixed-grid ESINOS wordmark."""

    if gap < 1:
        raise ValueError("Gap must be positive.")

    separator = " " * gap

    rows = []

    for row in range(5):

        line = separator.join(
            GLYPHS[letter][row]
            for letter in "ESINOS"
        )

        rows.append(
            line.replace("1", "█").replace("0", " ")
        )

    return "\n".join(rows)


def supports_visuals(
    *, stdin=None, stdout=None, environ=None
):
    """Detect an interactive color-capable terminal."""

    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    environ = os.environ if environ is None else environ

    if "NO_COLOR" in environ:
        return False

    if environ.get("TERM") == "dumb":
        return False

    return (
        getattr(stdin, "isatty", lambda: False)()
        and getattr(stdout, "isatty", lambda: False)()
    )


def screen_header(
    title,
    subtitle="",
    *,
    accent="brand",
    width=100,
    branded=False,
):
    """Build a properly aligned screen header."""

    from rich.align import Align
    from rich.console import Group

    elements = []

    if branded:

        if width >= 72:

            logo = Text(
                wordmark(gap=2),
                style=accent,
                justify="left",
                no_wrap=True,
                overflow="crop",
            )

            elements.append(
                Align.center(
                    logo,
                    pad=False,
                )
            )

        else:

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


def metric_strip(metrics, *, width=100, accent="brand"):
    """Render responsive performance cards."""

    from rich.console import Group

    metrics = list(metrics)

    if not metrics:
        return _ESINOSWidthConstraint((Text("No metrics available.", style="muted")), width=min(width, 112))

    columns = (
        4 if width >= 104
        else 2 if width >= 64
        else 1
    )

    columns = min(columns, len(metrics))

    grid = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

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

    for index in range(0, len(cards), columns):

        row = cards[index:index + columns]

        row += [
            Text("")
            for _ in range(columns - len(row))
        ]

        grid.add_row(*row)

    return _ESINOSWidthConstraint((grid), width=min(width, 112))


def ratio_bar(
    used,
    total,
    *,
    width=30,
    style="brand",
):
    """Render a proportional utilization bar."""

    if total <= 0:
        raise ValueError("Total must be positive.")

    if not 0 <= used <= total:
        raise ValueError("Invalid utilization value.")

    if width < 1:
        raise ValueError("Width must be positive.")

    ratio = used / total
    filled = round(ratio * width)

    result = Text()

    result.append(
        "█" * filled,
        style=style,
    )

    result.append(
        "░" * (width - filled),
        style="muted",
    )

    result.append(f" {ratio:.2%}")

    return result


def process_palette(pids):
    """Assign consistent colors within a simulation."""

    unique_pids = dict.fromkeys(
        pid for pid in pids if pid is not None
    )

    return {
        pid: PROCESS_COLORS[index % len(PROCESS_COLORS)]
        for index, pid in enumerate(unique_pids)
    }
