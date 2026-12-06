
"""Visual paging and address translation reports for ESINOS.

This module provides Rich-based representations of logical pages,
physical frames, page table mappings, and address translation.

Reports adapt to the available terminal width and preserve
consistent page colors across mapping changes.

Both successful translations and page faults can be visualized
through a structured address translation pipeline.

All reporting operations are read-only.
"""

from collections.abc import Iterable, Mapping

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.style import StyleType
from rich.table import Table
from rich.text import Text

from esinos.memory.paging.address_translation import (
    PageFaultError,
    TranslationResult,
)
from esinos.memory.paging.page_table import PageTable
from esinos.ui.common.layout import (
    metric_strip,
    process_palette,
    ratio_bar,
)
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title


# ============================================================
# VISUAL CONFIGURATION
# ============================================================


MAX_RENDER_WIDTH = 112
MAX_GRID_COLUMNS = 8
SLOT_COLUMN_WIDTH = 15
COMPACT_DISPLAY_LIMIT = 16

MemorySlot = tuple[str, str, StyleType]


# ============================================================
# SHARED REPORT VALIDATION
# ============================================================


def _validate_page_size(page_size: int) -> None:
    """Require a strictly positive integer page size."""
    if type(page_size) is not int or page_size <= 0:
        raise ValueError("Invalid page size.")


# ============================================================
# PAGE COLORS
# ============================================================


def page_palette(table: PageTable) -> dict[str, str]:
    """Build stable colors for the complete logical page space.

    Colors are assigned independently of page presence and
    physical frame ownership, so mapping changes do not alter
    existing page color assignments.
    """
    return process_palette(
        f"P{page}" for page in range(table.page_count)
    )


def page_color(
    palette: Mapping[str, str],
    page: int,
) -> str:
    """Return the assigned color for a logical page."""
    return palette[f"P{page}"]


# ============================================================
# REUSABLE MEMORY SLOT GRID
# ============================================================


def build_slot_grid(
    slots: Iterable[MemorySlot],
    *,
    width: int = 100,
) -> Table | Text:
    """Arrange page or frame cells in a responsive grid.

    Each slot contains a label, displayed value, and semantic
    style. The number of columns depends on the available
    terminal width and the number of slots.

    Incomplete rows are padded with empty text cells.
    """
    slots = list(slots)

    if not slots:
        return Text("No entries.", style="muted")

    columns = min(
        len(slots),
        MAX_GRID_COLUMNS,
        max(1, width // SLOT_COLUMN_WIDTH),
    )

    grid = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    for _ in range(columns):
        grid.add_column(ratio=1)

    panels = []

    for label, value, color in slots:
        content = Group(
            Text(
                label,
                style="muted",
                justify="center",
            ),
            Text(
                value,
                style=color,
                justify="center",
            ),
        )

        panels.append(
            Panel(
                content,
                border_style=(
                    "border" if color == "muted" else color
                ),
                box=box.ROUNDED,
                padding=(0, 0),
            )
        )

    for start in range(0, len(panels), columns):
        row = panels[start : start + columns]

        # Complete the final row without modifying the panels list.
        padding = [
            Text("")
            for _ in range(columns - len(row))
        ]

        grid.add_row(*row, *padding)

    return grid


# ============================================================
# LOGICAL PAGE SPACE
# ============================================================


def build_logical_pages(
    table: PageTable,
    *,
    width: int = 100,
) -> Table | Text:
    """Visualize all logical pages and their current mappings.

    Present pages display their physical frame identifier.
    Unmapped pages are displayed as ABSENT.
    """
    palette = page_palette(table)
    slots: list[MemorySlot] = []

    for entry in table.entries:
        if entry.present:
            value = f"F{entry.frame_number}"
            color = page_color(palette, entry.page_number)

        else:
            value = "ABSENT"
            color = "muted"

        slots.append(
            (f"P{entry.page_number}", value, color)
        )

    return build_slot_grid(slots, width=width)


# ============================================================
# PHYSICAL FRAME OCCUPANCY
# ============================================================


def build_physical_frames(
    table: PageTable,
    *,
    width: int = 100,
) -> Table | Text:
    """Visualize the physical frame space and page ownership.

    Occupied frames use the color of their mapped logical page.
    Unoccupied frames are displayed as FREE.
    """
    palette = page_palette(table)

    # Index present pages by their physical frame number.
    owners = {
        entry.frame_number: entry.page_number
        for entry in table.entries
        if entry.present
    }

    slots: list[MemorySlot] = []

    for frame in range(table.frame_count):
        if frame in owners:
            page = owners[frame]
            value = f"P{page}"
            color = page_color(palette, page)

        else:
            value = "FREE"
            color = "muted"

        slots.append((f"F{frame}", value, color))

    return build_slot_grid(slots, width=width)


# ============================================================
# COMPLETE PAGE TABLE
# ============================================================


def build_page_table(table: PageTable) -> Table:
    """Build the complete logical page table.

    Every entry displays its page number, physical frame,
    presence bit, and mapping status.
    """
    palette = page_palette(table)

    result = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for label in ("Page", "Frame", "Present bit", "Status"):
        result.add_column(
            label,
            justify="center",
        )

    for entry in table.entries:
        result.add_row(
            Text(
                f"P{entry.page_number}",
                style=(
                    page_color(palette, entry.page_number)
                    if entry.present
                    else "muted"
                ),
            ),
            Text(
                f"F{entry.frame_number}"
                if entry.present
                else "-"
            ),
            Text("1" if entry.present else "0"),
            Text(
                "PRESENT" if entry.present else "ABSENT",
                style="success" if entry.present else "muted",
            ),
        )

    return result


# ============================================================
# COMPLETE PAGING DASHBOARD
# ============================================================


def build_paging_dashboard(
    table: PageTable,
    page_size: int,
    *,
    width: int = 100,
    details: bool = True,
) -> Constrain:
    """Build the responsive paging laboratory dashboard.

    The dashboard includes logical memory capacity, physical
    memory capacity, page mappings, frame occupancy, and
    physical memory utilization.

    Compact mode displays small page and frame grids while
    avoiding excessively large reports.

    Detailed mode always displays the complete page table
    and both memory grids.

    Raises:
        TypeError: If table is not a PageTable instance.
        ValueError: If page_size is not a positive integer.
    """
    if not isinstance(table, PageTable):
        raise TypeError("Invalid page table.")

    _validate_page_size(page_size)

    width = min(width, MAX_RENDER_WIDTH)

    used = len(table.used_frames)
    free = len(table.free_frames)

    utilization = used / table.frame_count * 100

    elements: list[RenderableType] = [
        breadcrumb("Memory Management", "Paging"),
        Text(""),
        Text(
            "Address Translation Explorer",
            style="memory",
        ),
        Text(
            "Logical memory / Page table / Physical frames",
            style="muted",
        ),
        Text(""),
        metric_strip(
            [
                (
                    "Logical Memory",
                    f"{table.page_count * page_size} B",
                ),
                (
                    "Physical Memory",
                    f"{table.frame_count * page_size} B",
                ),
                ("Page Size", f"{page_size} B"),
                (
                    "Mapped Pages",
                    f"{table.mapped_pages} / {table.page_count}",
                ),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
    ]

    # Small configurations remain visible in compact mode.
    # Larger configurations are available through option 3.
    if details or table.page_count <= COMPACT_DISPLAY_LIMIT:
        elements.extend(
            [
                section_title(
                    "01 / LOGICAL PAGE SPACE",
                    style="memory",
                ),
                build_logical_pages(table, width=width),
                Text(""),
            ]
        )

    if details or table.frame_count <= COMPACT_DISPLAY_LIMIT:
        elements.extend(
            [
                section_title(
                    "02 / PHYSICAL FRAME OCCUPANCY",
                    style="memory",
                ),
                build_physical_frames(table, width=width),
                Text(""),
            ]
        )

    elements.extend(
        [
            Text(
                f"Used frames: {used}  |  Free frames: {free}",
                style="muted",
            ),
            ratio_bar(
                used,
                table.frame_count,
                width=min(60, width - 12),
                style="memory",
            ),
            Text(
                f"Physical memory utilization: {utilization:.2f}%",
                style="memory",
            ),
            Text(""),
        ]
    )

    if details:
        elements.extend(
            [
                section_title(
                    "03 / PAGE TABLE",
                    style="memory",
                ),
                build_page_table(table),
                Text(
                    "Present bit: 1 = mapped, 0 = absent.",
                    style="muted",
                ),
            ]
        )

    else:
        elements.append(
            Text(
                "Select [3] to inspect the complete page table.",
                style="muted",
            )
        )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# TRANSLATION PIPELINE COMPONENTS
# ============================================================


def _translation_step(
    title: str,
    *lines: RenderableType,
    accent: StyleType = "memory",
) -> Panel:
    """Build one stage of the address translation pipeline."""
    return Panel(
        Group(*lines),
        title=Text(title, style=accent),
        title_align="left",
        border_style=accent,
        box=box.ROUNDED,
        padding=(1, 1),
    )


def _translation_arrow() -> Text:
    """Build a centered connector between pipeline stages."""
    return Text(
        "↓",
        style="muted",
        justify="center",
    )


def _centered(
    value: object,
    style: StyleType = "",
) -> Text:
    """Convert a value into centered literal Rich text."""
    return Text(
        str(value),
        style=style,
        justify="center",
    )


# ============================================================
# COMPLETE ADDRESS TRANSLATION REPORT
# ============================================================


def build_translation_report(
    result: TranslationResult | PageFaultError,
    page_size: int,
    *,
    width: int = 100,
) -> Constrain:
    """Visualize a successful address translation or a page fault.

    The pipeline displays logical address decomposition,
    page table lookup, and either the resolved physical
    address or the detected page fault.

    Missing pages are not loaded automatically by this laboratory.

    Raises:
        TypeError: If result is not a supported translation outcome.
        ValueError: If page_size is not a positive integer.
    """
    if not isinstance(result, (TranslationResult, PageFaultError)):
        raise TypeError("Invalid translation result.")

    _validate_page_size(page_size)

    width = min(width, MAX_RENDER_WIDTH)

    address = result.logical_address
    page = result.page_number
    offset = result.offset

    elements: list[RenderableType] = [
        breadcrumb(
            "Memory Management",
            "Address Translation",
        ),
        Text(""),
        Text("Address Translation Pipeline", style="memory"),
        Text(f"Page size: {page_size} B", style="muted"),
        Text(""),
        _translation_step(
            "01 / LOGICAL ADDRESS",
            _centered(address, "memory"),
        ),
        _translation_arrow(),
        metric_strip(
            [
                ("Page Number", page),
                ("Offset", offset),
            ],
            width=width,
            accent="memory",
        ),
        _centered(
            f"{address} // {page_size} = {page}",
            "muted",
        ),
        _centered(
            f"{address} % {page_size} = {offset}",
            "muted",
        ),
        _translation_arrow(),
    ]

    if isinstance(result, PageFaultError):
        # An absent page cannot resolve to a physical frame.
        elements.extend(
            [
                _translation_step(
                    "02 / PAGE TABLE LOOKUP",
                    _centered(
                        f"Page {page} -> ABSENT",
                        "error",
                    ),
                    _centered("Present bit = 0", "muted"),
                    accent="error",
                ),
                _translation_arrow(),
                _translation_step(
                    "03 / PAGE FAULT",
                    _centered(
                        f"Page {page} is not present.",
                        "error",
                    ),
                    _centered(
                        "Physical address cannot be resolved.",
                    ),
                    _centered(
                        "No page was loaded automatically.",
                        "muted",
                    ),
                    accent="error",
                ),
            ]
        )

    else:
        frame = result.frame_number
        physical = result.physical_address

        # Display the translation recorded by the memory engine.
        elements.extend(
            [
                _translation_step(
                    "02 / PAGE TABLE LOOKUP",
                    _centered(
                        f"Page {page} -> Frame {frame}",
                        "memory",
                    ),
                    _centered("Present bit = 1", "success"),
                ),
                _translation_arrow(),
                _translation_step(
                    "03 / PHYSICAL ADDRESS",
                    _centered(physical, "success"),
                    _centered(
                        f"{frame} * {page_size} + "
                        f"{offset} = {physical}"
                    ),
                    accent="success",
                ),
                Text(""),
                status_message(
                    "Translation completed successfully.",
                    level="success",
                ),
            ]
        )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# PAGING NAVIGATION
# ============================================================


def build_paging_navigation() -> Panel:
    """Build the paging laboratory operation navigation panel."""
    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    operations = (
        (1, "Map a Page"),
        (2, "Unmap a Page"),
        (3, "Show Page Table"),
        (4, "Translate Logical Address"),
        (0, "Back to Main Menu"),
    )

    for number, label in operations:
        menu.add_row(
            Text(
                f"[{number}]",
                style="memory" if number else "muted",
            ),
            Text(label),
        )

    return Panel(
        menu,
        title=Text(
            "PAGING OPERATIONS",
            style="memory",
        ),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )
