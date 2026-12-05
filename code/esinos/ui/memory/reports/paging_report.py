"""Visual paging and address translation reports."""

from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.paging.page_table import PageTable

from esinos.memory.paging.address_translation import (
    TranslationResult,
    PageFaultError,
)

from esinos.ui.common.layout import (
    metric_strip,
    process_palette,
    ratio_bar,
)

from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)

from esinos.ui.common.messages import status_message


# --------------------------------------------------
# VISUAL IDENTITY
# --------------------------------------------------

def page_palette(table):
    """Keep page colors stable across mapping changes."""

    return process_palette(
        [f"P{page}" for page in range(table.page_count)]
    )


def page_color(palette, page):
    return palette[f"P{page}"]


# --------------------------------------------------
# REUSABLE MEMORY CELL GRID
# --------------------------------------------------

def build_slot_grid(slots, *, width=100):
    """Arrange page or frame cells responsively."""

    slots = list(slots)

    if not slots:
        return Text("No entries.", style="muted")

    columns = min(
        len(slots),
        8,
        max(1, width // 15),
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

        row = panels[start:start + columns]

        row += [
            Text("")
            for _ in range(columns - len(row))
        ]

        grid.add_row(*row)

    return grid


# --------------------------------------------------
# LOGICAL PAGE SPACE
# --------------------------------------------------

def build_logical_pages(table, *, width=100):

    palette = page_palette(table)

    slots = []

    for entry in table.entries:

        if entry.present:

            value = f"F{entry.frame_number}"

            color = page_color(
                palette,
                entry.page_number,
            )

        else:

            value = "ABSENT"
            color = "muted"

        slots.append(
            (
                f"P{entry.page_number}",
                value,
                color,
            )
        )

    return build_slot_grid(
        slots,
        width=width,
    )


# --------------------------------------------------
# PHYSICAL FRAME OCCUPANCY
# --------------------------------------------------

def build_physical_frames(table, *, width=100):

    palette = page_palette(table)

    owners = {
        entry.frame_number: entry.page_number
        for entry in table.entries
        if entry.present
    }

    slots = []

    for frame in range(table.frame_count):

        if frame in owners:

            page = owners[frame]

            value = f"P{page}"

            color = page_color(palette, page)

        else:

            value = "FREE"
            color = "muted"

        slots.append(
            (f"F{frame}", value, color)
        )

    return build_slot_grid(
        slots,
        width=width,
    )


# --------------------------------------------------
# CENTERED PAGE TABLE
# --------------------------------------------------

def build_page_table(table):

    palette = page_palette(table)

    result = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for label in (
        "Page", "Frame", "Present bit", "Status"
    ):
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
                style=(
                    "success" if entry.present else "muted"
                ),
            ),
        )

    return result


# --------------------------------------------------
# COMPLETE PAGING DASHBOARD
# --------------------------------------------------

def build_paging_dashboard(
    table,
    page_size,
    *,
    width=100,
    details=True,
):
    """Render the current paging state without mutation."""

    if not isinstance(table, PageTable):
        raise TypeError("Invalid page table.")

    if type(page_size) is not int or page_size <= 0:
        raise ValueError("Invalid page size.")

    width = min(width, 112)

    used = len(table.used_frames)
    free = len(table.free_frames)

    utilization = used / table.frame_count * 100

    elements = [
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

    # Small configurations remain visible immediately.
    # Large configurations use option 3 for full details.

    if details or table.page_count <= 16:

        elements.extend([
            section_title(
                "01 / LOGICAL PAGE SPACE",
                style="memory",
            ),
            build_logical_pages(table, width=width),
            Text(""),
        ])

    if details or table.frame_count <= 16:

        elements.extend([
            section_title(
                "02 / PHYSICAL FRAME OCCUPANCY",
                style="memory",
            ),
            build_physical_frames(table, width=width),
            Text(""),
        ])

    elements.extend([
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
    ])

    if details:

        elements.extend([
            section_title(
                "03 / PAGE TABLE",
                style="memory",
            ),
            build_page_table(table),
            Text(
                "Present bit: 1 = mapped, 0 = absent.",
                style="muted",
            ),
        ])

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


# --------------------------------------------------
# TRANSLATION PIPELINE
# --------------------------------------------------

def build_translation_report(
    result,
    page_size,
    *,
    width=100,
):
    """Visualize a successful translation or page fault."""

    if not isinstance(
        result,
        (TranslationResult, PageFaultError),
    ):
        raise TypeError("Invalid translation result.")

    if type(page_size) is not int or page_size <= 0:
        raise ValueError("Invalid page size.")

    width = min(width, 112)

    address = result.logical_address
    page = result.page_number
    offset = result.offset

    fault = isinstance(result, PageFaultError)

    def step(title, *lines, accent="memory"):

        return Panel(
            Group(*lines),
            title=Text(title, style=accent),
            title_align="left",
            border_style=accent,
            box=box.ROUNDED,
            padding=(1, 1),
        )

    def arrow():

        return Text(
            "↓",
            style="muted",
            justify="center",
        )

    def centered(value, style=""):

        return Text(
            str(value),
            style=style,
            justify="center",
        )

    elements = [
        breadcrumb(
            "Memory Management",
            "Address Translation",
        ),
        Text(""),
        Text("Address Translation Pipeline", style="memory"),
        Text(f"Page size: {page_size} B", style="muted"),
        Text(""),
        step(
            "01 / LOGICAL ADDRESS",
            centered(address, "memory"),
        ),
        arrow(),
        metric_strip(
            [
                ("Page Number", page),
                ("Offset", offset),
            ],
            width=width,
            accent="memory",
        ),
        centered(
            f"{address} // {page_size} = {page}",
            "muted",
        ),
        centered(
            f"{address} % {page_size} = {offset}",
            "muted",
        ),
        arrow(),
    ]

    if fault:

        elements.extend([
            step(
                "02 / PAGE TABLE LOOKUP",
                centered(f"Page {page} -> ABSENT", "error"),
                centered("Present bit = 0", "muted"),
                accent="error",
            ),
            arrow(),
            step(
                "03 / PAGE FAULT",
                centered(
                    f"Page {page} is not present.",
                    "error",
                ),
                centered(
                    "Physical address cannot be resolved.",
                ),
                centered(
                    "No page was loaded automatically.",
                    "muted",
                ),
                accent="error",
            ),
        ])

    else:

        frame = result.frame_number
        physical = result.physical_address

        elements.extend([
            step(
                "02 / PAGE TABLE LOOKUP",
                centered(
                    f"Page {page} -> Frame {frame}",
                    "memory",
                ),
                centered("Present bit = 1", "success"),
            ),
            arrow(),
            step(
                "03 / PHYSICAL ADDRESS",
                centered(physical, "success"),
                centered(
                    f"{frame} * {page_size} + {offset} = {physical}"
                ),
                accent="success",
            ),
            Text(""),
            status_message(
                "Translation completed successfully.",
                level="success",
            ),
        ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# --------------------------------------------------
# PAGING NAVIGATION
# --------------------------------------------------

def build_paging_navigation():

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    for number, label in (
        (1, "Map a Page"),
        (2, "Unmap a Page"),
        (3, "Show Page Table"),
        (4, "Translate Logical Address"),
        (0, "Back to Main Menu"),
    ):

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
