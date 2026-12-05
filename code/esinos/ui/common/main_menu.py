"""Adaptive ESINOS home screen."""

from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.ui.common.console import create_console
from esinos.ui.common.navigation import breadcrumb
from esinos.ui.common.layout import (
    screen_header,
    supports_visuals,
)


MENU_SECTIONS = (
    (
        "01 / CPU SCHEDULING",
        "cpu",
        (
            (1, "FCFS Scheduling", "First Come First Served"),
            (2, "SJF Scheduling", "Shortest Job First"),
            (3, "Round Robin Scheduling", "Time-sharing"),
            (4, "Priority Scheduling", "Priority-based"),
            (5, "Compare All Algorithms", "Performance"),
            (6, "Custom CPU Scheduling", "Custom workload"),
        ),
    ),
    (
        "02 / MEMORY MANAGEMENT",
        "memory",
        (
            (7, "Contiguous Memory Allocation", "Allocation strategies"),
            (8, "Paging & Address Translation", "Pages and frames"),
            (9, "Page Replacement", "FIFO / LRU / Optimal"),
            (10, "Virtual Memory", "Memory simulation"),
            (11, "TLB Management", "Translation cache"),
            (12, "Effective Access Time", "Access latency"),
        ),
    ),
    (
        "03 / FILE SYSTEM",
        "filesystem",
        (
            (13, "Inode-Based File System", "Disk laboratory"),
        ),
    ),
)


def supports_rich_menu(**kwargs):
    """Preserve the existing visual capability interface."""

    return supports_visuals(**kwargs)


def build_header(width):
    """Build the branded ESINOS header."""

    return screen_header(
        "OPERATING SYSTEM SIMULATOR",
        "Explore. Simulate. Understand.",
        branded=True,
        width=width,
    )


def build_section(title, style, entries, width):
    """Build a compact navigation panel."""

    table = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    table.add_column(
        width=4,
        no_wrap=True,
        justify="left",
    )

    table.add_column(
        ratio=1,
        justify="left",
    )

    for number, label, description in entries:

        table.add_row(
            Text(f"[{number}]", style=style),
            Text(label),
        )

    clean_title = title.split(" / ", 1)[-1]

    return Panel(
        table,
        title=Text(clean_title, style=style),
        title_align="left",
        border_style=style,
        box=box.ROUNDED,
        padding=(0, 1),
    )


def build_footer():
    """Display exit navigation without duplicate prompts."""

    footer = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    footer.add_column(ratio=1)
    footer.add_column(justify="right")

    footer.add_row(
        Text("[0] Exit Simulator", style="muted"),
        Text("13 operations", style="muted"),
    )

    return footer


def build_main_menu(*, width=100):
    """Build a responsive main menu."""

    content = [
        breadcrumb("Home"),
        build_header(width),
    ]

    # Wide terminal: CPU and Memory side by side.

    if width >= 100:

        grid = Table.grid(
            expand=True,
            padding=(0, 1),
        )

        grid.add_column(ratio=1)
        grid.add_column(ratio=1)

        panel_width = (width - 4) // 2

        cpu = build_section(
            *MENU_SECTIONS[0],
            panel_width,
        )

        memory = build_section(
            *MENU_SECTIONS[1],
            panel_width,
        )

        grid.add_row(cpu, memory)

        content.append(grid)

    # Narrow terminal: vertically stacked sections.

    else:

        for section in MENU_SECTIONS[:2]:

            content.append(
                build_section(*section, width)
            )

    content.append(
        build_section(
            *MENU_SECTIONS[2],
            width,
        )
    )

    content.append(build_footer())

    return Group(*content)


def show_main_menu():
    """Display the visual menu or preserve plain mode."""

    if not supports_rich_menu():
        return False

    console = create_console()

    if console.width < 40:
        return False

    console.print(
        build_main_menu(width=console.width)
    )

    return True
