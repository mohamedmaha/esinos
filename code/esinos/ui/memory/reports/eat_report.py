
"""Effective Access Time visualization and reporting for ESINOS.

This module provides plain-text and Rich-based reports for
theoretical and simulation-based memory latency analysis.

Available reports include:

    - Effective access time analysis.
    - Average latency contributions.
    - Individual memory access costs.
    - TLB break-even analysis.
    - No-TLB, FIFO, and LRU performance comparisons.
    - Responsive laboratory navigation.

All mathematical performance results remain delegated to the
EAT engine. Reporting operations do not modify simulation data.

Latency values are expressed in nanoseconds.
Probabilities are represented as fractions between zero and one.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.performance.eat_integration import evaluate_tlb_eat
from esinos.memory.performance.effective_access_time import EATResult
from esinos.memory.tlb.tlb_simulation import TLBSimulationResult
from esinos.ui.common.layout import metric_strip
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.memory.reports.tlb_report import render_tlb_comparison

if TYPE_CHECKING:
    from esinos.ui.memory.menus.eat_menu import (
        LatencyConfiguration,
        MemoryConfiguration,
    )


# ============================================================
# VISUAL CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
MAX_LATENCY_BAR_WIDTH = 72
MAX_PROBABILITY_BAR_WIDTH = 60

LOOKUP_COLOR = "#C084FC"
MEMORY_COLOR = "#60A5FA"
FAULT_COLOR = "#F87171"
BASELINE_COLOR = "#94A3B8"
GAIN_COLOR = "#2DD4BF"

LatencySegment = tuple[str, float, str]


# ============================================================
# SHARED REPORT UTILITIES
# ============================================================


def _ns(value: float) -> str:
    """Format a latency value in nanoseconds.

    Scientific notation or significant-digit formatting is
    used for extremely large or small nonzero values to
    preserve readability and meaningful precision.
    """
    magnitude = abs(value)

    if magnitude >= 1e7 or 0 < magnitude < 0.01:
        return f"{value:.6g} ns"

    return f"{value:.2f} ns"


def _outcome(result: EATResult) -> tuple[str, str]:
    """Return the performance outcome and its semantic style."""
    if result.saved_time_ns > 0:
        return "IMPROVEMENT", "success"

    if result.saved_time_ns < 0:
        return "SLOWDOWN", "error"

    return "BREAK-EVEN", "warning"


def _scaled_cells(
    value: float,
    total: float,
    width: int,
) -> int:
    """Convert a proportional value into terminal cells.

    The result is bounded to the available chart width.
    Non-positive totals produce an empty segment.
    """
    if total <= 0:
        return 0

    return max(
        0,
        min(width, round(value / total * width)),
    )


def _latency_bar_width(width: int) -> int:
    """Return the available width for latency charts."""
    return max(
        1,
        min(MAX_LATENCY_BAR_WIDTH, width - 4),
    )


def latency_contributions(
    result: EATResult,
) -> tuple[LatencySegment, ...]:
    """Return the three average latency contributions.

    The EAT model combines:

        - TLB lookup latency.
        - Average physical memory access latency.
        - Average additional page fault penalty.

    Their sum corresponds to the effective access time
    with a TLB, subject to floating-point precision.
    """
    return (
        (
            "TLB lookup",
            result.tlb_lookup_ns,
            LOOKUP_COLOR,
        ),
        (
            "Memory accesses",
            (2 - result.tlb_hit_rate) * result.memory_access_ns,
            MEMORY_COLOR,
        ),
        (
            "Page fault penalty",
            result.average_fault_penalty_ns,
            FAULT_COLOR,
        ),
    )


# ============================================================
# PLAIN-TEXT EFFECTIVE ACCESS TIME REPORT
# ============================================================


def render_eat_report(result: EATResult) -> str:
    """Render a complete effective access time report.

    The report includes latency configuration, probabilities,
    individual access costs, average contributions, performance
    statistics, and mathematical model assumptions.

    Raises:
        TypeError: If result is not an EATResult instance.
    """
    if not isinstance(result, EATResult):
        raise TypeError("result must be an EATResult")

    status, _ = _outcome(result)

    lookup, memory, fault = latency_contributions(result)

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
        f"TLB Contribution: {lookup[1]:.2f} ns",
        f"Memory Contribution: {memory[1]:.2f} ns",
        f"Fault Contribution: {fault[1]:.2f} ns",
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


# ============================================================
# SHARED COMPARISON UTILITIES
# ============================================================


def _evaluate_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float,
) -> tuple[EATResult, EATResult]:
    """Evaluate both TLB policies using identical latency parameters."""
    latencies = {
        "memory_access_ns": memory_access_ns,
        "tlb_lookup_ns": tlb_lookup_ns,
        "page_fault_penalty_ns": page_fault_penalty_ns,
    }

    return (
        evaluate_tlb_eat(fifo, **latencies),
        evaluate_tlb_eat(lru, **latencies),
    )


def _comparison_gains(
    fifo: EATResult,
    lru: EATResult,
) -> dict[str, float]:
    """Return the stable saved-time value for each configuration."""
    return {
        "No TLB": 0.0,
        "TLB FIFO": fifo.saved_time_ns,
        "TLB LRU": lru.saved_time_ns,
    }


def _comparison_summary(
    fifo: EATResult,
    lru: EATResult,
    gains: dict[str, float],
) -> tuple[tuple[str, ...], float, float]:
    """Return the winning configurations, minimum EAT, and best gain.

    Winners are selected using stable saved-time values instead
    of subtracting potentially large effective access times.

    Every configuration tied for the maximum gain is preserved.
    """
    maximum_saved = max(gains.values())

    winners = tuple(
        name
        for name, gain in gains.items()
        if gain == maximum_saved
    )

    minimum_eat = min(
        fifo.eat_without_tlb_ns,
        fifo.eat_with_tlb_ns,
        lru.eat_with_tlb_ns,
    )

    return winners, minimum_eat, maximum_saved


def _comparison_rows(
    fifo: EATResult,
    lru: EATResult,
    *,
    visual: bool = False,
) -> tuple[tuple[str, str, str, str], ...]:
    """Build the shared performance comparison metrics.

    The historical plain-text formatting and adaptive visual
    formatting are preserved independently.
    """
    def format_ns(value: float) -> str:
        if visual:
            return _ns(value)

        return f"{value:.2f} ns"

    return (
        (
            "Effective Access Time",
            format_ns(fifo.eat_without_tlb_ns),
            format_ns(fifo.eat_with_tlb_ns),
            format_ns(lru.eat_with_tlb_ns),
        ),
        (
            "TLB Hit Rate",
            "-" if visual else "N/A",
            f"{fifo.tlb_hit_rate:.2%}",
            f"{lru.tlb_hit_rate:.2%}",
        ),
        (
            "Page Fault Rate",
            f"{fifo.page_fault_rate:.2%}",
            f"{fifo.page_fault_rate:.2%}",
            f"{lru.page_fault_rate:.2%}",
        ),
        (
            "Saved Time",
            format_ns(0),
            format_ns(fifo.saved_time_ns),
            format_ns(lru.saved_time_ns),
        ),
        (
            "Latency Reduction",
            "0.00%",
            f"{fifo.latency_reduction:.2f}%",
            f"{lru.latency_reduction:.2f}%",
        ),
        (
            "Speedup",
            "1.0000x",
            f"{fifo.speedup:.4f}x",
            f"{lru.speedup:.4f}x",
        ),
    )


# ============================================================
# PLAIN-TEXT PERFORMANCE COMPARISON
# ============================================================


def render_eat_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float = 0.0,
) -> str:
    """Compare EAT without a TLB and with FIFO or LRU policies.

    The original TLB comparison validates the workloads and
    provides the detailed cache performance report.

    The same RAM workload is used for all three configurations.
    """
    tlb_report = render_tlb_comparison(fifo, lru)

    fifo_eat, lru_eat = _evaluate_comparison(
        fifo,
        lru,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )

    # Preserve the original validation order in plain-text mode.
    if fifo.memory.page_faults != lru.memory.page_faults:
        raise ValueError(
            "simulations have inconsistent RAM statistics"
        )

    gains = _comparison_gains(fifo_eat, lru_eat)

    winners, minimum_eat, maximum_saved = _comparison_summary(
        fifo_eat,
        lru_eat,
        gains,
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
        f"{'Metric':<25} | {'No TLB':>14} | "
        f"{'TLB FIFO':>14} | {'TLB LRU':>14}",
        "-" * 84,
    ]

    for name, first, second, third in _comparison_rows(
        fifo_eat,
        lru_eat,
    ):
        lines.append(
            f"{name:<25} | "
            f"{first:>14} | "
            f"{second:>14} | "
            f"{third:>14}"
        )

    lines.extend(
        [
            "",
            "BEST CONFIGURATION",
            "Best configuration: " + " / ".join(winners),
            f"Minimum EAT: {minimum_eat:.2f} ns",
            f"Maximum saved time: {maximum_saved:.2f} ns",
            "",
            "Note: Lower EAT is better.",
            "The no-TLB baseline uses the same RAM workload.",
            "All latency values are simulated.",
            "",
            tlb_report,
        ]
    )

    return "\n".join(lines)


# ============================================================
# SHARED VISUAL COMPONENTS
# ============================================================


def _eat_table(*headers: str) -> Table:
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


def _eat_header(
    title: str,
    subtitle: str,
    context: str,
) -> Group:
    """Build a consistent memory performance report header."""
    return Group(
        breadcrumb("Memory Management", context),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _proportional_bar(
    filled: int,
    width: int,
    color: str,
) -> Text:
    """Build a proportional bar with a neutral unfilled region."""
    bar = Text(no_wrap=True)

    bar.append("█" * filled, style=color)

    bar.append(
        "░" * (width - filled),
        style="border",
    )

    return bar


# ============================================================
# LATENCY COMPARISON CHART
# ============================================================


def build_latency_chart(
    configurations: Iterable[LatencySegment],
    *,
    width: int = 100,
) -> Group | Text:
    """Render separate latency bars using a common scale.

    The largest latency defines the chart's maximum scale.
    Shorter bars represent lower effective access times.
    """
    configurations = tuple(configurations)

    if not configurations:
        return Text("No configurations.", style="muted")

    maximum = max(
        value for _, value, _ in configurations
    )

    bar_width = _latency_bar_width(width)

    elements: list[RenderableType] = []

    for label, value, color in configurations:
        if elements:
            elements.append(Text(""))

        heading = Text()

        heading.append(label, style=color)
        heading.append("  /  ", style="muted")
        heading.append(_ns(value), style=color)

        filled = _scaled_cells(
            value,
            maximum,
            bar_width,
        )

        elements.extend(
            [
                heading,
                _proportional_bar(
                    filled,
                    bar_width,
                    color,
                ),
            ]
        )

    elements.append(
        Text(
            "Common scale / Lower latency is better.",
            style="muted",
        )
    )

    return Group(*elements)


# ============================================================
# AVERAGE LATENCY BREAKDOWN
# ============================================================


def build_latency_breakdown(
    result: EATResult,
    *,
    width: int = 100,
) -> Group:
    """Display the average latency contributions and their shares.

    Cumulative boundaries are used to reduce chart rounding
    inconsistencies between consecutive segments.
    """
    contributions = latency_contributions(result)
    total = result.eat_with_tlb_ns

    bar_width = _latency_bar_width(width)

    bar = Text(no_wrap=True)

    table = _eat_table(
        "Component",
        "Average cost",
        "Share",
    )

    cumulative = 0.0
    previous = 0

    for label, value, color in contributions:
        cumulative += value

        position = _scaled_cells(
            cumulative,
            total,
            bar_width,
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


# ============================================================
# INDIVIDUAL ACCESS COSTS
# ============================================================


def build_access_costs(result: EATResult) -> Group:
    """Display probabilities and costs for each memory access path.

    The weighted costs correspond to the probability of each
    access path multiplied by its individual latency.
    """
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


# ============================================================
# PROBABILITY VISUALIZATION
# ============================================================


def _probability_bar(
    label: str,
    probability: float,
    color: str,
    width: int,
) -> Group:
    """Display a probability on a common zero-to-one scale.

    Values above one are explicitly identified as outside
    the probability scale instead of being displayed as 100%.
    """
    heading = Text(
        f"{label}: {probability:.2%}",
        style=color,
    )

    if probability > 1:
        return Group(
            heading,
            Text(
                "Outside the 0-100% scale.",
                style="warning",
            ),
        )

    filled = _scaled_cells(
        probability,
        1,
        width,
    )

    return Group(
        heading,
        _proportional_bar(
            filled,
            width,
            color,
        ),
    )


# ============================================================
# BREAK-EVEN ANALYSIS
# ============================================================


def build_break_even(
    result: EATResult,
    *,
    width: int = 100,
) -> Group:
    """Analyze the minimum TLB hit rate required for improvement.

    The theoretical break-even threshold is t / m, where t
    is the TLB lookup latency and m is the RAM access latency.

    The maximum feasible TLB hit rate is constrained by
    the page fault probability.
    """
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

    # Both bars use the same probability scale.
    scale_width = max(
        10,
        min(MAX_PROBABILITY_BAR_WIDTH, width - 8),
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
        _probability_bar(
            "Required threshold",
            threshold,
            "warning",
            scale_width,
        ),
        Text(""),
        _probability_bar(
            "Observed hit rate",
            current,
            style,
            scale_width,
        ),
        Text(""),
        feasibility,
        Text(""),
        Text(
            f"Performance status: {status}",
            style=style,
        ),
    )


# ============================================================
# MATHEMATICAL MODEL PANEL
# ============================================================


def _build_formula(
    result: EATResult,
    style: str,
) -> Panel:
    """Display the EAT formula and its numerical substitution."""
    return Panel(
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


# ============================================================
# COMPLETE EFFECTIVE ACCESS TIME DASHBOARD
# ============================================================


def build_visual_eat_report(
    result: EATResult,
    *,
    width: int = 100,
    simulation: TLBSimulationResult | None = None,
) -> Constrain:
    """Build a complete responsive effective access time dashboard.

    The report supports theoretical calculations and results
    obtained from actual ESINOS memory simulations.

    It includes performance metrics, comparative latency bars,
    average latency contributions, access costs, the mathematical
    model, break-even analysis, and model assumptions.
    """
    if not isinstance(result, EATResult):
        raise TypeError("Invalid EAT result.")

    width = min(width, MAX_RENDER_WIDTH)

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
            ("Fault Penalty", _ns(result.page_fault_penalty_ns)),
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

    formula = _build_formula(result, style)

    elements: list[RenderableType] = [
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

    # Include workload statistics for simulation-based reports.
    if simulation is not None:
        elements.extend(
            [
                Text(
                    f"TLB hits: {simulation.tlb_hits}"
                    f" / Page faults: {simulation.memory.page_faults}",
                    style="muted",
                ),
                Text(""),
            ]
        )

    elements.extend(
        [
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
                result,
                width=width,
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
                result,
                width=width,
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
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# VISUAL COMPARISON VALIDATION
# ============================================================


def _workload(
    simulation: TLBSimulationResult,
) -> tuple[str, int, int, int, int, tuple[int, ...]]:
    """Return the parameters that identify a TLB workload."""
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


def _validate_visual_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
) -> None:
    """Validate FIFO and LRU simulations before visual comparison.

    Both simulations must share the same workload and produce
    consistent RAM page fault counts.

    Historical visual comparison errors are preserved.
    """
    for simulation in (fifo, lru):
        if not isinstance(simulation, TLBSimulationResult):
            raise TypeError("Invalid TLB simulation.")

    if (fifo.tlb_strategy, lru.tlb_strategy) != ("FIFO", "LRU"):
        raise ValueError("Expected FIFO and LRU results.")

    if _workload(fifo) != _workload(lru):
        raise ValueError("Results must use the same workload.")

    if fifo.memory.page_faults != lru.memory.page_faults:
        raise ValueError("Inconsistent RAM statistics.")


# ============================================================
# PERFORMANCE COMPARISON MATRIX
# ============================================================


def _build_comparison_table(
    fifo: EATResult,
    lru: EATResult,
    gains: dict[str, float],
    winners: tuple[str, ...],
) -> Table:
    """Build the visual performance matrix.

    Winning configurations are highlighted in green.
    Configurations slower than the no-TLB baseline are
    highlighted in red for performance-related metrics.
    """
    table = _eat_table(
        "Metric",
        "No TLB",
        "FIFO",
        "LRU",
    )

    names = tuple(gains)

    performance_metrics = (
        "Effective Access Time",
        "Saved Time",
        "Latency Reduction",
        "Speedup",
    )

    for label, *values in _comparison_rows(
        fifo,
        lru,
        visual=True,
    ):
        cells = [Text(label)]

        for name, value in zip(
            names,
            values,
            strict=True,
        ):
            style = ""

            if label in performance_metrics:
                if name in winners:
                    style = "success"

                elif gains[name] < 0:
                    style = "error"

            cells.append(
                Text(value, style=style)
            )

        table.add_row(*cells)

    return table


# ============================================================
# COMPLETE EAT PERFORMANCE COMPARISON
# ============================================================


def build_visual_eat_comparison(
    fifo: TLBSimulationResult,
    lru: TLBSimulationResult,
    *,
    memory_access_ns: float,
    tlb_lookup_ns: float,
    page_fault_penalty_ns: float = 0.0,
    width: int = 100,
) -> Constrain:
    """Compare no-TLB, FIFO, and LRU memory performance.

    All configurations use the same RAM workload and latency
    parameters. The comparison highlights the best effective
    access time while preserving tied configurations.

    FIFO and LRU latency breakdowns remain independently
    available for detailed analysis.
    """
    _validate_visual_comparison(fifo, lru)

    fifo_eat, lru_eat = _evaluate_comparison(
        fifo,
        lru,
        memory_access_ns=memory_access_ns,
        tlb_lookup_ns=tlb_lookup_ns,
        page_fault_penalty_ns=page_fault_penalty_ns,
    )

    gains = _comparison_gains(
        fifo_eat,
        lru_eat,
    )

    winners, minimum, maximum_saved = _comparison_summary(
        fifo_eat,
        lru_eat,
        gains,
    )

    configurations = (
        (
            "No TLB",
            fifo_eat.eat_without_tlb_ns,
            BASELINE_COLOR,
        ),
        (
            "TLB FIFO",
            fifo_eat.eat_with_tlb_ns,
            MEMORY_COLOR,
        ),
        (
            "TLB LRU",
            lru_eat.eat_with_tlb_ns,
            GAIN_COLOR,
        ),
    )

    table = _build_comparison_table(
        fifo_eat,
        lru_eat,
        gains,
        winners,
    )

    width = min(width, MAX_RENDER_WIDTH)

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
            build_latency_breakdown(
                fifo_eat,
                width=width,
            ),
            Text(""),
            Text(""),
            section_title(
                "05 / LRU LATENCY BREAKDOWN",
                style="memory",
            ),
            build_latency_breakdown(
                lru_eat,
                width=width,
            ),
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


# ============================================================
# EAT LABORATORY NAVIGATION
# ============================================================


def build_eat_navigation(
    memory: MemoryConfiguration | None,
    latencies: LatencyConfiguration,
    *,
    width: int = 100,
) -> Constrain:
    """Build the memory performance laboratory navigation dashboard.

    Latency parameters are always displayed.
    Memory configuration is displayed only after a simulation
    workload has been configured.
    """
    width = min(width, MAX_RENDER_WIDTH)

    elements: list[RenderableType] = [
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
        elements.extend(
            [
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
            ]
        )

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

    elements.extend(
        [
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
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )
