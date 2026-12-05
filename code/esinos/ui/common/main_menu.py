
"""Adaptive ESINOS home screen and main navigation.

This module builds the main terminal dashboard containing
the CPU scheduling, memory management, and file system laboratories.

The dashboard adapts to the available terminal width while
preserving a consistent visual identity and operation numbering.

Unsupported terminals use the application's plain-text menu.
"""

from collections.abc import Sequence
from typing import Any

from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.ui.common.console import create_console
from esinos.ui.common.layout import (
    FOUR_COLUMN_WIDTH,
    MAX_LAYOUT_WIDTH,
    screen_header,
    supports_visuals,
)
from esinos.ui.common.navigation import breadcrumb


# ============================================================
# MENU CONFIGURATION
# ============================================================


MINIMUM_MENU_WIDTH = 48

# Each section contains:
#     Section title, semantic style, and operation entries.
#
# Each operation contains:
#     Menu number, display label, and short description.
#
# Operation numbers must remain consistent with the application
# dispatch logic.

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


# ============================================================
# TERMINAL CAPABILITY DETECTION
# ============================================================


def supports_rich_menu(**kwargs: Any) -> bool:
    """Check whether the visual main menu can be displayed.

    Delegate terminal capability detection to the shared layout
    module while preserving the existing public interface.
    """
    return supports_visuals(**kwargs)


# ============================================================
# BRANDED HEADER
# ============================================================


def build_header(width: int) -> Panel:
    """Build the branded ESINOS application header."""
    return screen_header(
        "OPERATING SYSTEM SIMULATOR",
        "Explore. Simulate. Understand.",
        branded=True,
        width=width,
    )


# ============================================================
# LABORATORY SECTION
# ============================================================


def build_section(
    title: str,
    style: str,
    entries: Sequence[tuple[int, str, str]],
    width: int,
) -> Panel:
    """Build a navigation panel for one simulation laboratory.

    Args:
        title: Numbered laboratory section title.
        style: Semantic Rich style for the laboratory.
        entries: Sequence of operation numbers, labels,
            and descriptions.
        width: Available layout width. Retained for compatibility;
            Rich determines the actual panel width during rendering.

    The compact navigation layout displays operation numbers
    and labels. Descriptions remain available in the configuration.
    """
    table = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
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

    for number, label, _description in entries:
        table.add_row(
            Text(f"[{number}]", style=style),
            Text(label),
        )

    # Remove the numerical section prefix from the panel title.
    clean_title = title.split(" / ", 1)[-1]

    return Panel(
        table,
        title=Text(clean_title, style=style),
        title_align="left",
        border_style=style,
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# NAVIGATION FOOTER
# ============================================================


def build_footer() -> Panel:
    """Build the simulator exit navigation panel."""
    content = Text()

    content.append("[0]", style="brand")
    content.append("   Exit Simulator")

    return Panel(
        content,
        title=Text("NAVIGATION", style="muted"),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# APPLICATION STATUS AND OVERVIEW
# ============================================================


def _build_status() -> Table:
    """Build the application breadcrumb and readiness indicator."""
    status = Table.grid(
        expand=True,
        padding=0,
    )

    status.add_column(ratio=1)
    status.add_column(justify="right")

    status.add_row(
        breadcrumb("Home"),
        Text("READY", style="success"),
    )

    return status


def _build_overview() -> Table:
    """Build the laboratory overview and operation count."""
    operation_count = sum(
        len(entries)
        for _, _, entries in MENU_SECTIONS
    )

    overview = Table.grid(
        expand=True,
        padding=0,
    )

    overview.add_column(ratio=1)
    overview.add_column(justify="right")

    overview.add_row(
        Text("SIMULATION LABORATORIES", style="muted"),
        Text(f"{operation_count} operations", style="muted"),
    )

    return overview


# ============================================================
# RESPONSIVE NAVIGATION DASHBOARD
# ============================================================


def _build_dashboard(width: int) -> Table | Group:
    """Build the laboratory navigation layout.

    Wide terminals display a two-column dashboard.
    Narrower terminals stack laboratory panels vertically.
    """
    if width >= FOUR_COLUMN_WIDTH:
        panel_width = (width - 2) // 2

        cpu = build_section(
            *MENU_SECTIONS[0],
            width=panel_width,
        )

        memory = build_section(
            *MENU_SECTIONS[1],
            width=panel_width,
        )

        filesystem = build_section(
            *MENU_SECTIONS[2],
            width=panel_width,
        )

        dashboard = Table.grid(
            expand=True,
            padding=(0, 1),
            pad_edge=False,
        )

        dashboard.add_column(ratio=1)
        dashboard.add_column(ratio=1)

        dashboard.add_row(cpu, memory)
        dashboard.add_row(Text(""), Text(""))
        dashboard.add_row(filesystem, build_footer())

        return dashboard

    # Stack sections vertically when horizontal space is limited.
    return Group(
        build_section(*MENU_SECTIONS[0], width=width),
        Text(""),
        build_section(*MENU_SECTIONS[1], width=width),
        Text(""),
        build_section(*MENU_SECTIONS[2], width=width),
        Text(""),
        build_footer(),
    )


# ============================================================
# COMPLETE HOME SCREEN
# ============================================================


def build_main_menu(*, width: int = 100) -> Constrain:
    """Build the complete responsive ESINOS home dashboard.

    The menu contains the application status, branded header,
    laboratory overview, and navigation panels.

    Rendering is constrained to the shared maximum layout width
    to maintain readability on wide terminals.
    """
    width = min(width, MAX_LAYOUT_WIDTH)

    content = Group(
        _build_status(),
        Text(""),
        build_header(width),
        Text(""),
        _build_overview(),
        Text(""),
        _build_dashboard(width),
        Text(""),
    )

    return Constrain(
        content,
        width=width,
    )


# ============================================================
# INTERACTIVE MENU DISPLAY
# ============================================================


def show_main_menu() -> bool:
    """Display the visual menu when terminal capabilities allow it.

    Returns:
        True if the Rich menu was displayed successfully.
        False if the caller should use the plain-text fallback.
    """
    if not supports_rich_menu():
        return False

    console = create_console()

    if console.width < MINIMUM_MENU_WIDTH:
        return False

    console.print(
        build_main_menu(width=console.width)
    )

    return True
