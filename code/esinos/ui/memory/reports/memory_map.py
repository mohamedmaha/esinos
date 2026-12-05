
"""Physical memory visualization and reporting for ESINOS.

This module provides plain-text and Rich-based representations
of contiguous physical memory.

Reports include:

    - Exact memory block inventories.
    - Proportional physical memory layouts.
    - Process ownership and allocation status.
    - Memory utilization statistics.
    - External fragmentation analysis.

Address ranges follow the half-open interval convention
[start, end), where the end address is excluded.

All reporting operations are read-only and never modify
the memory manager or its allocations.
"""

from collections.abc import Mapping, Sequence

from rich import box
from rich.cells import cell_len
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text

from esinos.memory.allocation.block import MemoryBlock
from esinos.memory.allocation.manager import MemoryManager
from esinos.ui.common.layout import metric_strip, process_palette
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title


# ============================================================
# VISUAL CONFIGURATION
# ============================================================


MAX_RENDER_WIDTH = 112
MAX_CHART_WIDTH = 100

FREE_COLOR = "#374151"
FREE_TEXT = "#E2E8F0"
ALLOCATED_TEXT = "#0B111B"


# ============================================================
# SHARED REPORT UTILITIES
# ============================================================


def _memory_utilization(manager: MemoryManager) -> float:
    """Return the percentage of allocated physical memory."""
    return manager.used_memory / manager.total_size * 100


# ============================================================
# PLAIN-TEXT MEMORY REPORT
# ============================================================


def render_memory_map(manager: MemoryManager) -> str:
    """Render the complete physical memory state as plain text.

    The report contains a symbolic memory layout, an exact
    block inventory, and aggregate allocation statistics.

    The symbolic layout is not proportional to block sizes.

    Raises:
        TypeError: If manager is not a MemoryManager instance.
    """
    if not isinstance(manager, MemoryManager):
        raise TypeError("manager must be a MemoryManager")

    rows = [
        (
            f"[{block.start}, {block.end})",
            "FREE" if block.is_free else block.pid,
            str(block.size),
            "FREE" if block.is_free else "USED",
        )
        for block in manager.blocks
    ]

    headers = (
        "ADDRESS RANGE",
        "OWNER",
        "SIZE (B)",
        "STATUS",
    )

    # Determine column widths from both headers and block values.
    widths = [
        max(
            len(headers[index]),
            *(len(row[index]) for row in rows),
        )
        for index in range(len(headers))
    ]

    def format_row(values: Sequence[str]) -> str:
        """Align numeric values and textual columns."""
        return " | ".join(
            value.rjust(widths[index])
            if index == 2
            else value.ljust(widths[index])
            for index, value in enumerate(values)
        )

    separator = "-+-".join("-" * width for width in widths)

    utilization = _memory_utilization(manager)

    # Keep the plain-text layout independent of terminal width.
    layout = " ".join(
        f"[{'FREE' if block.is_free else block.pid}:{block.size}B]"
        for block in manager.blocks
    )

    lines = [
        "ESINOS | PHYSICAL MEMORY MAP",
        "=" * len(separator),
        f"Total Memory: {manager.total_size} B",
        "",
        "MEMORY LAYOUT (not to scale)",
        layout,
        "",
        "MEMORY BLOCKS",
        format_row(headers),
        separator,
    ]

    lines.extend(format_row(row) for row in rows)

    lines.extend(
        [
            separator,
            "",
            "MEMORY STATISTICS",
            f"Used Memory: {manager.used_memory} B",
            f"Free Memory: {manager.free_memory} B",
            f"Largest Free Block: {manager.largest_free_block} B",
            f"External Fragmentation: {manager.external_fragmentation} B",
            f"Memory Utilization: {utilization:.2f}%",
            "",
            "Address ranges: [start, end), end excluded",
        ]
    )

    return "\n".join(lines)


# ============================================================
# PHYSICAL ADDRESS SCALING
# ============================================================


def memory_boundaries(
    manager: MemoryManager,
    width: int,
) -> list[int]:
    """Map physical memory addresses to terminal column positions.

    Boundaries are calculated on a shared proportional grid
    using integer arithmetic and nearest-integer rounding.

    The first boundary represents address zero, while the
    final boundary represents the total memory capacity.
    """
    if not isinstance(manager, MemoryManager):
        raise TypeError("Invalid memory manager.")

    if width < 1:
        raise ValueError("Width must be positive.")

    total = manager.total_size

    addresses = [
        block.start for block in manager.blocks
    ] + [total]

    return [
        (2 * address * width + total) // (2 * total)
        for address in addresses
    ]


# ============================================================
# PROCESS OWNERSHIP AND COLORS
# ============================================================


def memory_palette(manager: MemoryManager) -> dict[str, str]:
    """Build a deterministic color palette for allocated processes.

    Process identifiers are sorted so that the default palette
    does not depend on their physical memory positions.

    A session-specific palette may instead be supplied by
    the interactive memory menu to preserve historical colors.
    """
    return process_palette(
        sorted(
            block.pid
            for block in manager.blocks
            if not block.is_free
        )
    )


def memory_owner(block: MemoryBlock) -> str:
    """Return a display-safe owner label for a memory block.

    Free blocks use the FREE label. Non-printable characters
    in process identifiers are replaced with question marks.

    The actual process identifier remains unchanged.
    """
    if block.is_free:
        return "FREE"

    return "".join(
        char if char.isprintable() else "?"
        for char in block.pid
    )


# ============================================================
# PROPORTIONAL MEMORY BAR
# ============================================================


def build_memory_bar(
    manager: MemoryManager,
    width: int,
    palette: Mapping[str, str] | None = None,
) -> Text:
    """Render physical memory blocks on a proportional address grid.

    Each visible segment uses its assigned process color or
    the neutral free-memory color.

    Labels adapt to the available terminal cell width.
    Blocks below chart resolution remain available in the
    exact memory block inventory.
    """
    if palette is None:
        palette = memory_palette(manager)

    boundaries = memory_boundaries(manager, width)

    bar = Text(no_wrap=True, overflow="crop")
    bar.append("│", style="muted")

    for index, block in enumerate(manager.blocks):
        length = boundaries[index + 1] - boundaries[index]

        # A block may occupy no cells at the current resolution.
        if length <= 0:
            continue

        # Reserve one cell for the segment's right boundary.
        interior = length - 1

        color = (
            FREE_COLOR
            if block.is_free
            else palette[block.pid]
        )

        style = Style(
            color=FREE_TEXT if block.is_free else ALLOCATED_TEXT,
            bgcolor=color,
            bold=True,
        )

        owner = memory_owner(block)
        detailed = f"{owner} {block.size}B"

        # Prefer complete labels, then owner labels, then no text.
        # cell_len() measures terminal cells rather than characters.
        if cell_len(detailed) <= interior:
            label = detailed

        elif cell_len(owner) <= interior:
            label = owner

        else:
            label = ""

        available = interior - cell_len(label)

        left = available // 2
        right = available - left

        bar.append(
            " " * left + label + " " * right,
            style=style,
        )

        bar.append("│", style="muted")

    return bar


# ============================================================
# PHYSICAL ADDRESS AXIS
# ============================================================


def build_address_axis(
    manager: MemoryManager,
    width: int,
) -> Text:
    """Build an address axis aligned with the proportional memory bar.

    The start and end addresses are prioritized. Intermediate
    boundary labels are displayed only when enough space is
    available to avoid overlapping existing labels.
    """
    boundaries = memory_boundaries(manager, width)

    axis = [" "] * (width + 1)

    final = str(manager.total_size)

    # Use a compact representation if both endpoints cannot fit.
    if len(final) + 2 > len(axis):
        return Text(f"0 - {final}", style="muted")

    axis[0] = "0"

    final_start = len(axis) - len(final)
    axis[final_start:] = list(final)

    next_free = 2

    for index, block in enumerate(manager.blocks[1:], 1):
        label = str(block.start)

        position = boundaries[index]

        start = position - len(label) // 2
        end = start + len(label)

        # Omit labels that overlap another boundary or endpoint.
        if start < next_free or end >= final_start:
            continue

        axis[start:end] = list(label)

        next_free = end + 1

    return Text(
        "".join(axis),
        style="muted",
        no_wrap=True,
        overflow="crop",
    )


# ============================================================
# MEMORY COLOR LEGEND
# ============================================================


def _build_memory_legend(
    manager: MemoryManager,
    palette: Mapping[str, str],
) -> Text:
    """Build the legend for allocated processes and free memory."""
    legend = Text()

    # Iterate directly over allocated blocks instead of searching
    # the memory block collection again for each process.
    for block in manager.blocks:
        if block.is_free:
            continue

        color = palette[block.pid]

        legend.append("■ ", style=color)
        legend.append(memory_owner(block), style=color)
        legend.append("   ")

    if manager.free_memory:
        legend.append("■ ", style=FREE_COLOR)
        legend.append("FREE", style="muted")

    return legend


# ============================================================
# PROPORTIONAL MEMORY LAYOUT PANEL
# ============================================================


def _build_memory_layout(
    manager: MemoryManager,
    width: int,
    palette: Mapping[str, str],
) -> Panel:
    """Build the proportional memory chart and its address axis."""
    chart_width = min(MAX_CHART_WIDTH, width - 5)

    boundaries = memory_boundaries(manager, chart_width)

    # A segment of one cell contains only its boundary separator.
    hidden = sum(
        end - start <= 1
        for start, end in zip(
            boundaries,
            boundaries[1:],
        )
    )

    chart_content = [
        build_memory_bar(manager, chart_width, palette),
        build_address_axis(manager, chart_width),
        Text(""),
        _build_memory_legend(manager, palette),
    ]

    # The exact inventory still exposes all blocks, even when
    # some are too small to display in the proportional chart.
    if hidden:
        chart_content.append(
            Text(
                f"{hidden} small block(s) below chart resolution. "
                "See exact block inventory.",
                style="warning",
            )
        )

    return Panel(
        Group(*chart_content),
        title=Text(
            "01 / PHYSICAL MEMORY LAYOUT",
            style="memory",
        ),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(1, 1),
    )


# ============================================================
# EXACT MEMORY BLOCK INVENTORY
# ============================================================


def _build_block_inventory(
    manager: MemoryManager,
    palette: Mapping[str, str],
) -> Table:
    """Build the complete inventory of physical memory blocks.

    Unlike the proportional chart, this table preserves every
    block regardless of its size or the terminal resolution.
    """
    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for label in (
        "#",
        "Start",
        "End*",
        "Size (B)",
        "Owner",
        "Status",
    ):
        table.add_column(
            label,
            justify="center",
            overflow="fold",
        )

    for index, block in enumerate(manager.blocks, 1):
        table.add_row(
            Text(f"{index:02}", style="muted"),
            Text(str(block.start)),
            Text(str(block.end)),
            Text(str(block.size)),
            Text(
                memory_owner(block),
                style=(
                    "muted"
                    if block.is_free
                    else palette[block.pid]
                ),
            ),
            Text(
                "FREE" if block.is_free else "USED",
                style="success" if block.is_free else "memory",
            ),
        )

    return table


# ============================================================
# FRAGMENTATION ANALYSIS
# ============================================================


def _fragmentation_status(manager: MemoryManager) -> Text:
    """Describe the current availability of contiguous memory."""
    if manager.free_memory == 0:
        return status_message(
            "Memory fully allocated.",
            level="warning",
        )

    if manager.external_fragmentation > 0:
        return status_message(
            "Free memory is split across multiple regions.",
            level="warning",
        )

    return status_message(
        "Free memory is contiguous.",
        level="success",
    )


# ============================================================
# COMPLETE PHYSICAL MEMORY DASHBOARD
# ============================================================


def build_visual_memory_map(
    manager: MemoryManager,
    *,
    width: int = 100,
    palette: Mapping[str, str] | None = None,
) -> Constrain:
    """Build the responsive physical memory dashboard.

    The dashboard combines memory metrics, a proportional
    allocation chart, the complete block inventory, and
    external fragmentation analysis.

    An optional process palette allows the interactive menu
    to preserve color assignments across successive reports.

    The rendering width is capped to maintain readability
    on wide terminals.

    Raises:
        TypeError: If manager is not a MemoryManager instance.
    """
    if not isinstance(manager, MemoryManager):
        raise TypeError("Invalid memory manager.")

    width = min(width, MAX_RENDER_WIDTH)

    if palette is None:
        palette = memory_palette(manager)

    utilization = _memory_utilization(manager)

    header = Group(
        breadcrumb("Memory Management", "Allocation"),
        Text(""),
        Text("Physical Memory Monitor", style="memory"),
        Text(
            "Contiguous allocation / First Fit / Best Fit / Worst Fit",
            style="muted",
        ),
    )

    metrics = metric_strip(
        [
            ("Total Capacity", f"{manager.total_size} B"),
            ("Allocated Memory", f"{manager.used_memory} B"),
            ("Available Memory", f"{manager.free_memory} B"),
            ("Memory Utilization", f"{utilization:.2f}%"),
        ],
        width=width,
        accent="memory",
    )

    memory_layout = _build_memory_layout(
        manager,
        width,
        palette,
    )

    blocks = _build_block_inventory(manager, palette)

    fragmentation = metric_strip(
        [
            (
                "Largest Free Block",
                f"{manager.largest_free_block} B",
            ),
            (
                "External Fragmentation",
                f"{manager.external_fragmentation} B",
            ),
        ],
        width=width,
        accent="memory",
    )

    state = _fragmentation_status(manager)

    explanation = Text(
        "Maximum contiguous allocation: "
        f"{manager.largest_free_block} B.",
        style="muted",
    )

    return Constrain(
        Group(
            header,
            Text(""),
            metrics,
            Text(""),
            memory_layout,
            Text(""),
            section_title(
                "02 / MEMORY BLOCK INVENTORY",
                style="memory",
            ),
            blocks,
            Text(
                "Address ranges: [start, end), end excluded",
                style="muted",
            ),
            Text(""),
            section_title(
                "03 / FRAGMENTATION ANALYSIS",
                style="memory",
            ),
            fragmentation,
            Text(""),
            state,
            explanation,
        ),
        width=width,
    )
