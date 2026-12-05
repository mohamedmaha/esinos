"""Modern ESINOS main menu presentation."""

import os
import sys

from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.ui.common.console import create_console
from esinos.ui.common.navigation import breadcrumb


MENU_SECTIONS = (
    (
        "01 / CPU SCHEDULING",
        "cpu",
        (
            (1, "FCFS Scheduling",
             "First Come First Served"),
            (2, "SJF Scheduling",
             "Shortest Job First"),
            (3, "Round Robin Scheduling",
             "Time-sharing scheduling"),
            (4, "Priority Scheduling",
             "Priority-based scheduling"),
            (5, "Compare All Algorithms",
             "Performance analysis"),
            (6, "Custom CPU Scheduling",
             "Configure your own processes"),
        ),
    ),
    (
        "02 / MEMORY MANAGEMENT",
        "memory",
        (
            (7, "Contiguous Memory Allocation",
             "First Fit / Best Fit / Worst Fit"),
            (8, "Paging & Address Translation",
             "Pages / Frames / Addresses"),
            (9, "Page Replacement",
             "FIFO / LRU / Optimal"),
            (10, "Virtual Memory",
             "Integrated memory simulation"),
            (11, "TLB Management",
             "Translation cache"),
            (12, "Effective Access Time",
             "Memory performance"),
        ),
    ),
    (
        "03 / FILE SYSTEM",
        "filesystem",
        (
            (13, "Inode-Based File System",
             "Files / Inodes / Disk blocks"),
        ),
    ),
)


def supports_rich_menu(
    *, stdin=None, stdout=None, environ=None
):
    """Detect interactive terminal capabilities."""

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


def build_header(width):
    """Create the ESINOS brand header."""

    header = Text(justify="center")

    if width >= 60:
        logo = (
            "█████ █████ █████ █   █ █████ █████\n"
            "█     █       █   ██  █ █   █ █    \n"
            "████  █████   █   █ █ █ █   █ █████\n"
            "█         █   █   █  ██ █   █     █\n"
            "█████ █████ █████ █   █ █████ █████"
        )

        header.append(logo, style="brand")

    else:
        header.append("E S I N O S", style="brand")

    header.append("\n\n")
    header.append(
        "OPERATING SYSTEM SIMULATOR",
        style="bold",
    )
    header.append(
        "\nExplore. Simulate. Understand.",
        style="muted",
    )
    header.append("\n\n")
    header.append(
        "● SIMULATOR READY",
        style="success",
    )

    return Panel(
        header,
        border_style="brand",
        box=box.ROUNDED,
        padding=(1, 2),
    )


def build_section(title, style, entries, width):
    """Create an adaptive menu section."""

    table = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    table.add_column(width=4, no_wrap=True)
    table.add_column(ratio=1)

    descriptions = width >= 90

    if descriptions:
        table.add_column(ratio=1)

    for number, label, description in entries:

        cells = [
            Text(f"[{number}]", style=style),
            Text(label),
        ]

        if descriptions:
            cells.append(
                Text(description, style="muted")
            )

        table.add_row(*cells)

    return Panel(
        table,
        title=Text(title, style=style),
        title_align="left",
        border_style=style,
        box=box.ROUNDED,
        padding=(1, 1),
    )


def build_footer():
    """Create the navigation footer."""

    footer = Text()

    footer.append("[0] ", style="muted")
    footer.append("Exit Simulator")
    footer.append("\n")
    footer.append(
        "Select an operation using its number.",
        style="muted",
    )

    return Panel(
        footer,
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def build_main_menu(*, width=100):
    """Create the complete visual menu."""

    sections = [
        breadcrumb("Home"),
        build_header(width),
    ]

    for title, style, entries in MENU_SECTIONS:

        sections.append(
            build_section(
                title,
                style,
                entries,
                width,
            )
        )

    sections.append(build_footer())

    return Group(*sections)


def show_main_menu():
    """Display Rich or request the legacy fallback."""

    if not supports_rich_menu():
        return False

    console = create_console()

    console.print(
        build_main_menu(width=console.width)
    )

    return True
