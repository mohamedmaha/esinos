
from esinos.memory.virtual.virtual_memory_simulation import VirtualMemorySimulation


def _format_table(headers, rows):
    """Format a table with automatic column widths."""

    rows = [
        tuple(str(value) for value in row)
        for row in rows
    ]

    widths = [
        max(
            [len(header)]
            + [
                len(row[index])
                for row in rows
            ]
        )
        for index, header in enumerate(headers)
    ]

    def format_row(row):

        return " | ".join(
            value.ljust(width)
            for value, width in zip(
                row, widths, strict=True
            )
        )

    separator = "-+-".join(
        "-" * width
        for width in widths
    )

    return [
        format_row(headers),
        separator,
        *[
            format_row(row)
            for row in rows
        ],
    ]


def render_virtual_memory_report(
    result: VirtualMemorySimulation,
) -> str:
    """Render a complete virtual memory report."""

    if not isinstance(
        result, VirtualMemorySimulation
    ):
        raise TypeError(
            "result must be a VirtualMemorySimulation"
        )

    # SECTION 1: Configuration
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

    # SECTION 2: Access timeline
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

        t = access.translation

        status = "HIT" if access.hit else "FAULT"

        victim = (
            "-"
            if access.evicted_page is None
            else str(access.evicted_page)
        )

        frames = "[" + ", ".join(
            "-" if page is None else str(page)
            for page in access.frames
        ) + "]"

        rows.append((
            access.access_number,
            t.logical_address,
            t.page_number,
            t.offset,
            t.frame_number,
            t.physical_address,
            status,
            victim,
            frames,
        ))

    lines.extend(
        _format_table(headers, rows)
    )

    if not rows:
        lines.append("No memory accesses.")

    # SECTION 3: Final page table
    lines.extend([
        "",
        "FINAL PAGE TABLE",
    ])

    page_rows = []

    for entry in result.page_table_entries:

        page_rows.append((
            entry.page_number,
            (
                "-"
                if entry.frame_number is None
                else entry.frame_number
            ),
            "PRESENT" if entry.present else "ABSENT",
        ))

    lines.extend(
        _format_table(
            ("Page", "Frame", "Status"),
            page_rows,
        )
    )

    # SECTION 4: Physical memory
    lines.extend([
        "",
        "FINAL PHYSICAL MEMORY",
    ])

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

    # SECTION 5: Statistics
    occupied = sum(
        page is not None
        for page in result.frames
    )

    utilization = (
        occupied / result.frame_count * 100
    )

    lines.extend([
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
    ])

    return "\n".join(lines)



from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.virtual.virtual_memory import (
    MemoryAccessResult,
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

from esinos.ui.memory.reports.paging_report import (
    build_slot_grid,
)


VM_ALGORITHM_COLORS = (
    "#60A5FA",
    "#C084FC",
    "#2DD4BF",
)


def _vm_header(title, subtitle, context):

    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _vm_table(*headers):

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


def _vm_page(page):

    return "-" if page is None else str(page)


def _vm_outcome(access, *, compact=False):

    if access.hit:

        return Text(
            "H" if compact else "HIT",
            style="success",
        )

    return Text(
        "F" if compact else "FAULT",
        style="error",
    )


def _vm_palette(result):

    return process_palette(
        [f"P{page}" for page in range(result.page_count)]
    )


# ==================================================
# 3. MEMORY ACCESS SEQUENCE
# ==================================================

def build_access_sequence(result, *, width=100):

    if not result.accesses:

        return Text(
            "No memory accesses.",
            style="muted",
        )

    slots = []

    for access in result.accesses:

        translation = access.translation

        slots.append((
            f"Access {access.access_number:02}",
            (
                f"{translation.logical_address}\n"
                + ("HIT" if access.hit else "FAULT")
            ),
            "success" if access.hit else "error",
        ))

    return build_slot_grid(
        slots,
        width=width,
    )


# ==================================================
# 4. ADDRESS TRANSLATION TRACE
# ==================================================

def build_translation_trace(result, *, width=100):

    if width >= 90:

        trace = _vm_table(
            "#", "Logical", "Page", "Offset",
            "Frame", "Physical", "Status",
        )

        for access in result.accesses:

            t = access.translation

            trace.add_row(
                Text(str(access.access_number)),
                Text(str(t.logical_address)),
                Text(str(t.page_number)),
                Text(str(t.offset)),
                Text(str(t.frame_number)),
                Text(
                    str(t.physical_address),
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

            t = access.translation

            details = Text(
                f"LA {t.logical_address}\n"
                f"Page {t.page_number} / Offset {t.offset}\n"
                f"Frame {t.frame_number} / PA {t.physical_address}\n"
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


# ==================================================
# 5. EXACT FRAME EVOLUTION
# ==================================================

def build_frame_evolution(result, *, width=100):

    trace = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for header in ("#", "Status", "Victim"):

        trace.add_column(
            header,
            justify="center",
            overflow="fold",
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

            if page is None:

                snapshot.append("-", style="muted")

            else:

                color = palette[f"P{page}"]

                snapshot.append(
                    str(page),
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


# ==================================================
# 6. DEMAND PAGING PIPELINE
# ==================================================

def build_access_pipeline(access, page_size, *, width=100):

    if not isinstance(access, MemoryAccessResult):
        raise TypeError("Invalid memory access result.")

    if type(page_size) is not int or page_size <= 0:
        raise ValueError("Invalid page size.")

    t = access.translation

    def step(title, value, detail="", accent="memory"):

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

    def arrow():

        return Text(
            "↓",
            style="muted",
            justify="center",
        )

    elements = [
        Text(
            f"Detailed example: Access {access.access_number:02}",
            style="memory",
        ),
        Text(""),
        step(
            "01 / CPU REQUEST",
            str(t.logical_address),
            (
                f"Page {t.page_number} "
                f"/ Offset {t.offset}"
            ),
        ),
        arrow(),
    ]

    if access.hit:

        elements.append(
            step(
                "02 / PAGE TABLE LOOKUP",
                "PAGE HIT",
                (
                    f"Page {t.page_number} is present "
                    f"in Frame {t.frame_number}."
                ),
                accent="success",
            )
        )

    else:

        elements.extend([
            step(
                "02 / PAGE TABLE LOOKUP",
                "PAGE FAULT",
                f"Page {t.page_number} was absent.",
                accent="error",
            ),
            arrow(),
        ])

        if access.evicted_page is not None:

            elements.extend([
                step(
                    "03 / PAGE REPLACEMENT",
                    f"Evict Page {access.evicted_page}",
                    f"Reuse Frame {t.frame_number}.",
                    accent="warning",
                ),
                arrow(),
            ])

        else:

            elements.extend([
                step(
                    "03 / FRAME ALLOCATION",
                    f"Free Frame {t.frame_number}",
                    "No eviction required.",
                    accent="success",
                ),
                arrow(),
            ])

        elements.append(
            step(
                "04 / DEMAND PAGING",
                f"Load Page {t.page_number}",
                (
                    f"Update mapping: Page {t.page_number} "
                    f"-> Frame {t.frame_number}"
                ),
            )
        )

    elements.extend([
        arrow(),
        step(
            "PHYSICAL ADDRESS",
            str(t.physical_address),
            (
                f"{t.frame_number} * {page_size} "
                f"+ {t.offset} = {t.physical_address}"
            ),
            accent="success",
        ),
    ])

    return Constrain(
        Group(*elements),
        width=min(width, 112),
    )


# ==================================================
# 7. FINAL PAGE TABLE
# ==================================================

def build_final_page_table(result):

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
                    "success" if entry.present else "muted"
                ),
            ),
        )

    return table


# ==================================================
# 8. FINAL PHYSICAL MEMORY
# ==================================================

def build_final_physical_memory(result, *, width=100):

    palette = _vm_palette(result)

    slots = []

    inventory = _vm_table(
        "Frame", "Start", "End*", "Owner"
    )

    for frame, page in enumerate(result.frames):

        start = frame * result.page_size
        end = start + result.page_size

        owner = (
            "FREE" if page is None else f"P{page}"
        )

        color = (
            "muted" if page is None else palette[owner]
        )

        slots.append((
            f"F{frame}",
            owner,
            color,
        ))

        inventory.add_row(
            Text(f"F{frame}"),
            Text(str(start)),
            Text(str(end)),
            Text(owner, style=color),
        )

    occupied = sum(
        page is not None
        for page in result.frames
    )

    utilization = (
        occupied / result.frame_count * 100
    )

    elements = []

    if result.frame_count <= 24:

        elements.extend([
            build_slot_grid(slots, width=width),
            Text(""),
        ])

    elements.extend([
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
    ])

    return Group(*elements)


# ==================================================
# 9. ACCESS PERFORMANCE
# ==================================================

def build_vm_performance(result, *, width=100):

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

    bar_width = min(72, max(8, width - 8))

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


# ==================================================
# 10. COMPLETE VIRTUAL MEMORY DASHBOARD
# ==================================================

def build_visual_virtual_memory(result, *, width=100):

    if not isinstance(result, VirtualMemorySimulation):
        raise TypeError("Invalid virtual memory simulation.")

    width = min(width, 112)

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

    elements = [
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

    if result.accesses:

        # Prefer an actual eviction, then a fault,
        # then a hit. Never rerun the simulation.

        selected = next(
            (
                access
                for access in result.accesses
                if access.evicted_page is not None
            ),
            None,
        )

        if selected is None:

            selected = next(
                (
                    access
                    for access in result.accesses
                    if not access.hit
                ),
                result.accesses[0],
            )

        elements.extend([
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
        ])

    elements.extend([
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
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 11. STRATEGY COMPARISON DASHBOARD
# ==================================================

def build_visual_vm_comparison(results, *, width=100):

    results = tuple(results)

    if len(results) != 3:

        raise ValueError("Three simulations are required.")

    if not all(
        isinstance(result, VirtualMemorySimulation)
        for result in results
    ):

        raise TypeError("Invalid simulation result.")

    first = results[0]

    def workload(result):

        return (
            result.page_count,
            result.frame_count,
            result.page_size,
            tuple(
                access.translation.logical_address
                for access in result.accesses
            ),
        )

    if any(
        workload(result) != workload(first)
        for result in results[1:]
    ):

        raise ValueError("Simulations must share the same workload.")

    if {result.strategy for result in results} != {
        "FIFO", "LRU", "OPT"
    }:

        raise ValueError("FIFO, LRU and OPT are required.")

    results = tuple(
        next(r for r in results if r.strategy == strategy)
        for strategy in ("FIFO", "LRU", "OPT")
    )

    width = min(width, 112)

    minimum = min(
        result.page_faults
        for result in results
    )

    best = " / ".join(
        result.strategy
        for result in results
        if result.page_faults == minimum
    )

    table = _vm_table(
        "Metric",
        *[result.strategy for result in results],
    )

    for label, attribute in (
        ("Page Faults", "page_faults"),
        ("Page Hits", "page_hits"),
        ("Replacements", "replacements"),
        ("Fault Rate", "fault_rate"),
        ("Hit Rate", "hit_rate"),
    ):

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

            row.append(Text(display, style=style))

        table.add_row(*row)

    chart = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    chart.add_column(width=6)
    chart.add_column(ratio=1)
    chart.add_column(justify="right")

    bar_width = min(60, width - 20)

    total = first.total_accesses

    for index, result in enumerate(results):

        color = VM_ALGORITHM_COLORS[index]

        filled = (
            (2 * result.page_faults * bar_width + total)
            // (2 * total)
            if total
            else 0
        )

        bar = Text(no_wrap=True)

        bar.append("█" * filled, style=color)

        bar.append(
            "░" * (bar_width - filled),
            style="border",
        )

        if index:
            chart.add_row(Text(""), Text(""), Text(""))

        chart.add_row(
            Text(result.strategy, style=color),
            bar,
            Text(str(result.page_faults)),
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


# ==================================================
# 12. MODERN NAVIGATION DASHBOARD
# ==================================================

def build_vm_navigation(
    page_count,
    frame_count,
    page_size,
    addresses,
    *,
    width=100,
):

    width = min(width, 112)

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    for number, label in (
        (1, "FIFO Virtual Memory"),
        (2, "LRU Virtual Memory"),
        (3, "Optimal Virtual Memory"),
        (4, "Compare All Strategies"),
        (5, "Change Configuration"),
        (0, "Back to Main Menu"),
    ):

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
