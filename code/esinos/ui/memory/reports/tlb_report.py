
from esinos.memory.tlb.tlb_simulation import TLBSimulationResult

from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)


def format_entry(entry) -> str:

    if entry is None:
        return "-"

    return (
        f"P{entry.page_number}"
        f"->F{entry.frame_number}"
    )


def render_tlb_report(
    result: TLBSimulationResult,
) -> str:
    """Render a complete TLB simulation report."""

    if not isinstance(result, TLBSimulationResult):

        raise TypeError(
            "result must be a TLBSimulationResult"
        )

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

    for access in result.memory.accesses:

        t = access.translation

        tlb_status = (
            "HIT" if access.tlb_hit else "MISS"
        )

        ram_status = (
            "HIT" if access.hit else "FAULT"
        )

        entries = ", ".join(
            format_entry(entry)
            for entry in access.tlb_entries
        )

        lines.append(
            f"Access {access.access_number:>3} | "
            f"Logical: {t.logical_address} | "
            f"Physical: {t.physical_address} | "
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

    lines.extend([
        "",
        "FINAL TLB CACHE",
    ])

    for index, entry in enumerate(
        result.tlb_entries
    ):

        lines.append(
            f"Entry {index}: "
            f"{format_entry(entry)}"
        )

    if not result.tlb_entries:
        lines.append("TLB is empty.")

    lines.extend([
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
        render_virtual_memory_report(
            result.memory
        ),
    ])

    return "\n".join(lines)


def render_tlb_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
) -> str:
    """Compare two equivalent TLB workloads."""

    for result in (fifo, lru):

        if not isinstance(
            result, TLBSimulationResult
        ):
            raise TypeError(
                "expected TLBSimulationResult"
            )

    if (
        fifo.tlb_strategy != "FIFO"
        or lru.tlb_strategy != "LRU"
    ):
        raise ValueError(
            "expected FIFO and LRU results"
        )

    def workload(result):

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

    if workload(fifo) != workload(lru):

        raise ValueError(
            "results must use the same workload"
        )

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

    metrics = [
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
    ]

    for name, first, second in metrics:

        lines.append(
            f"{name:<28} | "
            f"{str(first):>12} | "
            f"{str(second):>12}"
        )

    best_hits = max(
        fifo.tlb_hits,
        lru.tlb_hits,
    )

    best = " / ".join(
        result.tlb_strategy
        for result in (fifo, lru)
        if result.tlb_hits == best_hits
    )

    lines.extend([
        "",
        f"Best TLB strategy: {best}",
        f"Maximum TLB hits: {best_hits}",
        "",
        "RAM and TLB replacement policies are independent.",
    ])

    return "\n".join(lines)



from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.ui.common.layout import (
    metric_strip,
    process_palette,
)

from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)

from esinos.ui.common.messages import status_message

from esinos.ui.memory.reports.paging_report import (
    build_slot_grid,
)

from esinos.ui.memory.reports.virtual_memory_report import (
    build_final_page_table,
    build_final_physical_memory,
)


def _tlb_table(*headers):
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


def _tlb_header(title, subtitle, context):

    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _tlb_status(access):

    return Text(
        "HIT" if access.tlb_hit else "MISS",
        style="success" if access.tlb_hit else "warning",
    )


def _ram_status(access):

    return Text(
        "HIT" if access.hit else "FAULT",
        style="success" if access.hit else "error",
    )


def _event_text(entry, style):

    return Text(
        format_entry(entry),
        style=style if entry is not None else "muted",
    )


# ==================================================
# 3. TLB ACCESS TIMELINE
# ==================================================

def build_tlb_access_sequence(result, *, width=100):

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

    return build_slot_grid(
        slots,
        width=width,
    )


def build_tlb_translation_trace(result, *, width=100):

    if width >= 90:

        table = _tlb_table(
            "#", "Logical", "Page", "Offset",
            "Frame", "Physical", "TLB", "RAM",
        )

        for access in result.memory.accesses:

            t = access.translation

            table.add_row(
                Text(str(access.access_number)),
                Text(str(t.logical_address)),
                Text(str(t.page_number)),
                Text(str(t.offset)),
                Text(str(t.frame_number)),
                Text(str(t.physical_address), style="memory"),
                _tlb_status(access),
                _ram_status(access),
            )

    else:

        table = _tlb_table(
            "#", "Translation", "TLB", "RAM"
        )

        for access in result.memory.accesses:

            t = access.translation

            details = Text(
                f"LA {t.logical_address}\n"
                f"P{t.page_number} / Offset {t.offset}\n"
                f"F{t.frame_number} / PA {t.physical_address}"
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


# ==================================================
# 4. ADAPTIVE CACHE EVOLUTION
# ==================================================

def build_cache_evolution(result, *, width=100):
    """Show the exact cache contents after every access."""

    accesses = result.memory.accesses

    if not accesses:
        return Text("No cache accesses.", style="muted")

    palette = process_palette(
        [f"P{p}" for p in range(result.memory.page_count)]
    )

    max_entry_width = max(
        (
            len(format_entry(entry))
            for access in accesses
            for entry in access.tlb_entries
        ),
        default=1,
    )

    columns = min(
        8,
        (width - 16) // (max_entry_width + 3),
    )

    elements = []

    # Use a horizontal matrix for small caches.
    # Use a complete vertical trace for larger caches.

    if result.tlb_capacity <= 8 and columns >= 2:

        for start in range(0, len(accesses), columns):

            chunk = accesses[start:start + columns]

            table = _tlb_table(
                "Access",
                *[str(a.access_number) for a in chunk],
            )

            for position in range(result.tlb_capacity):

                row = [
                    Text(f"Entry {position}", style="muted")
                ]

                for access in chunk:

                    entry = (
                        access.tlb_entries[position]
                        if position < len(access.tlb_entries)
                        else None
                    )

                    if entry is None:
                        row.append(Text("-", style="muted"))

                    else:
                        row.append(
                            Text(
                                format_entry(entry),
                                style=palette[
                                    f"P{entry.page_number}"
                                ],
                            )
                        )

                table.add_row(*row)

            table.add_row(
                Text("TLB", style="memory"),
                *[_tlb_status(a) for a in chunk],
            )

            if elements:
                elements.append(Text(""))

            elements.extend([
                Text(
                    f"Accesses {chunk[0].access_number}"
                    f"-{chunk[-1].access_number}",
                    style="muted",
                ),
                table,
            ])

    else:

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

        elements.extend([
            Text("Detailed cache trace", style="muted"),
            table,
        ])

    elements.append(
        Text(
            "Entries are shown in simulated cache order, "
            "not fixed hardware slots.",
            style="muted",
        )
    )

    return Group(*elements)


# ==================================================
# 5. EVICTION & INVALIDATION TRACKER
# ==================================================

def build_cache_events(result):

    table = _tlb_table(
        "#", "TLB Evicted", "TLB Invalidated", "RAM Victim"
    )

    count = 0

    for access in result.memory.accesses:

        if (
            access.tlb_evicted_entry is None
            and access.tlb_invalidated_entry is None
            and access.evicted_page is None
        ):
            continue

        count += 1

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

    if not count:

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


# ==================================================
# 6. TLB TRANSLATION PIPELINE
# ==================================================

def build_tlb_pipeline(result, access_index, *, width=100):

    access = result.memory.accesses[access_index]
    t = access.translation
    page_size = result.memory.page_size

    before = (
        ()
        if access_index == 0
        else result.memory.accesses[
            access_index - 1
        ].tlb_entries
    )

    def cache_text(entries):

        return (
            " | ".join(format_entry(e) for e in entries)
            if entries
            else "EMPTY"
        )

    def step(title, value, detail, style):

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

    def arrow():

        return Text(
            "↓",
            justify="center",
            style="muted",
        )

    elements = [
        Text(
            f"Detailed example: Access {access.access_number:02}",
            style="memory",
        ),
        Text(""),
        step(
            "CPU REQUEST",
            f"Logical address {t.logical_address}",
            f"Page {t.page_number} / Offset {t.offset}",
            "memory",
        ),
        arrow(),
        step(
            "TLB LOOKUP",
            "TLB HIT" if access.tlb_hit else "TLB MISS",
            "Cache before: " + cache_text(before),
            "success" if access.tlb_hit else "warning",
        ),
        arrow(),
    ]

    if access.tlb_hit:

        elements.append(
            step(
                "DIRECT TRANSLATION",
                f"P{t.page_number} -> F{t.frame_number}",
                "Page table lookup bypassed.",
                "success",
            )
        )

    elif access.hit:

        elements.append(
            step(
                "PAGE TABLE LOOKUP",
                "RAM HIT",
                f"P{t.page_number} is present in F{t.frame_number}.",
                "success",
            )
        )

    else:

        detail = (
            f"Evict P{access.evicted_page}; "
            f"load P{t.page_number} into F{t.frame_number}."
            if access.evicted_page is not None
            else f"Load P{t.page_number} into free F{t.frame_number}."
        )

        elements.append(
            step(
                "DEMAND PAGING",
                "PAGE FAULT",
                detail,
                "error",
            )
        )

    if access.tlb_invalidated_entry is not None:

        elements.extend([
            arrow(),
            step(
                "CACHE INVALIDATION",
                format_entry(access.tlb_invalidated_entry),
                "Remove stale page-to-frame mapping.",
                "error",
            ),
        ])

    if access.tlb_evicted_entry is not None:

        elements.extend([
            arrow(),
            step(
                "CACHE EVICTION",
                format_entry(access.tlb_evicted_entry),
                "Make room for the new translation.",
                "warning",
            ),
        ])

    elements.extend([
        arrow(),
        step(
            "CACHE STATE AFTER ACCESS",
            cache_text(access.tlb_entries),
            "Updated simulated cache order.",
            "memory",
        ),
        arrow(),
        step(
            "PHYSICAL ADDRESS",
            str(t.physical_address),
            (
                f"{t.frame_number} * {page_size} "
                f"+ {t.offset} = {t.physical_address}"
            ),
            "success",
        ),
    ])

    return Constrain(
        Group(*elements),
        width=min(width, 112),
    )


# ==================================================
# 7. FINAL CACHE MONITOR
# ==================================================

def build_final_tlb_cache(result, *, width=100):

    palette = process_palette(
        [f"P{p}" for p in range(result.memory.page_count)]
    )

    slots = []

    for index in range(result.tlb_capacity):

        entry = (
            result.tlb_entries[index]
            if index < len(result.tlb_entries)
            else None
        )

        slots.append((
            f"Entry {index}",
            format_entry(entry) if entry else "EMPTY",
            (
                palette[f"P{entry.page_number}"]
                if entry
                else "muted"
            ),
        ))

    table = _tlb_table(
        "Position", "Page", "Frame", "Status"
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

    elements = []

    if result.tlb_capacity <= 16:

        elements.extend([
            build_slot_grid(slots, width=width),
            Text(""),
        ])

    if result.tlb_entries:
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


# ==================================================
# 8. ACCESS PATH PERFORMANCE
# ==================================================

def build_tlb_performance(result, *, width=100):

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
        "Access path", "Count", "Share"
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

    bar_width = min(72, width - 8)

    bar = Text(no_wrap=True)
    cumulative = 0
    previous = 0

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


# ==================================================
# 9. COMPLETE TLB DASHBOARD
# ==================================================

def build_visual_tlb_report(result, *, width=100):

    if not isinstance(result, TLBSimulationResult):
        raise TypeError("Invalid TLB simulation result.")

    width = min(width, 112)
    memory = result.memory

    elements = [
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

    if memory.accesses:

        # Prefer an invalidation, then a resident miss,
        # then any page fault or other access.

        selected = next(
            (
                i for i, access in enumerate(memory.accesses)
                if access.tlb_invalidated_entry is not None
            ),
            None,
        )

        if selected is None:

            selected = next(
                (
                    i for i, access in enumerate(memory.accesses)
                    if access.tlb_miss and access.hit
                ),
                0,
            )

        elements.extend([
            Text(""),
            section_title(
                "04 / TRANSLATION PIPELINE",
                style="memory",
            ),
            build_tlb_pipeline(
                result, selected, width=width
            ),
        ])

    elements.extend([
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
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 10. TLB POLICY COMPARISON
# ==================================================

def build_visual_tlb_comparison(fifo, lru, *, width=100):

    for result in (fifo, lru):

        if not isinstance(result, TLBSimulationResult):
            raise TypeError("Invalid TLB simulation result.")

    if (
        fifo.tlb_strategy != "FIFO"
        or lru.tlb_strategy != "LRU"
    ):
        raise ValueError("Expected FIFO and LRU results.")

    def workload(result):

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

    if workload(fifo) != workload(lru):
        raise ValueError("Results must share the same workload.")

    width = min(width, 112)

    best_hits = max(fifo.tlb_hits, lru.tlb_hits)

    best = " / ".join(
        result.tlb_strategy
        for result in (fifo, lru)
        if result.tlb_hits == best_hits
    )

    table = _tlb_table("Metric", "FIFO", "LRU")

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

    elements = [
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
        table,
        Text(""),
        section_title(
            "02 / ACCESS PATH COMPARISON",
            style="memory",
        ),
    ]

    for result in (fifo, lru):

        elements.extend([
            Text(result.tlb_strategy, style="memory"),
            build_tlb_performance(result, width=width),
            Text(""),
        ])

    elements.extend([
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
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 11. TLB NAVIGATION
# ==================================================

def build_tlb_navigation(
    page_count,
    frame_count,
    page_size,
    addresses,
    ram_strategy,
    tlb_capacity,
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
        (1, "FIFO TLB Simulation"),
        (2, "LRU TLB Simulation"),
        (3, "Compare TLB Policies"),
        (4, "Change RAM Strategy"),
        (5, "Change TLB Capacity"),
        (6, "Change Full Configuration"),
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
