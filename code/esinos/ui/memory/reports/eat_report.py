
from esinos.memory.performance.effective_access_time import EATResult

from esinos.memory.performance.eat_integration import evaluate_tlb_eat

from esinos.memory.tlb.tlb_simulation import TLBSimulationResult

from esinos.ui.memory.reports.tlb_report import (
    render_tlb_comparison,
)


def render_eat_report(result: EATResult) -> str:
    """Render a detailed effective access time report."""

    if not isinstance(result, EATResult):

        raise TypeError(
            "result must be an EATResult"
        )

    # Determine the performance outcome
    if result.saved_time_ns > 0:

        status = "IMPROVEMENT"

    elif result.saved_time_ns < 0:

        status = "SLOWDOWN"

    else:

        status = "BREAK-EVEN"

    # Average latency contributions
    lookup_contribution = result.tlb_lookup_ns

    memory_contribution = (
        (2 - result.tlb_hit_rate)
        * result.memory_access_ns
    )

    fault_contribution = (
        result.average_fault_penalty_ns
    )

    lines = [
        "ESINOS | EFFECTIVE ACCESS TIME REPORT",
        "=" * 72,

        "",
        "LATENCY CONFIGURATION",
        f"Memory Access Time: {result.memory_access_ns:.2f} ns",
        f"TLB Lookup Time: {result.tlb_lookup_ns:.2f} ns",
        f"Page Fault Penalty: {result.page_fault_penalty_ns:.2f} ns",

        "",
        "ACCESS PROBABILITIES",
        f"TLB Hit Rate: {result.tlb_hit_rate:.2%}",
        f"TLB Miss Rate: {result.tlb_miss_rate:.2%}",
        f"Resident Page Miss Rate: {result.resident_page_miss_rate:.2%}",
        f"Page Fault Rate: {result.page_fault_rate:.2%}",

        "",
        "INDIVIDUAL ACCESS COSTS",
        f"TLB Hit Cost: {result.tlb_hit_cost_ns:.2f} ns",
        f"TLB Miss Cost: {result.tlb_miss_cost_ns:.2f} ns",
        f"Page Fault Cost: {result.page_fault_cost_ns:.2f} ns",

        "",
        "AVERAGE LATENCY BREAKDOWN",
        f"TLB Contribution: {lookup_contribution:.2f} ns",
        f"Memory Contribution: {memory_contribution:.2f} ns",
        f"Fault Contribution: {fault_contribution:.2f} ns",

        "",
        "PERFORMANCE ANALYSIS",
        f"EAT without TLB: {result.eat_without_tlb_ns:.2f} ns",
        f"EAT with TLB: {result.eat_with_tlb_ns:.2f} ns",
        f"Saved Time: {result.saved_time_ns:.2f} ns",
        f"Latency Reduction: {result.latency_reduction:.2f}%",
        f"Speedup: {result.speedup:.4f}x",
        f"Performance Status: {status}",

        "",
        "MODEL ASSUMPTIONS",
        "- Single-level page table",
        "- Sequential TLB and memory accesses",
        "- Constant access latencies",
        "- Additional page fault penalty",
        "- Simulated rather than measured hardware latency",
    ]

    return "\n".join(lines)



def render_eat_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float = 0.0,
) -> str:
    """Compare EAT without TLB and with FIFO or LRU."""

    tlb_report = render_tlb_comparison(
        fifo,
        lru,
    )

    fifo_eat = evaluate_tlb_eat(
        fifo,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )

    lru_eat = evaluate_tlb_eat(
        lru,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )

    baseline = fifo_eat.eat_without_tlb_ns

    if fifo.memory.page_faults != lru.memory.page_faults:

        raise ValueError(
            "simulations have inconsistent RAM statistics"
        )

    # Each configuration contains:
    # (name, effective access time, saved time)

    configurations = (
        (
            "No TLB",
            baseline,
            0.0,
        ),
        (
            "TLB FIFO",
            fifo_eat.eat_with_tlb_ns,
            fifo_eat.saved_time_ns,
        ),
        (
            "TLB LRU",
            lru_eat.eat_with_tlb_ns,
            lru_eat.saved_time_ns,
        ),
    )

    maximum_saved = max(
        saved
        for _, _, saved in configurations
    )

    minimum_eat = min(
        value
        for _, value, _ in configurations
    )

    best = " / ".join(
        name
        for name, _, saved in configurations
        if saved == maximum_saved
    )

    lines = [
        "ESINOS | EAT PERFORMANCE COMPARISON",
        "=" * 84,

        "",
        "SIMULATION CONFIGURATION",
        f"RAM Strategy: {fifo.memory.strategy}",
        f"Physical Frames: {fifo.memory.frame_count}",
        f"TLB Capacity: {fifo.tlb_capacity}",
        f"Total Accesses: {fifo.total_accesses}",
        f"Page Faults: {fifo.memory.page_faults}",

        "",
        "LATENCY CONFIGURATION",
        f"Memory Access Time: {fifo_eat.memory_access_ns:.2f} ns",
        f"TLB Lookup Time: {fifo_eat.tlb_lookup_ns:.2f} ns",
        f"Page Fault Penalty: {fifo_eat.page_fault_penalty_ns:.2f} ns",

        "",
        "PERFORMANCE COMPARISON",
        f"{'Metric':<25} | {'No TLB':>14} | {'TLB FIFO':>14} | {'TLB LRU':>14}",
        "-" * 84,
    ]

    metrics = [
        (
            "Effective Access Time",
            f"{baseline:.2f} ns",
            f"{fifo_eat.eat_with_tlb_ns:.2f} ns",
            f"{lru_eat.eat_with_tlb_ns:.2f} ns",
        ),
        (
            "TLB Hit Rate",
            "N/A",
            f"{fifo_eat.tlb_hit_rate:.2%}",
            f"{lru_eat.tlb_hit_rate:.2%}",
        ),
        (
            "Page Fault Rate",
            f"{fifo_eat.page_fault_rate:.2%}",
            f"{fifo_eat.page_fault_rate:.2%}",
            f"{lru_eat.page_fault_rate:.2%}",
        ),
        (
            "Saved Time",
            "0.00 ns",
            f"{fifo_eat.saved_time_ns:.2f} ns",
            f"{lru_eat.saved_time_ns:.2f} ns",
        ),
        (
            "Latency Reduction",
            "0.00%",
            f"{fifo_eat.latency_reduction:.2f}%",
            f"{lru_eat.latency_reduction:.2f}%",
        ),
        (
            "Speedup",
            "1.0000x",
            f"{fifo_eat.speedup:.4f}x",
            f"{lru_eat.speedup:.4f}x",
        ),
    ]

    for name, first, second, third in metrics:

        lines.append(
            f"{name:<25} | "
            f"{first:>14} | "
            f"{second:>14} | "
            f"{third:>14}"
        )

    lines.extend([
        "",
        "BEST CONFIGURATION",
        f"Best configuration: {best}",
        f"Minimum EAT: {minimum_eat:.2f} ns",
        f"Maximum saved time: {maximum_saved:.2f} ns",

        "",
        "Note: Lower EAT is better.",
        "The no-TLB baseline uses the same RAM workload.",
        "All latency values are simulated.",

        "",
        tlb_report,
    ])

    return "\n".join(lines)
