
"""Translation Lookaside Buffer visualization and reporting for ESINOS.

This module provides plain-text and Rich-based reports for
TLB simulations using FIFO and LRU replacement policies.

Reports include access timelines, cache evolution, translation
pipelines, eviction and invalidation events, final cache states,
access path statistics, and policy comparisons.

All reports are read-only and use recorded simulation results
without modifying or rerunning the memory simulation.
"""

from collections.abc import Mapping, Sequence

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.tlb.tlb import TLBEntry
from esinos.memory.tlb.tlb_simulation import TLBSimulationResult
from esinos.memory.virtual.virtual_memory import MemoryAccessResult
from esinos.ui.common.layout import metric_strip, process_palette
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.memory.reports.paging_report import build_slot_grid
from esinos.ui.memory.reports.virtual_memory_report import (
    build_final_page_table,
    build_final_physical_memory,
    render_virtual_memory_report,
)


# ============================================================
# VISUAL CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
WIDE_TRACE_THRESHOLD = 90

MAX_CACHE_MATRIX_CAPACITY = 8
MAX_CACHE_MATRIX_COLUMNS = 8
MAX_FINAL_CACHE_GRID_SIZE = 16
MAX_ACCESS_BAR_WIDTH = 72


# ============================================================
# SHARED REPORT UTILITIES
# ============================================================


def format_entry(entry: TLBEntry | None) -> str:
    """Format a cached translation or an absent entry."""
    if entry is None:
        return "-"

    return f"P{entry.page_number}->F{entry.frame_number}"


def _tlb_palette(
    result: TLBSimulationResult,
) -> dict[str, str]:
    """Assign consistent colors to the complete logical page space."""
    return process_palette(
        [f"P{page}" for page in range(result.memory.page_count)]
    )


def _workload(
    result: TLBSimulationResult,
) -> tuple[str, int, int, int, int, tuple[int, ...]]:
    """Return the parameters that identify a TLB simulation workload."""
    memory = result.memory

    return (
        memory.strategy,
        memory.page_count,
        memory.frame_count,
        memory.page_size,
        result.tlb_capacity,
        tuple(
            access.translation.logical_address
            for access in memory.accesses
        ),
    )


def _validate_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    visual: bool = False,
) -> None:
    """Validate equivalent FIFO and LRU TLB simulations.

    Both simulations must use the same RAM policy, memory
    configuration, TLB capacity, and logical address sequence.

    Historical error messages are preserved for both
    presentation modes.
    """
    for result in (fifo, lru):
        if not isinstance(result, TLBSimulationResult):
            raise TypeError(
                "Invalid TLB simulation result."
                if visual
                else "expected TLBSimulationResult"
            )

    if (
        fifo.tlb_strategy != "FIFO"
        or lru.tlb_strategy != "LRU"
    ):
        raise ValueError(
            "Expected FIFO and LRU results."
            if visual
            else "expected FIFO and LRU results"
        )

    if _workload(fifo) != _workload(lru):
        raise ValueError(
            "Results must share the same workload."
            if visual
            else "results must use the same workload"
        )


def _best_policy(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
) -> tuple[str, int]:
    """Return all policies tied for the maximum TLB hit count."""
    best_hits = max(fifo.tlb_hits, lru.tlb_hits)

    best = " / ".join(
        result.tlb_strategy
        for result in (fifo, lru)
        if result.tlb_hits == best_hits
    )

    return best, best_hits


# ============================================================
# PLAIN-TEXT TLB REPORT
# ============================================================


def render_tlb_report(result: TLBSimulationResult) -> str:
    """Render a complete TLB simulation as plain text.

    The report includes the configuration, access timeline,
    final cache contents, TLB statistics, and the complete
    underlying virtual memory report.

    Raises:
        TypeError: If result is not a TLBSimulationResult.
    """
    if not isinstance(result, TLBSimulationResult):
        raise TypeError("result must be a TLBSimulationResult")

    lines = [
        "ESINOS | TLB SIMULATION REPORT",
        "=" * 72,
        "",
        "TLB CONFIGURATION",
        f"RAM Strategy: {result.memory.strategy}",
        f"TLB Strategy: {result.tlb_strategy}",
        f"TLB Capacity: {result.tlb_capacity}",
        "",
        "TLB ACCESS TIMELINE",
    ]

    # Display the cache state and memory outcome after each access.
    for access in result.memory.accesses:
        translation = access.translation

        tlb_status = "HIT" if access.tlb_hit else "MISS"
        ram_status = "HIT" if access.hit else "FAULT"

        entries = ", ".join(
            format_entry(entry)
            for entry in access.tlb_entries
        )

        lines.append(
            f"Access {access.access_number:>3} | "
            f"Logical: {translation.logical_address} | "
            f"Physical: {translation.physical_address} | "
            f"TLB: {tlb_status} | "
            f"RAM: {ram_status} | "
            f"Cache: [{entries}] | "
            f"Evicted: "
            f"{format_entry(access.tlb_evicted_entry)} | "
            f"Invalidated: "
            f"{format_entry(access.tlb_invalidated_entry)}"
        )

    if not result.memory.accesses:
        lines.append("No memory accesses.")

    lines.extend(["", "FINAL TLB CACHE"])

    for index, entry in enumerate(result.tlb_entries):
        lines.append(
            f"Entry {index}: {format_entry(entry)}"
        )

    if not result.tlb_entries:
        lines.append("TLB is empty.")

    lines.extend(
        [
            "",
            "TLB STATISTICS",
            f"Total Accesses: {result.total_accesses}",
            f"TLB Hits: {result.tlb_hits}",
            f"TLB Misses: {result.tlb_misses}",
            f"TLB Hit Rate: {result.tlb_hit_rate:.2f}%",
            f"TLB Miss Rate: {result.tlb_miss_rate:.2f}%",
            f"TLB Evictions: {result.tlb_evictions}",
            f"TLB Invalidations: {result.tlb_invalidations}",
            f"Resident Page Misses: {result.resident_page_misses}",
            "",
            render_virtual_memory_report(result.memory),
        ]
    )

    return "\n".join(lines)


# ============================================================
# PLAIN-TEXT POLICY COMPARISON
# ============================================================


def render_tlb_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
) -> str:
    """Compare FIFO and LRU TLB policies on an identical workload."""
    _validate_comparison(fifo, lru)

    lines = [
        "ESINOS | TLB POLICY COMPARISON",
        "=" * 62,
        f"RAM Strategy: {fifo.memory.strategy}",
        f"Physical Frames: {fifo.memory.frame_count}",
        f"TLB Capacity: {fifo.tlb_capacity}",
        f"Total Accesses: {fifo.total_accesses}",
        "",
        f"{'Metric':<28} | {'FIFO':>12} | {'LRU':>12}",
        "-" * 62,
    ]

    metrics = (
        ("TLB Hits", fifo.tlb_hits, lru.tlb_hits),
        ("TLB Misses", fifo.tlb_misses, lru.tlb_misses),
        (
            "TLB Hit Rate",
            f"{fifo.tlb_hit_rate:.2f}%",
            f"{lru.tlb_hit_rate:.2f}%",
        ),
        (
            "TLB Evictions",
            fifo.tlb_evictions,
            lru.tlb_evictions,
        ),
        (
            "TLB Invalidations",
            fifo.tlb_invalidations,
            lru.tlb_invalidations,
        ),
        (
            "Resident Page Misses",
            fifo.resident_page_misses,
            lru.resident_page_misses,
        ),
        (
            "Page Faults",
            fifo.memory.page_faults,
            lru.memory.page_faults,
        ),
        (
            "Page Hits",
            fifo.memory.page_hits,
            lru.memory.page_hits,
        ),
    )

    for name, first, second in metrics:
        lines.append(
            f"{name:<28} | "
            f"{str(first):>12} | "
            f"{str(second):>12}"
        )

    best, best_hits = _best_policy(fifo, lru)

    lines.extend(
        [
            "",
            f"Best TLB strategy: {best}",
            f"Maximum TLB hits: {best_hits}",
            "",
            "RAM and TLB replacement policies are independent.",
        ]
    )

    return "\n".join(lines)


# ============================================================
# SHARED VISUAL COMPONENTS
# ============================================================


def _tlb_table(*headers: str) -> Table:
    """Create a centered technical data table."""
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


def _tlb_header(
    title: str,
    subtitle: str,
    context: str,
) -> Group:
    """Build a consistent TLB laboratory report header."""
    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _tlb_status(access: MemoryAccessResult) -> Text:
    """Return the styled TLB lookup outcome."""
    return Text(
        "HIT" if access.tlb_hit else "MISS",
        style="success" if access.tlb_hit else "warning",
    )


def _ram_status(access: MemoryAccessResult) -> Text:
    """Return the styled physical memory access outcome."""
    return Text(
        "HIT" if access.hit else "FAULT",
        style="success" if access.hit else "error",
    )


def _event_text(
    entry: TLBEntry | None,
    style: str,
) -> Text:
    """Display a cache event or a muted placeholder."""
    return Text(
        format_entry(entry),
        style=style if entry is not None else "muted",
    )


def _cache_entry_text(
    entry: TLBEntry | None,
    palette: Mapping[str, str],
) -> Text:
    """Display a cache entry using its logical page color."""
    return Text(
        format_entry(entry),
        style=(
            palette[f"P{entry.page_number}"]
            if entry is not None
            else "muted"
        ),
    )


# ============================================================
# TLB ACCESS SEQUENCE
# ============================================================


def build_tlb_access_sequence(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Table | Text:
    """Visualize logical addresses and their TLB lookup outcomes."""
    if not result.memory.accesses:
        return Text("No memory accesses.", style="muted")

    slots = [
        (
            f"Access {access.access_number:02}",
            (
                f"{access.translation.logical_address}\n"
                + ("HIT" if access.tlb_hit else "MISS")
            ),
            "success" if access.tlb_hit else "warning",
        )
        for access in result.memory.accesses
    ]

    return build_slot_grid(slots, width=width)


# ============================================================
# ADAPTIVE ADDRESS TRANSLATION TRACE
# ============================================================


def build_tlb_translation_trace(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Group:
    """Display logical-to-physical translations and access outcomes.

    Wide terminals display a horizontal technical table.
    Narrow terminals use multiline translation details.
    """
    if width >= WIDE_TRACE_THRESHOLD:
        table = _tlb_table(
            "#",
            "Logical",
            "Page",
            "Offset",
            "Frame",
            "Physical",
            "TLB",
            "RAM",
        )

        for access in result.memory.accesses:
            translation = access.translation

            table.add_row(
                Text(str(access.access_number)),
                Text(str(translation.logical_address)),
                Text(str(translation.page_number)),
                Text(str(translation.offset)),
                Text(str(translation.frame_number)),
                Text(
                    str(translation.physical_address),
                    style="memory",
                ),
                _tlb_status(access),
                _ram_status(access),
            )

    else:
        table = _tlb_table(
            "#",
            "Translation",
            "TLB",
            "RAM",
        )

        for access in result.memory.accesses:
            translation = access.translation

            details = Text(
                f"LA {translation.logical_address}\n"
                f"P{translation.page_number} / "
                f"Offset {translation.offset}\n"
                f"F{translation.frame_number} / "
                f"PA {translation.physical_address}"
            )

            table.add_row(
                Text(str(access.access_number)),
                details,
                _tlb_status(access),
                _ram_status(access),
            )

    return Group(
        table,
        Text(
            "LA = Logical address / PA = Physical address",
            style="muted",
        ),
    )


# ============================================================
# HORIZONTAL CACHE MATRIX
# ============================================================


def _build_cache_matrix(
    accesses: Sequence[MemoryAccessResult],
    capacity: int,
    palette: Mapping[str, str],
) -> Table:
    """Build a cache matrix for a consecutive group of accesses."""
    table = _tlb_table(
        "Access",
        *[str(access.access_number) for access in accesses],
    )

    # Positions represent simulated cache order rather than
    # permanent physical hardware slots.
    for position in range(capacity):
        row = [
            Text(f"Entry {position}", style="muted")
        ]

        for access in accesses:
            entry = (
                access.tlb_entries[position]
                if position < len(access.tlb_entries)
                else None
            )

            row.append(
                _cache_entry_text(entry, palette)
            )

        table.add_row(*row)

    table.add_row(
        Text("TLB", style="memory"),
        *[_tlb_status(access) for access in accesses],
    )

    return table


# ============================================================
# VERTICAL CACHE TRACE
# ============================================================


def _build_detailed_cache_trace(
    accesses: Sequence[MemoryAccessResult],
    palette: Mapping[str, str],
) -> Table:
    """Display complete cache snapshots in a vertical table."""
    table = _tlb_table(
        "Access",
        "Cache after access",
        "TLB",
    )

    for access in accesses:
        cache = Text()

        for index, entry in enumerate(access.tlb_entries):
            if index:
                cache.append("  |  ", style="muted")

            cache.append(
                format_entry(entry),
                style=palette[f"P{entry.page_number}"],
            )

        if not cache.plain:
            cache.append("EMPTY", style="muted")

        table.add_row(
            Text(str(access.access_number)),
            cache,
            _tlb_status(access),
        )

    return table


# ============================================================
# ADAPTIVE CACHE EVOLUTION
# ============================================================


def build_cache_evolution(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Group | Text:
    """Show the exact simulated cache contents after every access.

    Small caches use a horizontal execution matrix when the
    available terminal width is sufficient.

    Larger caches use a vertical trace to preserve every entry.
    """
    accesses = result.memory.accesses

    if not accesses:
        return Text("No cache accesses.", style="muted")

    palette = _tlb_palette(result)

    max_entry_width = max(
        (
            len(format_entry(entry))
            for access in accesses
            for entry in access.tlb_entries
        ),
        default=1,
    )

    columns = min(
        MAX_CACHE_MATRIX_COLUMNS,
        (width - 16) // (max_entry_width + 3),
    )

    elements: list[RenderableType] = []

    if (
        result.tlb_capacity <= MAX_CACHE_MATRIX_CAPACITY
        and columns >= 2
    ):
        # Divide long workloads into consecutive matrix sections.
        for start in range(0, len(accesses), columns):
            chunk = accesses[start : start + columns]

            if elements:
                elements.append(Text(""))

            elements.extend(
                [
                    Text(
                        f"Accesses {chunk[0].access_number}"
                        f"-{chunk[-1].access_number}",
                        style="muted",
                    ),
                    _build_cache_matrix(
                        chunk,
                        result.tlb_capacity,
                        palette,
                    ),
                ]
            )

    else:
        elements.extend(
            [
                Text("Detailed cache trace", style="muted"),
                _build_detailed_cache_trace(
                    accesses,
                    palette,
                ),
            ]
        )

    elements.append(
        Text(
            "Entries are shown in simulated cache order, "
            "not fixed hardware slots.",
            style="muted",
        )
    )

    return Group(*elements)


# ============================================================
# EVICTION AND INVALIDATION TRACKER
# ============================================================


def build_cache_events(
    result: TLBSimulationResult,
) -> Group | Text:
    """Display accesses involving cache or RAM replacement events.

    Cache evictions, stale mapping invalidations, and physical
    page replacements are reported as separate events.
    """
    table = _tlb_table(
        "#",
        "TLB Evicted",
        "TLB Invalidated",
        "RAM Victim",
    )

    for access in result.memory.accesses:
        if (
            access.tlb_evicted_entry is None
            and access.tlb_invalidated_entry is None
            and access.evicted_page is None
        ):
            continue

        table.add_row(
            Text(str(access.access_number)),
            _event_text(
                access.tlb_evicted_entry,
                "warning",
            ),
            _event_text(
                access.tlb_invalidated_entry,
                "error",
            ),
            Text(
                "-"
                if access.evicted_page is None
                else f"P{access.evicted_page}",
                style=(
                    "warning"
                    if access.evicted_page is not None
                    else "muted"
                ),
            ),
        )

    if not table.row_count:
        return status_message(
            "No evictions or invalidations.",
            level="success",
        )

    return Group(
        table,
        Text(
            "Eviction: cache replacement. "
            "Invalidation: stale RAM mapping removed.",
            style="muted",
        ),
    )


# ============================================================
# TRANSLATION PIPELINE COMPONENTS
# ============================================================


def _cache_text(entries: Sequence[TLBEntry]) -> str:
    """Format an ordered cache snapshot as literal text."""
    return (
        " | ".join(format_entry(entry) for entry in entries)
        if entries
        else "EMPTY"
    )


def _pipeline_step(
    title: str,
    value: str,
    detail: str,
    style: str,
) -> Panel:
    """Build a single stage of the TLB translation pipeline."""
    return Panel(
        Group(
            Text(
                value,
                style=style,
                justify="center",
            ),
            Text(
                detail,
                style="muted",
                justify="center",
            ),
        ),
        title=Text(title, style=style),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def _pipeline_arrow() -> Text:
    """Build a centered connector between pipeline stages."""
    return Text(
        "↓",
        justify="center",
        style="muted",
    )


# ============================================================
# COMPLETE TLB TRANSLATION PIPELINE
# ============================================================


def build_tlb_pipeline(
    result: TLBSimulationResult,
    access_index: int,
    *,
    width: int = 100,
) -> Constrain:
    """Visualize the processing of one recorded memory access.

    The pipeline distinguishes direct TLB translation, resident
    page lookup, and demand paging.

    Cache invalidation and eviction stages appear only when
    the corresponding events occurred during the access.

    access_index identifies the access by its zero-based position.
    """
    access = result.memory.accesses[access_index]
    translation = access.translation
    page_size = result.memory.page_size

    before = (
        ()
        if access_index == 0
        else result.memory.accesses[
            access_index - 1
        ].tlb_entries
    )

    elements: list[RenderableType] = [
        Text(
            f"Detailed example: Access {access.access_number:02}",
            style="memory",
        ),
        Text(""),
        _pipeline_step(
            "CPU REQUEST",
            f"Logical address {translation.logical_address}",
            (
                f"Page {translation.page_number} / "
                f"Offset {translation.offset}"
            ),
            "memory",
        ),
        _pipeline_arrow(),
        _pipeline_step(
            "TLB LOOKUP",
            "TLB HIT" if access.tlb_hit else "TLB MISS",
            "Cache before: " + _cache_text(before),
            "success" if access.tlb_hit else "warning",
        ),
        _pipeline_arrow(),
    ]

    # A TLB hit bypasses the page table lookup.
    if access.tlb_hit:
        elements.append(
            _pipeline_step(
                "DIRECT TRANSLATION",
                (
                    f"P{translation.page_number} "
                    f"-> F{translation.frame_number}"
                ),
                "Page table lookup bypassed.",
                "success",
            )
        )

    # A resident miss requires a page table lookup but no page load.
    elif access.hit:
        elements.append(
            _pipeline_step(
                "PAGE TABLE LOOKUP",
                "RAM HIT",
                (
                    f"P{translation.page_number} is present "
                    f"in F{translation.frame_number}."
                ),
                "success",
            )
        )

    else:
        # A page fault loads the missing page into physical memory.
        detail = (
            (
                f"Evict P{access.evicted_page}; "
                f"load P{translation.page_number} "
                f"into F{translation.frame_number}."
            )
            if access.evicted_page is not None
            else (
                f"Load P{translation.page_number} "
                f"into free F{translation.frame_number}."
            )
        )

        elements.append(
            _pipeline_step(
                "DEMAND PAGING",
                "PAGE FAULT",
                detail,
                "error",
            )
        )

    # RAM replacement may invalidate a previously cached mapping.
    if access.tlb_invalidated_entry is not None:
        elements.extend(
            [
                _pipeline_arrow(),
                _pipeline_step(
                    "CACHE INVALIDATION",
                    format_entry(access.tlb_invalidated_entry),
                    "Remove stale page-to-frame mapping.",
                    "error",
                ),
            ]
        )

    # Cache replacement is independent of physical page replacement.
    if access.tlb_evicted_entry is not None:
        elements.extend(
            [
                _pipeline_arrow(),
                _pipeline_step(
                    "CACHE EVICTION",
                    format_entry(access.tlb_evicted_entry),
                    "Make room for the new translation.",
                    "warning",
                ),
            ]
        )

    elements.extend(
        [
            _pipeline_arrow(),
            _pipeline_step(
                "CACHE STATE AFTER ACCESS",
                _cache_text(access.tlb_entries),
                "Updated simulated cache order.",
                "memory",
            ),
            _pipeline_arrow(),
            _pipeline_step(
                "PHYSICAL ADDRESS",
                str(translation.physical_address),
                (
                    f"{translation.frame_number} * {page_size} "
                    f"+ {translation.offset} "
                    f"= {translation.physical_address}"
                ),
                "success",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=min(width, MAX_RENDER_WIDTH),
    )


# ============================================================
# FINAL TLB CACHE
# ============================================================


def build_final_tlb_cache(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Group:
    """Display the final cache contents and occupancy.

    Small caches include a visual entry grid.
    The exact inventory preserves every occupied cache entry.
    """
    palette = _tlb_palette(result)

    elements: list[RenderableType] = []

    if result.tlb_capacity <= MAX_FINAL_CACHE_GRID_SIZE:
        slots = []

        for index in range(result.tlb_capacity):
            entry = (
                result.tlb_entries[index]
                if index < len(result.tlb_entries)
                else None
            )

            slots.append(
                (
                    f"Entry {index}",
                    format_entry(entry) if entry else "EMPTY",
                    (
                        palette[f"P{entry.page_number}"]
                        if entry
                        else "muted"
                    ),
                )
            )

        elements.extend(
            [
                build_slot_grid(slots, width=width),
                Text(""),
            ]
        )

    if result.tlb_entries:
        table = _tlb_table(
            "Position",
            "Page",
            "Frame",
            "Status",
        )

        for index, entry in enumerate(result.tlb_entries):
            table.add_row(
                Text(str(index)),
                Text(
                    f"P{entry.page_number}",
                    style=palette[f"P{entry.page_number}"],
                ),
                Text(f"F{entry.frame_number}"),
                Text("VALID", style="success"),
            )

        elements.append(table)

    else:
        elements.append(
            Text("TLB is empty.", style="muted")
        )

    elements.append(
        Text(
            f"Occupied entries: {len(result.tlb_entries)}"
            f" / {result.tlb_capacity}",
            style="memory",
        )
    )

    return Group(*elements)


# ============================================================
# ACCESS PATH PERFORMANCE
# ============================================================


def build_tlb_performance(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Group:
    """Visualize the three mutually exclusive memory access paths.

    The categories are TLB hits, resident page misses, and
    page faults.

    Cumulative integer rounding keeps the proportional bar
    aligned with its total available width.
    """
    total = result.total_accesses

    categories = (
        ("TLB hits", result.tlb_hits, "success"),
        (
            "Resident misses",
            result.resident_page_misses,
            "warning",
        ),
        (
            "Page faults",
            result.memory.page_faults,
            "error",
        ),
    )

    table = _tlb_table(
        "Access path",
        "Count",
        "Share",
    )

    for label, count, style in categories:
        percentage = count / total * 100 if total else 0

        table.add_row(
            Text(label, style=style),
            Text(str(count), style=style),
            Text(f"{percentage:.2f}%"),
        )

    if not total:
        return Group(
            table,
            Text("No memory accesses.", style="muted"),
        )

    bar_width = min(MAX_ACCESS_BAR_WIDTH, width - 8)

    bar = Text(no_wrap=True)
    cumulative = 0
    previous = 0

    # Use cumulative boundaries rather than independently rounded
    # segment sizes to avoid gaps or extra cells.
    for _, count, style in categories:
        cumulative += count

        position = (
            2 * cumulative * bar_width + total
        ) // (2 * total)

        bar.append(
            "█" * (position - previous),
            style=style,
        )

        previous = position

    return Group(
        bar,
        Text(""),
        table,
        Text(
            "Resident miss: TLB miss without a page fault.",
            style="muted",
        ),
    )


# ============================================================
# REPRESENTATIVE ACCESS SELECTION
# ============================================================


def _select_pipeline_index(
    result: TLBSimulationResult,
) -> int | None:
    """Select a representative access for the translation pipeline.

    Selection priority:

        1. First cache invalidation.
        2. First resident page miss.
        3. First recorded memory access.

    Return None when the simulation contains no accesses.
    """
    accesses = result.memory.accesses

    if not accesses:
        return None

    selected = next(
        (
            index
            for index, access in enumerate(accesses)
            if access.tlb_invalidated_entry is not None
        ),
        None,
    )

    if selected is not None:
        return selected

    return next(
        (
            index
            for index, access in enumerate(accesses)
            if access.tlb_miss and access.hit
        ),
        0,
    )


# ============================================================
# COMPLETE TLB SIMULATION DASHBOARD
# ============================================================


def build_visual_tlb_report(
    result: TLBSimulationResult,
    *,
    width: int = 100,
) -> Constrain:
    """Build the complete responsive TLB simulation dashboard.

    The report combines translation traces, cache evolution,
    replacement events, a representative pipeline, performance
    statistics, and the final virtual memory state.
    """
    if not isinstance(result, TLBSimulationResult):
        raise TypeError("Invalid TLB simulation result.")

    width = min(width, MAX_RENDER_WIDTH)
    memory = result.memory

    elements: list[RenderableType] = [
        _tlb_header(
            "Translation Lookaside Buffer",
            (
                f"RAM {memory.strategy} / TLB {result.tlb_strategy}"
                f" / {result.tlb_capacity} entries"
                f" / {memory.frame_count} physical frames"
            ),
            "TLB",
        ),
        Text(""),
        metric_strip(
            [
                ("Total Accesses", result.total_accesses),
                ("TLB Capacity", result.tlb_capacity),
                ("Page Size", f"{memory.page_size} B"),
                ("Logical Pages", memory.page_count),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        metric_strip(
            [
                ("TLB Hits", result.tlb_hits),
                ("TLB Misses", result.tlb_misses),
                ("TLB Hit Rate", f"{result.tlb_hit_rate:.2f}%"),
                ("Page Faults", memory.page_faults),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        section_title(
            "01 / ACCESS TIMELINE",
            style="memory",
        ),
        build_tlb_access_sequence(result, width=width),
        Text(""),
        build_tlb_translation_trace(result, width=width),
        Text(""),
        section_title(
            "02 / CACHE EVOLUTION",
            style="memory",
        ),
        build_cache_evolution(result, width=width),
        Text(""),
        section_title(
            "03 / EVICTIONS & INVALIDATIONS",
            style="memory",
        ),
        build_cache_events(result),
        Text(""),
        metric_strip(
            [
                ("TLB Evictions", result.tlb_evictions),
                ("Invalidations", result.tlb_invalidations),
                ("Resident Misses", result.resident_page_misses),
            ],
            width=width,
            accent="memory",
        ),
    ]

    selected = _select_pipeline_index(result)

    if selected is not None:
        elements.extend(
            [
                Text(""),
                section_title(
                    "04 / TRANSLATION PIPELINE",
                    style="memory",
                ),
                build_tlb_pipeline(
                    result,
                    selected,
                    width=width,
                ),
            ]
        )

    elements.extend(
        [
            Text(""),
            section_title(
                "05 / FINAL TLB CACHE",
                style="memory",
            ),
            build_final_tlb_cache(result, width=width),
            Text(""),
            section_title(
                "06 / ACCESS PERFORMANCE",
                style="memory",
            ),
            build_tlb_performance(result, width=width),
            Text(""),
            section_title(
                "07 / FINAL PAGE TABLE",
                style="memory",
            ),
            build_final_page_table(memory),
            Text(""),
            section_title(
                "08 / FINAL PHYSICAL MEMORY",
                style="memory",
            ),
            build_final_physical_memory(memory, width=width),
            Text(""),
            status_message(
                "TLB simulation completed successfully.",
                level="success",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# POLICY PERFORMANCE MATRIX
# ============================================================


def _build_comparison_table(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
) -> Table:
    """Build the FIFO and LRU performance comparison matrix.

    Metrics with an explicit optimization direction highlight
    the best value. Neutral metrics remain unhighlighted.
    """
    table = _tlb_table(
        "Metric",
        "FIFO",
        "LRU",
    )

    metrics = (
        ("TLB Hits", fifo.tlb_hits, lru.tlb_hits, "max"),
        ("TLB Misses", fifo.tlb_misses, lru.tlb_misses, "min"),
        (
            "TLB Hit Rate",
            fifo.tlb_hit_rate,
            lru.tlb_hit_rate,
            "max",
        ),
        (
            "TLB Evictions",
            fifo.tlb_evictions,
            lru.tlb_evictions,
            None,
        ),
        (
            "TLB Invalidations",
            fifo.tlb_invalidations,
            lru.tlb_invalidations,
            None,
        ),
        (
            "Resident Misses",
            fifo.resident_page_misses,
            lru.resident_page_misses,
            "min",
        ),
        (
            "RAM Hits",
            fifo.memory.page_hits,
            lru.memory.page_hits,
            None,
        ),
        (
            "Page Faults",
            fifo.memory.page_faults,
            lru.memory.page_faults,
            None,
        ),
    )

    for label, first, second, direction in metrics:
        target = (
            max(first, second)
            if direction == "max"
            else min(first, second)
            if direction == "min"
            else None
        )

        row = [Text(label)]

        for value in (first, second):
            display = (
                f"{value:.2f}%"
                if label == "TLB Hit Rate"
                else str(value)
            )

            row.append(
                Text(
                    display,
                    style="success" if value == target else "",
                )
            )

        table.add_row(*row)

    return table


# ============================================================
# COMPLETE TLB POLICY COMPARISON
# ============================================================


def build_visual_tlb_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    width: int = 100,
) -> Constrain:
    """Compare FIFO and LRU TLB policies on the same workload.

    The report includes aggregate performance, access path
    distributions, hit-rate differences, and both cache traces.

    Tied policies are preserved in the performance summary.
    """
    _validate_comparison(
        fifo,
        lru,
        visual=True,
    )

    width = min(width, MAX_RENDER_WIDTH)

    best, best_hits = _best_policy(fifo, lru)

    elements: list[RenderableType] = [
        _tlb_header(
            "TLB Policy Comparison",
            f"Identical workload / RAM {fifo.memory.strategy}",
            "TLB Comparison",
        ),
        Text(""),
        metric_strip(
            [
                ("Accesses", fifo.total_accesses),
                ("TLB Capacity", fifo.tlb_capacity),
                ("Physical Frames", fifo.memory.frame_count),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        section_title(
            "01 / PERFORMANCE MATRIX",
            style="memory",
        ),
        _build_comparison_table(fifo, lru),
        Text(""),
        section_title(
            "02 / ACCESS PATH COMPARISON",
            style="memory",
        ),
    ]

    for result in (fifo, lru):
        elements.extend(
            [
                Text(result.tlb_strategy, style="memory"),
                build_tlb_performance(result, width=width),
                Text(""),
            ]
        )

    elements.extend(
        [
            section_title(
                "03 / PERFORMANCE INSIGHTS",
                style="memory",
            ),
            Text(
                f"Best TLB strategy: {best}",
                style="success",
            ),
            Text(
                f"Maximum TLB hits: {best_hits}",
                style="success",
            ),
            Text(
                f"LRU - FIFO hit-rate difference: "
                f"{lru.tlb_hit_rate - fifo.tlb_hit_rate:+.2f} "
                "percentage points.",
                style="muted",
            ),
            Text(
                "RAM and TLB replacement policies are independent.",
                style="muted",
            ),
            Text(""),
            section_title(
                "04 / FIFO CACHE EVOLUTION",
                style="memory",
            ),
            build_cache_evolution(fifo, width=width),
            Text(""),
            Text(""),
            section_title(
                "05 / LRU CACHE EVOLUTION",
                style="memory",
            ),
            build_cache_evolution(lru, width=width),
            Text(""),
            status_message(
                "Comparison completed successfully.",
                level="success",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# TLB LABORATORY NAVIGATION
# ============================================================


def build_tlb_navigation(
    page_count: int,
    frame_count: int,
    page_size: int,
    addresses: Sequence[int],
    ram_strategy: str,
    tlb_capacity: int,
    *,
    width: int = 100,
) -> Constrain:
    """Build the TLB laboratory navigation dashboard."""
    width = min(width, MAX_RENDER_WIDTH)

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    operations = (
        (1, "FIFO TLB Simulation"),
        (2, "LRU TLB Simulation"),
        (3, "Compare TLB Policies"),
        (4, "Change RAM Strategy"),
        (5, "Change TLB Capacity"),
        (6, "Change Full Configuration"),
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
            _tlb_header(
                "TLB Cache Laboratory",
                "Translation cache / FIFO and LRU",
                "TLB",
            ),
            Text(""),
            metric_strip(
                [
                    ("Logical Pages", page_count),
                    ("Physical Frames", frame_count),
                    ("TLB Capacity", tlb_capacity),
                    ("RAM Strategy", ram_strategy),
                ],
                width=width,
                accent="memory",
            ),
            Text(""),
            Text(
                f"Page size: {page_size} B"
                f" / Accesses: {len(addresses)}",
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
                    "TLB OPERATIONS",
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
