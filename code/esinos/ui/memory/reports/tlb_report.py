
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
