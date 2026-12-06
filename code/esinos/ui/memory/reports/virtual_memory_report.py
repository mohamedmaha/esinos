
"""Virtual memory visualization and reporting for ESINOS.

This module provides plain-text and Rich-based reports for
demand paging simulations using FIFO, LRU, and Optimal
page replacement strategies.

Reports include address translation traces, physical frame
evolution, demand paging pipelines, final memory states,
performance statistics, and strategy comparisons.

All reporting operations are read-only and use previously
recorded simulation results without rerunning the simulation.
"""

from collections.abc import Iterable, Sequence

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.virtual.virtual_memory import MemoryAccessResult
from esinos.memory.virtual.virtual_memory_simulation import (
    VirtualMemorySimulation,
)
from esinos.ui.common.layout import (
    metric_strip,
    process_palette,
    ratio_bar,
)
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.memory.reports.paging_report import build_slot_grid


# ============================================================
# VISUAL CONFIGURATION
# ============================================================


MAX_RENDER_WIDTH = 112
WIDE_TRACE_THRESHOLD = 90
MAX_FRAME_GRID_SIZE = 24

MAX_ACCESS_BAR_WIDTH = 72
MAX_COMPARISON_BAR_WIDTH = 60

VM_ALGORITHM_COLORS = (
    "#60A5FA",
    "#C084FC",
    "#2DD4BF",
)


# ============================================================
# SHARED REPORT UTILITIES
# ============================================================


def _vm_page(page: int | None) -> str:
    """Format a page number or an empty frame."""
    return "-" if page is None else str(page)


def _frame_usage(
    result: VirtualMemorySimulation,
) -> tuple[int, float]:
    """Return the occupied frame count and utilization percentage."""
    occupied = sum(
        page is not None
        for page in result.frames
    )

    utilization = occupied / result.frame_count * 100

    return occupied, utilization


def _format_table(
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
) -> list[str]:
    """Format a plain-text table using automatic column widths.

    All row values are converted to strings before calculating
    column widths. Strict pairing prevents inconsistent rows
    from being silently truncated.
    """
    formatted_rows = [
        tuple(str(value) for value in row)
        for row in rows
    ]

    widths = [
        max(
            [len(header)]
            + [
                len(row[index])
                for row in formatted_rows
            ]
        )
        for index, header in enumerate(headers)
    ]

    def format_row(row: Sequence[str]) -> str:
        """Align each value with its corresponding column."""
        return " | ".join(
            value.ljust(width)
            for value, width in zip(
                row,
                widths,
                strict=True,
            )
        )

    separator = "-+-".join(
        "-" * width
        for width in widths
    )

    return [
        format_row(headers),
        separator,
        *(format_row(row) for row in formatted_rows),
    ]


# ============================================================
# PLAIN-TEXT VIRTUAL MEMORY REPORT
# ============================================================


def render_virtual_memory_report(
    result: VirtualMemorySimulation,
) -> str:
    """Render the complete virtual memory simulation as plain text.

    The report contains memory configuration, access history,
    final page mappings, physical memory, and performance metrics.

    Raises:
        TypeError: If result is not a VirtualMemorySimulation.
    """
    if not isinstance(result, VirtualMemorySimulation):
        raise TypeError(
            "result must be a VirtualMemorySimulation"
        )

    # Memory configuration.
    lines = [
        "ESINOS | VIRTUAL MEMORY REPORT",
        "=" * 72,
        "",
        "MEMORY CONFIGURATION",
        f"Strategy: {result.strategy}",
        f"Page Size: {result.page_size} B",
        f"Logical Pages: {result.page_count}",
        f"Physical Frames: {result.frame_count}",
        f"Virtual Memory: {result.logical_memory_size} B",
        f"Physical Memory: {result.physical_memory_size} B",
        "",
        "MEMORY ACCESS TIMELINE",
    ]

    # Complete address translation and access history.
    headers = (
        "Access",
        "Logical",
        "Page",
        "Offset",
        "Frame",
        "Physical",
        "Status",
        "Victim",
        "Frames",
    )

    rows = []

    for access in result.accesses:
        translation = access.translation

        status = "HIT" if access.hit else "FAULT"
        victim = _vm_page(access.evicted_page)

        frames = "[" + ", ".join(
            _vm_page(page)
            for page in access.frames
        ) + "]"

        rows.append(
            (
                access.access_number,
                translation.logical_address,
                translation.page_number,
                translation.offset,
                translation.frame_number,
                translation.physical_address,
                status,
                victim,
                frames,
            )
        )

    lines.extend(_format_table(headers, rows))

    if not rows:
        lines.append("No memory accesses.")

    # Final page table.
    lines.extend(["", "FINAL PAGE TABLE"])

    page_rows = [
        (
            entry.page_number,
            "-" if entry.frame_number is None else entry.frame_number,
            "PRESENT" if entry.present else "ABSENT",
        )
        for entry in result.page_table_entries
    ]

    lines.extend(
        _format_table(
            ("Page", "Frame", "Status"),
            page_rows,
        )
    )

    # Final physical memory using half-open address intervals.
    lines.extend(["", "FINAL PHYSICAL MEMORY"])

    for frame_number, page in enumerate(result.frames):
        start = frame_number * result.page_size
        end = start + result.page_size

        owner = (
            "FREE"
            if page is None
            else f"Page {page}"
        )

        lines.append(
            f"Frame {frame_number}: "
            f"[{start}, {end}) | {owner}"
        )

    occupied, utilization = _frame_usage(result)

    # Aggregate statistics obtained from the simulation result.
    lines.extend(
        [
            "",
            "MEMORY STATISTICS",
            f"Total Accesses: {result.total_accesses}",
            f"Page Hits: {result.page_hits}",
            f"Page Faults: {result.page_faults}",
            f"Replacements: {result.replacements}",
            f"Hit Rate: {result.hit_rate:.2f}%",
            f"Fault Rate: {result.fault_rate:.2f}%",
            f"Occupied Frames: {occupied}",
            f"Free Frames: {result.frame_count - occupied}",
            f"Memory Utilization: {utilization:.2f}%",
            "",
            "Address ranges: [start, end), end excluded",
        ]
    )

    return "\n".join(lines)


# ============================================================
# SHARED VISUAL COMPONENTS
# ============================================================


def _vm_header(
    title: str,
    subtitle: str,
    context: str,
) -> Group:
    """Build the shared virtual memory report header."""
    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _vm_table(*headers: str) -> Table:
    """Create a table with centered, foldable columns."""
    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for header in headers:
        table.add_column(
            header,
            justify="center",
            overflow="fold",
        )

    return table


def _vm_outcome(
    access: MemoryAccessResult,
    *,
    compact: bool = False,
) -> Text:
    """Return a styled page hit or page fault indicator."""
    if access.hit:
        return Text(
            "H" if compact else "HIT",
            style="success",
        )

    return Text(
        "F" if compact else "FAULT",
        style="error",
    )


def _vm_palette(
    result: VirtualMemorySimulation,
) -> dict[str, str]:
    """Assign consistent colors to the complete logical page space."""
    return process_palette(
        [f"P{page}" for page in range(result.page_count)]
    )


# ============================================================
# MEMORY ACCESS SEQUENCE
# ============================================================


def build_access_sequence(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Table | Text:
    """Visualize logical addresses and their access outcomes."""
    if not result.accesses:
        return Text(
            "No memory accesses.",
            style="muted",
        )

    slots = [
        (
            f"Access {access.access_number:02}",
            (
                f"{access.translation.logical_address}\n"
                + ("HIT" if access.hit else "FAULT")
            ),
            "success" if access.hit else "error",
        )
        for access in result.accesses
    ]

    return build_slot_grid(
        slots,
        width=width,
    )


# ============================================================
# ADDRESS TRANSLATION TRACE
# ============================================================


def build_translation_trace(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Group:
    """Build an adaptive logical-to-physical translation trace.

    Wide terminals display a complete horizontal table.
    Narrower terminals use multiline translation details.
    """
    if width >= WIDE_TRACE_THRESHOLD:
        trace = _vm_table(
            "#",
            "Logical",
            "Page",
            "Offset",
            "Frame",
            "Physical",
            "Status",
        )

        for access in result.accesses:
            translation = access.translation

            trace.add_row(
                Text(str(access.access_number)),
                Text(str(translation.logical_address)),
                Text(str(translation.page_number)),
                Text(str(translation.offset)),
                Text(str(translation.frame_number)),
                Text(
                    str(translation.physical_address),
                    style="memory",
                ),
                _vm_outcome(access),
            )

    else:
        trace = _vm_table(
            "Access",
            "Translation details",
        )

        for access in result.accesses:
            translation = access.translation

            details = Text(
                f"LA {translation.logical_address}\n"
                f"Page {translation.page_number} / "
                f"Offset {translation.offset}\n"
                f"Frame {translation.frame_number} / "
                f"PA {translation.physical_address}\n"
            )

            details.append(_vm_outcome(access))

            trace.add_row(
                Text(str(access.access_number)),
                details,
            )

    return Group(
        trace,
        Text(
            "LA = Logical address / PA = Physical address",
            style="muted",
        ),
    )


# ============================================================
# EXACT FRAME EVOLUTION
# ============================================================


def build_frame_evolution(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Group:
    """Display the physical frame snapshot after every access.

    Frames remain in physical frame-index order. Page colors
    remain consistent throughout the execution trace.

    The width parameter is retained for compatibility.
    Rich determines the actual table width during rendering.
    """
    trace = _vm_table(
        "#",
        "Status",
        "Victim",
    )

    trace.add_column(
        "Frames after access",
        ratio=1,
        justify="center",
        overflow="fold",
    )

    palette = _vm_palette(result)

    for access in result.accesses:
        snapshot = Text("[")

        for frame, page in enumerate(access.frames):
            if frame:
                snapshot.append(", ", style="muted")

            color = (
                "muted"
                if page is None
                else palette[f"P{page}"]
            )

            snapshot.append(
                _vm_page(page),
                style=color,
            )

        snapshot.append("]")

        trace.add_row(
            Text(str(access.access_number)),
            _vm_outcome(access, compact=True),
            Text(
                _vm_page(access.evicted_page),
                style=(
                    "warning"
                    if access.evicted_page is not None
                    else "muted"
                ),
            ),
            snapshot,
        )

    return Group(
        trace,
        Text(
            "Frame snapshots are listed in frame-index order.",
            style="muted",
        ),
        Text(
            "H = HIT / F = FAULT / - = empty or no eviction",
            style="muted",
        ),
    )


# ============================================================
# DEMAND PAGING PIPELINE COMPONENTS
# ============================================================


def _pipeline_step(
    title: str,
    value: str,
    detail: str = "",
    accent: str = "memory",
) -> Panel:
    """Build a single stage of the demand paging pipeline."""
    return Panel(
        Group(
            Text(
                value,
                style=accent,
                justify="center",
            ),
            Text(
                detail,
                style="muted",
                justify="center",
            ),
        ),
        title=Text(title, style=accent),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _pipeline_arrow() -> Text:
    """Build a centered connector between pipeline stages."""
    return Text(
        "↓",
        style="muted",
        justify="center",
    )


# ============================================================
# DEMAND PAGING PIPELINE
# ============================================================


def build_access_pipeline(
    access: MemoryAccessResult,
    page_size: int,
    *,
    width: int = 100,
) -> Constrain:
    """Visualize the complete processing of one memory access.

    The pipeline distinguishes three possible paths:

        - Page hit.
        - Page fault with a free physical frame.
        - Page fault requiring page replacement.

    All displayed events come from the recorded access result.

    Raises:
        TypeError: If access is not a MemoryAccessResult.
        ValueError: If page_size is not a positive integer.
    """
    if not isinstance(access, MemoryAccessResult):
        raise TypeError("Invalid memory access result.")

    if type(page_size) is not int or page_size <= 0:
        raise ValueError("Invalid page size.")

    translation = access.translation

    elements: list[RenderableType] = [
        Text(
            f"Detailed example: Access {access.access_number:02}",
            style="memory",
        ),
        Text(""),
        _pipeline_step(
            "01 / CPU REQUEST",
            str(translation.logical_address),
            (
                f"Page {translation.page_number} "
                f"/ Offset {translation.offset}"
            ),
        ),
        _pipeline_arrow(),
    ]

    if access.hit:
        # Resident pages can be translated without replacement.
        elements.append(
            _pipeline_step(
                "02 / PAGE TABLE LOOKUP",
                "PAGE HIT",
                (
                    f"Page {translation.page_number} is present "
                    f"in Frame {translation.frame_number}."
                ),
                accent="success",
            )
        )

    else:
        # A page fault requires loading the missing page.
        elements.extend(
            [
                _pipeline_step(
                    "02 / PAGE TABLE LOOKUP",
                    "PAGE FAULT",
                    f"Page {translation.page_number} was absent.",
                    accent="error",
                ),
                _pipeline_arrow(),
            ]
        )

        if access.evicted_page is not None:
            # A full physical memory requires replacing a page.
            elements.extend(
                [
                    _pipeline_step(
                        "03 / PAGE REPLACEMENT",
                        f"Evict Page {access.evicted_page}",
                        f"Reuse Frame {translation.frame_number}.",
                        accent="warning",
                    ),
                    _pipeline_arrow(),
                ]
            )

        else:
            # No eviction is required when a free frame exists.
            elements.extend(
                [
                    _pipeline_step(
                        "03 / FRAME ALLOCATION",
                        f"Free Frame {translation.frame_number}",
                        "No eviction required.",
                        accent="success",
                    ),
                    _pipeline_arrow(),
                ]
            )

        elements.append(
            _pipeline_step(
                "04 / DEMAND PAGING",
                f"Load Page {translation.page_number}",
                (
                    f"Update mapping: Page {translation.page_number} "
                    f"-> Frame {translation.frame_number}"
                ),
            )
        )

    elements.extend(
        [
            _pipeline_arrow(),
            _pipeline_step(
                "PHYSICAL ADDRESS",
                str(translation.physical_address),
                (
                    f"{translation.frame_number} * {page_size} "
                    f"+ {translation.offset} "
                    f"= {translation.physical_address}"
                ),
                accent="success",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=min(width, MAX_RENDER_WIDTH),
    )


# ============================================================
# FINAL PAGE TABLE
# ============================================================


def build_final_page_table(
    result: VirtualMemorySimulation,
) -> Table:
    """Display the final logical page mappings and presence bits."""
    palette = _vm_palette(result)

    table = _vm_table(
        "Page",
        "Frame",
        "Present bit",
        "Status",
    )

    for entry in result.page_table_entries:
        table.add_row(
            Text(
                f"P{entry.page_number}",
                style=(
                    palette[f"P{entry.page_number}"]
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
                    "success"
                    if entry.present
                    else "muted"
                ),
            ),
        )

    return table


# ============================================================
# FINAL PHYSICAL MEMORY
# ============================================================


def build_final_physical_memory(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Group:
    """Display the final physical memory layout and utilization.

    Small configurations include a visual frame grid.
    The exact frame inventory is always displayed.
    """
    palette = _vm_palette(result)

    slots = []

    inventory = _vm_table(
        "Frame",
        "Start",
        "End*",
        "Owner",
    )

    for frame, page in enumerate(result.frames):
        start = frame * result.page_size
        end = start + result.page_size

        owner = (
            "FREE"
            if page is None
            else f"P{page}"
        )

        color = (
            "muted"
            if page is None
            else palette[owner]
        )

        slots.append(
            (
                f"F{frame}",
                owner,
                color,
            )
        )

        inventory.add_row(
            Text(f"F{frame}"),
            Text(str(start)),
            Text(str(end)),
            Text(owner, style=color),
        )

    occupied, utilization = _frame_usage(result)

    elements: list[RenderableType] = []

    if result.frame_count <= MAX_FRAME_GRID_SIZE:
        elements.extend(
            [
                build_slot_grid(slots, width=width),
                Text(""),
            ]
        )

    elements.extend(
        [
            inventory,
            Text(
                "Address ranges: [start, end), end excluded.",
                style="muted",
            ),
            Text(""),
            Text(
                f"Occupied frames: {occupied} / {result.frame_count}",
                style="memory",
            ),
            ratio_bar(
                occupied,
                result.frame_count,
                width=min(60, width - 12),
                style="memory",
            ),
            Text(
                f"Memory utilization: {utilization:.2f}%",
                style="memory",
            ),
        ]
    )

    return Group(*elements)


# ============================================================
# ACCESS PERFORMANCE
# ============================================================


def build_vm_performance(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Group:
    """Visualize page hits, page faults, and replacement statistics."""
    total = result.total_accesses

    details = Text()

    details.append(
        f"HITS {result.page_hits} ({result.hit_rate:.2f}%)",
        style="success",
    )

    details.append("  |  ", style="muted")

    details.append(
        f"FAULTS {result.page_faults} ({result.fault_rate:.2f}%)",
        style="error",
    )

    if not total:
        return Group(
            Text("No memory accesses.", style="muted"),
            details,
        )

    bar_width = min(
        MAX_ACCESS_BAR_WIDTH,
        max(8, width - 8),
    )

    # Preserve nearest-cell rounding using integer arithmetic.
    hits = (
        2 * result.page_hits * bar_width + total
    ) // (2 * total)

    bar = Text(no_wrap=True)

    bar.append(
        "█" * hits,
        style="success",
    )

    bar.append(
        "█" * (bar_width - hits),
        style="error",
    )

    return Group(
        bar,
        details,
        Text(
            f"Replacements: {result.replacements}",
            style="warning",
        ),
    )


# ============================================================
# REPRESENTATIVE ACCESS SELECTION
# ============================================================


def _select_pipeline_access(
    result: VirtualMemorySimulation,
) -> MemoryAccessResult | None:
    """Select the most informative access for the demand paging pipeline.

    Selection priority:

        1. First access involving a page eviction.
        2. First page fault without eviction.
        3. First recorded access.

    Return None when the simulation contains no accesses.
    """
    if not result.accesses:
        return None

    selected = next(
        (
            access
            for access in result.accesses
            if access.evicted_page is not None
        ),
        None,
    )

    if selected is not None:
        return selected

    return next(
        (
            access
            for access in result.accesses
            if not access.hit
        ),
        result.accesses[0],
    )


# ============================================================
# COMPLETE VIRTUAL MEMORY DASHBOARD
# ============================================================


def build_visual_virtual_memory(
    result: VirtualMemorySimulation,
    *,
    width: int = 100,
) -> Constrain:
    """Build the complete responsive virtual memory dashboard.

    The report combines the access sequence, translation trace,
    frame evolution, a representative demand paging pipeline,
    final page mappings, and performance statistics.
    """
    if not isinstance(result, VirtualMemorySimulation):
        raise TypeError("Invalid virtual memory simulation.")

    width = min(width, MAX_RENDER_WIDTH)

    configuration = metric_strip(
        [
            ("Virtual Memory", f"{result.logical_memory_size} B"),
            ("Physical Memory", f"{result.physical_memory_size} B"),
            ("Page Size", f"{result.page_size} B"),
            ("Physical Frames", result.frame_count),
        ],
        width=width,
        accent="memory",
    )

    statistics = metric_strip(
        [
            ("Memory Accesses", result.total_accesses),
            ("Page Faults", result.page_faults),
            ("Page Hits", result.page_hits),
            ("Replacements", result.replacements),
        ],
        width=width,
        accent="memory",
    )

    elements: list[RenderableType] = [
        _vm_header(
            f"{result.strategy} / Virtual Memory Simulator",
            (
                f"Demand Paging / {result.page_count} pages "
                f"/ {result.frame_count} frames"
            ),
            "Virtual Memory",
        ),
        Text(""),
        configuration,
        Text(""),
        statistics,
        Text(""),
        section_title(
            "01 / MEMORY ACCESS SEQUENCE",
            style="memory",
        ),
        build_access_sequence(result, width=width),
        Text(""),
        section_title(
            "02 / ADDRESS TRANSLATION TRACE",
            style="memory",
        ),
        build_translation_trace(result, width=width),
        Text(""),
        section_title(
            "03 / FRAME EVOLUTION",
            style="memory",
        ),
        build_frame_evolution(result, width=width),
        Text(""),
    ]

    # Select an existing access without rerunning the simulation.
    selected = _select_pipeline_access(result)

    if selected is not None:
        elements.extend(
            [
                section_title(
                    "04 / DEMAND PAGING PIPELINE",
                    style="memory",
                ),
                build_access_pipeline(
                    selected,
                    result.page_size,
                    width=width,
                ),
                Text(""),
            ]
        )

    elements.extend(
        [
            section_title(
                "05 / FINAL PAGE TABLE",
                style="memory",
            ),
            build_final_page_table(result),
            Text(""),
            section_title(
                "06 / FINAL PHYSICAL MEMORY",
                style="memory",
            ),
            build_final_physical_memory(
                result,
                width=width,
            ),
            Text(""),
            section_title(
                "07 / ACCESS PERFORMANCE",
                style="memory",
            ),
            build_vm_performance(result, width=width),
            Text(""),
            status_message(
                f"All {result.total_accesses} memory accesses completed.",
                level="success",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# STRATEGY COMPARISON VALIDATION
# ============================================================


def _workload(
    result: VirtualMemorySimulation,
) -> tuple[int, int, int, tuple[int, ...]]:
    """Return the configuration and ordered logical address sequence."""
    return (
        result.page_count,
        result.frame_count,
        result.page_size,
        tuple(
            access.translation.logical_address
            for access in result.accesses
        ),
    )


def _validate_comparison(
    results: tuple[VirtualMemorySimulation, ...],
) -> None:
    """Validate the requirements for a fair strategy comparison.

    Exactly three simulations must be provided, covering FIFO,
    LRU, and OPT on an identical memory workload.
    """
    if len(results) != 3:
        raise ValueError("Three simulations are required.")

    if not all(
        isinstance(result, VirtualMemorySimulation)
        for result in results
    ):
        raise TypeError("Invalid simulation result.")

    reference_workload = _workload(results[0])

    if any(
        _workload(result) != reference_workload
        for result in results[1:]
    ):
        raise ValueError(
            "Simulations must share the same workload."
        )

    if {result.strategy for result in results} != {
        "FIFO",
        "LRU",
        "OPT",
    }:
        raise ValueError("FIFO, LRU and OPT are required.")


# ============================================================
# STRATEGY PERFORMANCE MATRIX
# ============================================================


def _build_comparison_table(
    results: Sequence[VirtualMemorySimulation],
    minimum: int,
) -> Table:
    """Build the performance matrix for all three strategies.

    Strategies achieving the minimum fault count are highlighted.
    Replacement counts retain neutral styling.
    """
    table = _vm_table(
        "Metric",
        *[result.strategy for result in results],
    )

    metrics = (
        ("Page Faults", "page_faults"),
        ("Page Hits", "page_hits"),
        ("Replacements", "replacements"),
        ("Fault Rate", "fault_rate"),
        ("Hit Rate", "hit_rate"),
    )

    for label, attribute in metrics:
        row = [Text(label)]

        for result in results:
            value = getattr(result, attribute)

            display = (
                f"{value:.2f}%"
                if attribute.endswith("_rate")
                else str(value)
            )

            style = (
                "success"
                if result.page_faults == minimum
                and attribute != "replacements"
                else ""
            )

            row.append(
                Text(display, style=style)
            )

        table.add_row(*row)

    return table


# ============================================================
# COMMON-SCALE PAGE FAULT COMPARISON
# ============================================================


def _build_vm_fault_chart(
    results: Sequence[VirtualMemorySimulation],
    total: int,
    width: int,
) -> Table:
    """Build proportional page fault bars using a shared scale."""
    chart = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    chart.add_column(width=6)
    chart.add_column(ratio=1)
    chart.add_column(justify="right")

    bar_width = min(
        MAX_COMPARISON_BAR_WIDTH,
        width - 20,
    )

    for index, result in enumerate(results):
        color = VM_ALGORITHM_COLORS[index]

        filled = (
            (
                2 * result.page_faults * bar_width + total
            ) // (2 * total)
            if total
            else 0
        )

        bar = Text(no_wrap=True)

        bar.append(
            "█" * filled,
            style=color,
        )

        bar.append(
            "░" * (bar_width - filled),
            style="border",
        )

        if index:
            chart.add_row(
                Text(""),
                Text(""),
                Text(""),
            )

        chart.add_row(
            Text(result.strategy, style=color),
            bar,
            Text(str(result.page_faults)),
        )

    return chart


# ============================================================
# COMPLETE STRATEGY COMPARISON DASHBOARD
# ============================================================


def build_visual_vm_comparison(
    results: Iterable[VirtualMemorySimulation],
    *,
    width: int = 100,
) -> Constrain:
    """Compare FIFO, LRU, and OPT using the same memory workload.

    Results are normalized to FIFO, LRU, and OPT display order.
    All strategies tied for the minimum number of page faults
    are reported as the best strategies.

    Input simulation objects are never modified.
    """
    results = tuple(results)

    _validate_comparison(results)

    first = results[0]

    # Keep display order independent of the supplied result order.
    results = tuple(
        next(
            result
            for result in results
            if result.strategy == strategy
        )
        for strategy in ("FIFO", "LRU", "OPT")
    )

    width = min(width, MAX_RENDER_WIDTH)

    minimum = min(
        result.page_faults
        for result in results
    )

    best = " / ".join(
        result.strategy
        for result in results
        if result.page_faults == minimum
    )

    table = _build_comparison_table(
        results,
        minimum,
    )

    chart = _build_vm_fault_chart(
        results,
        first.total_accesses,
        width,
    )

    return Constrain(
        Group(
            _vm_header(
                "Virtual Memory Comparison",
                "Identical workload / FIFO, LRU and OPT",
                "Strategy Comparison",
            ),
            Text(""),
            metric_strip(
                [
                    ("Accesses", first.total_accesses),
                    ("Physical Frames", first.frame_count),
                    ("Minimum Faults", minimum),
                ],
                width=width,
                accent="memory",
            ),
            Text(""),
            section_title(
                "01 / PERFORMANCE MATRIX",
                style="memory",
            ),
            table,
            Text(""),
            section_title(
                "02 / PAGE FAULT COMPARISON",
                style="memory",
            ),
            chart,
            Text(
                "All bars use total accesses as their scale.",
                style="muted",
            ),
            Text(""),
            section_title(
                "03 / PERFORMANCE INSIGHTS",
                style="memory",
            ),
            Text(
                f"Best strategy: {best}",
                style="success",
            ),
            Text(
                f"Minimum page faults: {minimum}",
                style="success",
            ),
            Text(
                "OPT uses future knowledge of the workload.",
                style="muted",
            ),
            Text(
                "All simulations start with empty memory.",
                style="muted",
            ),
            Text(""),
            status_message(
                "Comparison completed successfully.",
                level="success",
            ),
        ),
        width=width,
    )


# ============================================================
# VIRTUAL MEMORY NAVIGATION
# ============================================================


def build_vm_navigation(
    page_count: int,
    frame_count: int,
    page_size: int,
    addresses: Sequence[int],
    *,
    width: int = 100,
) -> Constrain:
    """Build the virtual memory laboratory navigation dashboard."""
    width = min(width, MAX_RENDER_WIDTH)

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    operations = (
        (1, "FIFO Virtual Memory"),
        (2, "LRU Virtual Memory"),
        (3, "Optimal Virtual Memory"),
        (4, "Compare All Strategies"),
        (5, "Change Configuration"),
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

    return Constrain(
        Group(
            _vm_header(
                "Virtual Memory Laboratory",
                "Demand Paging / FIFO / LRU / OPT",
                "Virtual Memory",
            ),
            Text(""),
            metric_strip(
                [
                    ("Logical Pages", page_count),
                    ("Physical Frames", frame_count),
                    ("Page Size", f"{page_size} B"),
                    ("Accesses", len(addresses)),
                ],
                width=width,
                accent="memory",
            ),
            Text(""),
            Text(
                f"Virtual memory: {page_count * page_size} B"
                f"  |  Physical memory: {frame_count * page_size} B",
                style="muted",
            ),
            Text(""),
            section_title(
                "CONFIGURED LOGICAL ADDRESSES",
                style="memory",
            ),
            Text(
                "  ".join(map(str, addresses)),
                style="memory",
                overflow="fold",
            ),
            Text(""),
            Panel(
                menu,
                title=Text(
                    "VIRTUAL MEMORY OPERATIONS",
                    style="memory",
                ),
                title_align="left",
                border_style="border",
                box=box.ROUNDED,
                padding=(0, 1),
            ),
        ),
        width=width,
    )
