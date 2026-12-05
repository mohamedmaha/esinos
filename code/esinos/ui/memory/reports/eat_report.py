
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


LOOKUP_COLOR = "#C084FC"
MEMORY_COLOR = "#60A5FA"
FAULT_COLOR = "#F87171"
BASELINE_COLOR = "#94A3B8"
GAIN_COLOR = "#2DD4BF"


def _eat_table(*headers):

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


def _eat_header(title, subtitle, context):

    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _ns(value):

    magnitude = abs(value)

    if magnitude >= 1e7 or 0 < magnitude < 0.01:
        return f"{value:.6g} ns"

    return f"{value:.2f} ns"


def _outcome(result):

    if result.saved_time_ns > 0:
        return "IMPROVEMENT", "success"

    if result.saved_time_ns < 0:
        return "SLOWDOWN", "error"

    return "BREAK-EVEN", "warning"


def _scaled_cells(value, total, width):

    if total <= 0:
        return 0

    return max(
        0,
        min(width, round(value / total * width)),
    )


# ==================================================
# 3. LATENCY COMPARISON CHART
# ==================================================

def build_latency_chart(configurations, *, width=100):
    """Render separated bars using one common scale."""

    configurations = tuple(configurations)

    if not configurations:
        return Text("No configurations.", style="muted")

    maximum = max(
        value for _, value, _ in configurations
    )

    bar_width = max(1, min(72, width - 4))

    elements = []

    for label, value, color in configurations:

        if elements:
            elements.append(Text(""))

        heading = Text()
        heading.append(label, style=color)
        heading.append("  /  ", style="muted")
        heading.append(_ns(value), style=color)

        filled = _scaled_cells(
            value, maximum, bar_width
        )

        bar = Text(no_wrap=True)

        bar.append("█" * filled, style=color)

        bar.append(
            "░" * (bar_width - filled),
            style="border",
        )

        elements.extend([heading, bar])

    elements.append(
        Text(
            "Common scale / Lower latency is better.",
            style="muted",
        )
    )

    return Group(*elements)


# ==================================================
# 4. EXACT LATENCY CONTRIBUTIONS
# ==================================================

def latency_contributions(result):

    return (
        (
            "TLB lookup",
            result.tlb_lookup_ns,
            LOOKUP_COLOR,
        ),
        (
            "Memory accesses",
            (2 - result.tlb_hit_rate)
            * result.memory_access_ns,
            MEMORY_COLOR,
        ),
        (
            "Page fault penalty",
            result.average_fault_penalty_ns,
            FAULT_COLOR,
        ),
    )


def build_latency_breakdown(result, *, width=100):

    contributions = latency_contributions(result)

    total = result.eat_with_tlb_ns

    bar_width = max(1, min(72, width - 4))

    bar = Text(no_wrap=True)

    table = _eat_table(
        "Component", "Average cost", "Share"
    )

    cumulative = 0.0
    previous = 0

    for label, value, color in contributions:

        cumulative += value

        position = _scaled_cells(
            cumulative, total, bar_width
        )

        bar.append(
            "█" * max(0, position - previous),
            style=color,
        )

        previous = position

        table.add_row(
            Text(label, style=color),
            Text(_ns(value)),
            Text(f"{value / total:.2%}"),
        )

    table.add_row(
        Text("TOTAL", style="memory"),
        Text(_ns(total), style="memory"),
        Text("100.00%", style="memory"),
    )

    return Group(
        bar,
        Text(""),
        table,
    )


# ==================================================
# 5. ACCESS PATH ANALYSIS
# ==================================================

def build_access_costs(result):

    table = _eat_table(
        "Access path",
        "Probability",
        "Access cost",
        "Weighted cost",
    )

    paths = (
        (
            "TLB Hit",
            result.tlb_hit_rate,
            result.tlb_hit_cost_ns,
            "success",
        ),
        (
            "Resident Miss",
            result.resident_page_miss_rate,
            result.tlb_miss_cost_ns,
            "warning",
        ),
        (
            "Page Fault",
            result.page_fault_rate,
            result.page_fault_cost_ns,
            "error",
        ),
    )

    for label, probability, cost, style in paths:

        table.add_row(
            Text(label, style=style),
            Text(f"{probability:.2%}"),
            Text(_ns(cost)),
            Text(_ns(probability * cost)),
        )

    return Group(
        table,
        Text(
            "Resident miss: TLB miss without a page fault.",
            style="muted",
        ),
        Text(
            "Weighted costs sum to the effective access time.",
            style="muted",
        ),
    )


# ==================================================
# 6. BREAK-EVEN ANALYSIS
# ==================================================

def build_break_even(result, *, width=100):

    threshold = (
        result.tlb_lookup_ns
        / result.memory_access_ns
    )

    current = result.tlb_hit_rate

    maximum = 1 - result.page_fault_rate

    status, style = _outcome(result)

    table = _eat_table("Indicator", "Value")

    table.add_row(
        Text("Break-even hit rate"),
        Text(f"{threshold:.2%}", style="warning"),
    )

    table.add_row(
        Text("Current hit rate"),
        Text(f"{current:.2%}", style=style),
    )

    table.add_row(
        Text("Maximum feasible hit rate"),
        Text(f"{maximum:.2%}"),
    )

    table.add_row(
        Text("Margin vs threshold"),
        Text(
            f"{(current - threshold) * 100:+.2f} pp",
            style=style,
        ),
    )

    # All marks use one probability scale: 0 to 100%.

    scale_width = max(10, min(60, width - 8))

    def probability_bar(label, probability, color):

        if probability > 1:

            return Group(
                Text(
                    f"{label}: {probability:.2%}",
                    style=color,
                ),
                Text(
                    "Outside the 0-100% scale.",
                    style="warning",
                ),
            )

        filled = _scaled_cells(
            probability, 1, scale_width
        )

        bar = Text(no_wrap=True)

        bar.append("█" * filled, style=color)

        bar.append(
            "░" * (scale_width - filled),
            style="border",
        )

        return Group(
            Text(
                f"{label}: {probability:.2%}",
                style=color,
            ),
            bar,
        )

    if threshold > maximum:

        feasibility = status_message(
            "Break-even threshold is unreachable "
            "at the current page fault rate.",
            level="warning",
        )

    elif threshold == maximum:

        feasibility = status_message(
            "Break-even is possible, "
            "but strict improvement is not.",
            level="warning",
        )

    else:

        feasibility = Text(
            "Strict improvement requires h > t / m.",
            style="muted",
        )

    return Group(
        table,
        Text(""),
        probability_bar(
            "Required threshold",
            threshold,
            "warning",
        ),
        Text(""),
        probability_bar(
            "Observed hit rate",
            current,
            style,
        ),
        Text(""),
        feasibility,
        Text(""),
        Text(
            f"Performance status: {status}",
            style=style,
        ),
    )


# ==================================================
# 7. COMPLETE EAT DASHBOARD
# ==================================================

def build_visual_eat_report(
    result,
    *,
    width=100,
    simulation=None,
):

    if not isinstance(result, EATResult):
        raise TypeError("Invalid EAT result.")

    width = min(width, 112)

    status, style = _outcome(result)

    subtitle = "Theoretical latency model"

    if simulation is not None:

        subtitle = (
            f"RAM {simulation.memory.strategy}"
            f" / TLB {simulation.tlb_strategy}"
            f" / {simulation.total_accesses} accesses"
        )

    configuration = metric_strip(
        [
            ("Memory Access", _ns(result.memory_access_ns)),
            ("TLB Lookup", _ns(result.tlb_lookup_ns)),
            (
                "Fault Penalty",
                _ns(result.page_fault_penalty_ns),
            ),
        ],
        width=width,
        accent="memory",
    )

    performance = metric_strip(
        [
            ("Without TLB", _ns(result.eat_without_tlb_ns)),
            ("With TLB", _ns(result.eat_with_tlb_ns)),
            ("Time Saved", _ns(result.saved_time_ns)),
            ("Speedup", f"{result.speedup:.4f}x"),
        ],
        width=width,
        accent=style,
    )

    formula = Panel(
        Group(
            Text(
                "EAT = t + (2 - h) * m + p * F",
                style="memory",
                justify="center",
            ),
            Text(
                f"{result.tlb_lookup_ns:g}"
                f" + (2 - {result.tlb_hit_rate:.8g})"
                f" * {result.memory_access_ns:g}"
                f" + {result.page_fault_rate:.8g}"
                f" * {result.page_fault_penalty_ns:g}",
                justify="center",
            ),
            Text(
                "= " + _ns(result.eat_with_tlb_ns),
                style=style,
                justify="center",
            ),
        ),
        title=Text("EAT MODEL", style="memory"),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )

    elements = [
        _eat_header(
            "Effective Access Time Analytics",
            subtitle,
            "Effective Access Time",
        ),
        Text(""),
        configuration,
        Text(""),
        performance,
        Text(""),
    ]

    if simulation is not None:

        elements.extend([
            Text(
                f"TLB hits: {simulation.tlb_hits}"
                f" / Page faults: {simulation.memory.page_faults}",
                style="muted",
            ),
            Text(""),
        ])

    elements.extend([
        section_title(
            "01 / LATENCY COMPARISON",
            style="memory",
        ),
        build_latency_chart(
            (
                (
                    "Without TLB",
                    result.eat_without_tlb_ns,
                    BASELINE_COLOR,
                ),
                (
                    "With TLB",
                    result.eat_with_tlb_ns,
                    GAIN_COLOR,
                ),
            ),
            width=width,
        ),
        Text(""),
        Text(
            f"Latency reduction: {result.latency_reduction:.2f}%",
            style=style,
        ),
        Text(""),
        section_title(
            "02 / AVERAGE LATENCY BREAKDOWN",
            style="memory",
        ),
        build_latency_breakdown(
            result, width=width
        ),
        Text(""),
        section_title(
            "03 / INDIVIDUAL ACCESS COSTS",
            style="memory",
        ),
        build_access_costs(result),
        Text(""),
        formula,
        Text(""),
        section_title(
            "04 / BREAK-EVEN ANALYSIS",
            style="memory",
        ),
        build_break_even(
            result, width=width
        ),
        Text(""),
        section_title(
            "05 / MODEL ASSUMPTIONS",
            style="memory",
        ),
        Text(
            "Single-level page table\n"
            "Sequential TLB and memory accesses\n"
            "Constant latencies and additional fault penalty\n"
            "Simulated rather than measured hardware latency",
            style="muted",
        ),
        Text(""),
        status_message(
            f"{status} - Analysis completed.",
            level=style,
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 8. COMPARISON: NO TLB VS FIFO VS LRU
# ==================================================

def build_visual_eat_comparison(
    fifo,
    lru,
    *,
    memory_access_ns,
    tlb_lookup_ns,
    page_fault_penalty_ns=0.0,
    width=100,
):

    # Apply the same workload constraints
    # as the historical comparison.

    for simulation in (fifo, lru):

        if not isinstance(simulation, TLBSimulationResult):
            raise TypeError("Invalid TLB simulation.")

    if (fifo.tlb_strategy, lru.tlb_strategy) != ("FIFO", "LRU"):
        raise ValueError("Expected FIFO and LRU results.")

    def workload(simulation):

        memory = simulation.memory

        return (
            memory.strategy,
            memory.page_count,
            memory.frame_count,
            memory.page_size,
            simulation.tlb_capacity,
            tuple(
                access.translation.logical_address
                for access in memory.accesses
            ),
        )

    if workload(fifo) != workload(lru):
        raise ValueError("Results must use the same workload.")

    if fifo.memory.page_faults != lru.memory.page_faults:
        raise ValueError("Inconsistent RAM statistics.")

    latencies = {
        "memory_access_ns": memory_access_ns,
        "tlb_lookup_ns": tlb_lookup_ns,
        "page_fault_penalty_ns": page_fault_penalty_ns,
    }

    # Use the existing mathematical engine.

    f = evaluate_tlb_eat(fifo, **latencies)
    l = evaluate_tlb_eat(lru, **latencies)

    baseline = f.eat_without_tlb_ns

    configurations = (
        ("No TLB", baseline, BASELINE_COLOR),
        ("TLB FIFO", f.eat_with_tlb_ns, MEMORY_COLOR),
        ("TLB LRU", l.eat_with_tlb_ns, GAIN_COLOR),
    )

    # Compare stable saved-time values instead of
    # subtracting two potentially large latencies.

    gains = {
        "No TLB": 0.0,
        "TLB FIFO": f.saved_time_ns,
        "TLB LRU": l.saved_time_ns,
    }

    maximum_saved = max(gains.values())

    winners = tuple(
        name for name, gain in gains.items()
        if gain == maximum_saved
    )

    minimum = min(
        latency for _, latency, _ in configurations
    )

    table = _eat_table(
        "Metric", "No TLB", "FIFO", "LRU"
    )

    rows = (
        (
            "Effective Access Time",
            _ns(baseline),
            _ns(f.eat_with_tlb_ns),
            _ns(l.eat_with_tlb_ns),
        ),
        (
            "TLB Hit Rate",
            "-",
            f"{f.tlb_hit_rate:.2%}",
            f"{l.tlb_hit_rate:.2%}",
        ),
        (
            "Page Fault Rate",
            f"{f.page_fault_rate:.2%}",
            f"{f.page_fault_rate:.2%}",
            f"{l.page_fault_rate:.2%}",
        ),
        (
            "Saved Time",
            _ns(0),
            _ns(f.saved_time_ns),
            _ns(l.saved_time_ns),
        ),
        (
            "Latency Reduction",
            "0.00%",
            f"{f.latency_reduction:.2f}%",
            f"{l.latency_reduction:.2f}%",
        ),
        (
            "Speedup",
            "1.0000x",
            f"{f.speedup:.4f}x",
            f"{l.speedup:.4f}x",
        ),
    )

    names = tuple(gains)

    for label, *values in rows:

        cells = [Text(label)]

        for name, value in zip(names, values):

            style = ""

            if label in (
                "Effective Access Time",
                "Saved Time",
                "Latency Reduction",
                "Speedup",
            ):

                if name in winners:
                    style = "success"
                elif gains[name] < 0:
                    style = "error"

            cells.append(Text(value, style=style))

        table.add_row(*cells)

    width = min(width, 112)

    return Constrain(
        Group(
            _eat_header(
                "Memory Performance Comparison",
                f"Identical workload / RAM {fifo.memory.strategy}",
                "EAT Comparison",
            ),
            Text(""),
            metric_strip(
                [
                    ("Accesses", fifo.total_accesses),
                    ("Physical Frames", fifo.memory.frame_count),
                    ("TLB Capacity", fifo.tlb_capacity),
                    ("Page Faults", fifo.memory.page_faults),
                ],
                width=width,
                accent="memory",
            ),
            Text(""),
            Text(
                f"RAM: {_ns(memory_access_ns)}"
                f" / TLB: {_ns(tlb_lookup_ns)}"
                f" / Fault: {_ns(page_fault_penalty_ns)}",
                style="muted",
            ),
            Text(""),
            section_title(
                "01 / PERFORMANCE MATRIX",
                style="memory",
            ),
            table,
            Text(""),
            section_title(
                "02 / LATENCY COMPARISON",
                style="memory",
            ),
            build_latency_chart(
                configurations,
                width=width,
            ),
            Text(""),
            section_title(
                "03 / PERFORMANCE INSIGHTS",
                style="memory",
            ),
            Text(
                "Best configuration: " + " / ".join(winners),
                style="success",
            ),
            Text(
                f"Minimum EAT: {_ns(minimum)}",
                style="success",
            ),
            Text(
                f"Maximum saved time: {_ns(maximum_saved)}",
                style="success",
            ),
            Text(""),
            section_title(
                "04 / FIFO LATENCY BREAKDOWN",
                style="memory",
            ),
            build_latency_breakdown(f, width=width),
            Text(""),
            Text(""),
            section_title(
                "05 / LRU LATENCY BREAKDOWN",
                style="memory",
            ),
            build_latency_breakdown(l, width=width),
            Text(""),
            Text(
                "The no-TLB baseline uses the same RAM workload.",
                style="muted",
            ),
            Text(
                "All latency values are simulated.",
                style="muted",
            ),
        ),
        width=width,
    )


# ==================================================
# 9. EAT NAVIGATION DASHBOARD
# ==================================================

def build_eat_navigation(memory, latencies, *, width=100):

    width = min(width, 112)

    elements = [
        _eat_header(
            "Memory Performance Laboratory",
            "Theoretical and simulation-based latency analysis",
            "Performance",
        ),
        Text(""),
        metric_strip(
            [
                (
                    "Memory Access",
                    _ns(latencies["memory_access_ns"]),
                ),
                (
                    "TLB Lookup",
                    _ns(latencies["tlb_lookup_ns"]),
                ),
                (
                    "Fault Penalty",
                    _ns(latencies["page_fault_penalty_ns"]),
                ),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        section_title(
            "CURRENT MEMORY CONFIGURATION",
            style="memory",
        ),
    ]

    if memory is None:

        elements.append(
            Text(
                "Memory configuration not set. "
                "Simulation options will request it.",
                style="muted",
            )
        )

    else:

        elements.extend([
            metric_strip(
                [
                    ("Pages", memory["page_count"]),
                    ("Frames", memory["frame_count"]),
                    ("TLB Capacity", memory["tlb_capacity"]),
                    ("RAM Strategy", memory["ram_strategy"]),
                ],
                width=width,
                accent="memory",
            ),
            Text(
                f"Page size: {memory['page_size']} B"
                f" / Accesses: {len(memory['addresses'])}",
                style="muted",
            ),
            Text(
                "Addresses: "
                + " ".join(map(str, memory["addresses"])),
                overflow="fold",
            ),
        ])

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    operations = (
        (1, "Theoretical EAT Calculator"),
        (2, "FIFO TLB Performance"),
        (3, "LRU TLB Performance"),
        (4, "Compare Memory Performance"),
        (5, "Change Latency Configuration"),
        (6, "Change Memory Configuration"),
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

    elements.extend([
        Text(""),
        Panel(
            menu,
            title=Text(
                "PERFORMANCE OPERATIONS",
                style="memory",
            ),
            title_align="left",
            border_style="border",
            box=box.ROUNDED,
            padding=(0, 1),
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )
