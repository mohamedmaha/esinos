
from esinos.memory.allocation.manager import MemoryManager


def render_memory_map(manager: MemoryManager) -> str:
    """
    Render a readable physical memory map.

    Address intervals use [start, end).
    The function never modifies memory.
    """

    # Step 1: Validate input
    if not isinstance(manager, MemoryManager):
        raise TypeError(
            "manager must be a MemoryManager"
        )

    # Step 2: Prepare memory block rows
    rows = []

    for block in manager.blocks:
        rows.append(
            (
                f"[{block.start}, {block.end})",
                "FREE" if block.is_free else block.pid,
                str(block.size),
                "FREE" if block.is_free else "USED",
            )
        )

    # Step 3: Calculate column widths
    headers = (
        "ADDRESS RANGE",
        "OWNER",
        "SIZE (B)",
        "STATUS",
    )

    widths = [
        max(
            len(headers[index]),
            *(len(row[index]) for row in rows),
        )
        for index in range(len(headers))
    ]

    def format_row(values):
        cells = []

        for index, value in enumerate(values):
            if index == 2:
                cells.append(
                    value.rjust(widths[index])
                )
            else:
                cells.append(
                    value.ljust(widths[index])
                )

        return " | ".join(cells)

    separator = "-+-".join(
        "-" * width for width in widths
    )

    # Step 4: Calculate memory utilization
    utilization = (
        manager.used_memory
        / manager.total_size
        * 100
    )

    # Step 5: Build the memory layout
    layout = " ".join(
        (
            f"[{'FREE' if block.is_free else block.pid}"
            f":{block.size}B]"
        )
        for block in manager.blocks
    )

    # Step 6: Generate the report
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

    for row in rows:
        lines.append(format_row(row))

    lines.extend([
        separator,
        "",
        "MEMORY STATISTICS",
        f"Used Memory: {manager.used_memory} B",
        f"Free Memory: {manager.free_memory} B",
        (
            "Largest Free Block: "
            f"{manager.largest_free_block} B"
        ),
        (
            "External Fragmentation: "
            f"{manager.external_fragmentation} B"
        ),
        f"Memory Utilization: {utilization:.2f}%",
        "",
        "Address ranges: [start, end), end excluded",
    ])

    return "\n".join(lines)



FREE_COLOR = "#374151"
FREE_TEXT = "#E2E8F0"
ALLOCATED_TEXT = "#0B111B"


def memory_boundaries(manager, width):
    """Map physical addresses to terminal columns."""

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


def memory_palette(manager):

    from esinos.ui.common.layout import process_palette

    return process_palette(
        sorted(
            block.pid
            for block in manager.blocks
            if not block.is_free
        )
    )


def memory_owner(block):

    if block.is_free:
        return "FREE"

    return "".join(
        char if char.isprintable() else "?"
        for char in block.pid
    )


# --------------------------------------------------
# PROPORTIONAL MEMORY BAR
# --------------------------------------------------

def build_memory_bar(manager, width, palette=None):
    """Render memory blocks on a shared address grid."""

    from rich.cells import cell_len
    from rich.style import Style
    from rich.text import Text

    if palette is None:
        palette = memory_palette(manager)

    boundaries = memory_boundaries(manager, width)

    bar = Text(no_wrap=True, overflow="crop")
    bar.append("│", style="muted")

    for index, block in enumerate(manager.blocks):

        length = boundaries[index + 1] - boundaries[index]

        if length <= 0:
            continue

        interior = length - 1

        color = (
            FREE_COLOR
            if block.is_free
            else palette[block.pid]
        )

        style = Style(
            color=(
                FREE_TEXT
                if block.is_free
                else ALLOCATED_TEXT
            ),
            bgcolor=color,
            bold=True,
        )

        owner = memory_owner(block)

        detailed = f"{owner} {block.size}B"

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


# --------------------------------------------------
# PHYSICAL ADDRESS AXIS
# --------------------------------------------------

def build_address_axis(manager, width):

    from rich.text import Text

    boundaries = memory_boundaries(manager, width)

    axis = [" "] * (width + 1)

    final = str(manager.total_size)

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


# --------------------------------------------------
# COMPLETE PHYSICAL MEMORY DASHBOARD
# --------------------------------------------------

def build_visual_memory_map(
    manager,
    *,
    width=100,
    palette=None,
):
    """Render memory without modifying its state."""

    from rich import box
    from rich.console import Group
    from rich.constrain import Constrain
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    from esinos.ui.common.layout import metric_strip
    from esinos.ui.common.navigation import (
        breadcrumb,
        section_title,
    )

    from esinos.ui.common.messages import status_message

    if not isinstance(manager, MemoryManager):
        raise TypeError("Invalid memory manager.")

    width = min(width, 112)

    if palette is None:
        palette = memory_palette(manager)

    utilization = (
        manager.used_memory
        / manager.total_size
        * 100
    )

    header = Group(
        breadcrumb("Memory Management", "Allocation"),
        Text(""),
        Text("Physical Memory Monitor", style="memory"),
        Text(
            "Contiguous allocation / First Fit / Best Fit / Worst Fit",
            style="muted",
        ),
    )

    # ----------------------------------------------
    # MEMORY METRICS
    # ----------------------------------------------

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

    # ----------------------------------------------
    # PROPORTIONAL MEMORY LAYOUT
    # ----------------------------------------------

    chart_width = min(100, width - 5)

    boundaries = memory_boundaries(manager, chart_width)

    hidden = sum(
        end - start <= 1
        for start, end in zip(
            boundaries, boundaries[1:]
        )
    )

    legend = Text()

    active_pids = [
        block.pid
        for block in manager.blocks
        if not block.is_free
    ]

    for pid in active_pids:

        block = next(
            b for b in manager.blocks if b.pid == pid
        )

        legend.append("■ ", style=palette[pid])

        legend.append(
            memory_owner(block),
            style=palette[pid],
        )

        legend.append("   ")

    if manager.free_memory:
        legend.append("■ ", style=FREE_COLOR)
        legend.append("FREE", style="muted")

    chart_content = [
        build_memory_bar(manager, chart_width, palette),
        build_address_axis(manager, chart_width),
        Text(""),
        legend,
    ]

    if hidden:

        chart_content.append(
            Text(
                f"{hidden} small block(s) below chart resolution. "
                "See exact block inventory.",
                style="warning",
            )
        )

    memory_layout = Panel(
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

    # ----------------------------------------------
    # EXACT MEMORY BLOCK INVENTORY
    # ----------------------------------------------

    blocks = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for label in (
        "#", "Start", "End*", "Size (B)", "Owner", "Status"
    ):
        blocks.add_column(
            label,
            justify="center",
            overflow="fold",
        )

    for index, block in enumerate(manager.blocks, 1):

        blocks.add_row(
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
                style=(
                    "success" if block.is_free else "memory"
                ),
            ),
        )

    # ----------------------------------------------
    # FRAGMENTATION ANALYSIS
    # ----------------------------------------------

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

    if manager.free_memory == 0:

        state = status_message(
            "Memory fully allocated.",
            level="warning",
        )

    elif manager.external_fragmentation > 0:

        state = status_message(
            "Free memory is split across multiple regions.",
            level="warning",
        )

    else:

        state = status_message(
            "Free memory is contiguous.",
            level="success",
        )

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
