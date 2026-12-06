
"""Page replacement visualization and performance reports for ESINOS.

This module provides plain-text and Rich-based reports for
FIFO, LRU, and Optimal page replacement simulations.

Available reports include:

    - Individual execution matrices and detailed frame traces.
    - Page hit and fault statistics.
    - Comparative algorithm performance.
    - Frame capacity analysis.
    - Belady anomaly detection.
    - Responsive laboratory navigation.

All reports are read-only. Replacement decisions and simulation
statistics remain delegated to the memory management engine.
"""

from collections.abc import Iterable, Sequence

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.replacement.replacement_comparison import (
    ReplacementComparison,
)
from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)
from esinos.ui.common.layout import metric_strip
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title


# ============================================================
# VISUAL CONFIGURATION
# ============================================================


MAX_RENDER_WIDTH = 112

MAX_MATRIX_FRAMES = 12
MAX_MATRIX_COLUMNS = 12

MAX_ACCESS_BAR_WIDTH = 72
MAX_COMPARISON_BAR_WIDTH = 60

ALGORITHM_COLORS = (
    "#60A5FA",
    "#C084FC",
    "#2DD4BF",
)

ALGORITHM_NAMES = {
    "FIFO": "First In First Out",
    "LRU": "Least Recently Used",
    "OPT": "Optimal Page Replacement",
    "OPTIMAL": "Optimal Page Replacement",
}


# ============================================================
# SHARED REPORT UTILITIES
# ============================================================


def _page_text(page: int | None) -> str:
    """Format a page number or an empty frame."""
    return "-" if page is None else str(page)


def _fifo_fault_change(
    previous: ReplacementComparison | None,
    current: ReplacementComparison,
) -> int | None:
    """Return the FIFO fault difference between adjacent capacities.

    Only consecutive frame capacities are compared.

    A positive difference indicates Belady's anomaly when both
    simulations use the same reference sequence.
    """
    if previous is None:
        return None

    if current.frame_count != previous.frame_count + 1:
        return None

    return (
        current.fifo.page_faults
        - previous.fifo.page_faults
    )


# ============================================================
# PLAIN-TEXT ALGORITHM COMPARISON
# ============================================================


def render_replacement_comparison(
    comparison: ReplacementComparison,
) -> str:
    """Render detailed page replacement comparison statistics.

    The report includes aggregate performance metrics,
    optimal performance analysis, and the complete execution
    timeline of every algorithm.

    Raises:
        TypeError: If comparison is not a ReplacementComparison.
    """
    if not isinstance(comparison, ReplacementComparison):
        raise TypeError(
            "comparison must be a ReplacementComparison"
        )

    lines = [
        "ESINOS | PAGE REPLACEMENT COMPARISON",
        "=" * 72,
        f"Frames: {comparison.frame_count}",
        f"References: {len(comparison.references)}",
        "",
        "REFERENCE STRING",
        " ".join(map(str, comparison.references)),
        "",
        "PERFORMANCE COMPARISON",
        f"{'Algorithm':<12} | "
        f"{'Faults':>7} | "
        f"{'Hits':>7} | "
        f"{'Fault Rate':>10} | "
        f"{'Hit Rate':>10}",
        "-" * 62,
    ]

    for result in comparison.results:
        lines.append(
            f"{result.algorithm:<12} | "
            f"{result.page_faults:>7} | "
            f"{result.page_hits:>7} | "
            f"{result.fault_rate:>9.2f}% | "
            f"{result.hit_rate:>9.2f}%"
        )

    lines.extend(
        [
            "",
            "OPTIMAL PERFORMANCE ANALYSIS",
            f"Minimum page faults: {comparison.minimum_faults}",
            "Best algorithms: "
            + " / ".join(comparison.best_algorithms),
        ]
    )

    for result in comparison.results:
        name = result.algorithm

        lines.append(
            f"{name}: "
            f"{comparison.extra_faults(name)} extra faults | "
            f"OPT reduction: "
            f"{comparison.optimal_reduction(name):.2f}%"
        )

    # Include the complete frame timeline of every algorithm.
    for result in comparison.results:
        lines.extend(
            [
                "",
                f"{result.algorithm} - FRAME TIMELINE",
                "-" * 60,
            ]
        )

        for step in result.steps:
            frames = " ".join(
                _page_text(page) for page in step.frames
            )

            status = "HIT" if step.hit else "FAULT"
            victim = _page_text(step.evicted_page)

            lines.append(
                f"{step.step_number:>3} | "
                f"Page {step.page} | "
                f"[{frames}] | "
                f"{status} | "
                f"Victim: {victim}"
            )

        lines.append(
            f"Replacements: {result.replacements}"
        )

    return "\n".join(lines)


# ============================================================
# PLAIN-TEXT FRAME CAPACITY ANALYSIS
# ============================================================


def render_capacity_comparison(
    comparisons: tuple[ReplacementComparison, ...],
) -> str:
    """Render page fault counts across physical frame capacities.

    Belady's anomaly is reported when increasing the capacity
    by one frame produces more FIFO page faults.

    Comparisons are evaluated in their supplied order and are
    expected to represent the same reference sequence.
    """
    lines = [
        "ESINOS | FRAME CAPACITY ANALYSIS",
        "=" * 45,
        "Frames | FIFO | LRU | OPT",
        "-" * 45,
    ]

    for comparison in comparisons:
        lines.append(
            f"{comparison.frame_count:>6} | "
            f"{comparison.fifo.page_faults:>4} | "
            f"{comparison.lru.page_faults:>3} | "
            f"{comparison.optimal.page_faults:>3}"
        )

    lines.extend(
        [
            "",
            "BELADY ANOMALY ANALYSIS",
        ]
    )

    previous = None
    anomaly_found = False

    for comparison in comparisons:
        change = _fifo_fault_change(
            previous,
            comparison,
        )

        if previous is not None and change is not None and change > 0:
            anomaly_found = True

            lines.append(
                "Belady anomaly detected: "
                f"{previous.frame_count} -> "
                f"{comparison.frame_count} frames, "
                f"{previous.fifo.page_faults} -> "
                f"{comparison.fifo.page_faults} faults."
            )

        previous = comparison

    if not anomaly_found:
        lines.append(
            "No Belady anomaly detected "
            "in the tested range."
        )

    return "\n".join(lines)


# ============================================================
# SHARED VISUAL COMPONENTS
# ============================================================


def _visual_header(
    title: str,
    subtitle: str,
    section: str,
) -> Group:
    """Build the shared memory laboratory report header."""
    return Group(
        breadcrumb("Memory Management", section),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _centered_table(*headers: str) -> Table:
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


def _outcome(
    step: PageReplacementStep,
    compact: bool = False,
) -> Text:
    """Return the styled hit or fault indicator for an access."""
    if step.hit:
        return Text(
            "H" if compact else "HIT",
            style="success",
        )

    return Text(
        "F" if compact else "FAULT",
        style="error",
    )


def _victim_text(step: PageReplacementStep) -> Text:
    """Display an evicted page or a muted placeholder."""
    return Text(
        _page_text(step.evicted_page),
        style=(
            "warning"
            if step.evicted_page is not None
            else "muted"
        ),
    )


# ============================================================
# EXECUTION MATRIX COMPONENTS
# ============================================================


def _frame_cell(
    step: PageReplacementStep,
    frame: int,
) -> Text:
    """Build one frame cell from a post-access memory snapshot.

    The accessed or updated frame is highlighted according
    to the hit or fault outcome.
    """
    page = step.frames[frame]

    if page is None:
        style = "muted"

    elif step.frame_number == frame:
        style = "success" if step.hit else "error"

    else:
        style = ""

    return Text(
        _page_text(page),
        style=style,
    )


def _build_matrix_chunk(
    steps: Sequence[PageReplacementStep],
    frame_count: int,
) -> Table:
    """Build an execution matrix for a consecutive group of accesses."""
    matrix = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
        pad_edge=False,
    )

    matrix.add_column(
        "Step",
        justify="center",
    )

    for step in steps:
        matrix.add_column(
            str(step.step_number),
            justify="center",
            overflow="fold",
        )

    matrix.add_row(
        Text("Reference", style="memory"),
        *[
            Text(str(step.page), style="memory")
            for step in steps
        ],
    )

    # Each frame value represents memory after the access.
    for frame in range(frame_count):
        matrix.add_row(
            Text(f"Frame {frame}", style="muted"),
            *[
                _frame_cell(step, frame)
                for step in steps
            ],
        )

    matrix.add_row(
        Text("Target", style="muted"),
        *[
            Text(f"F{step.frame_number}")
            for step in steps
        ],
    )

    matrix.add_row(
        Text("Outcome", style="memory"),
        *[
            _outcome(step, compact=True)
            for step in steps
        ],
    )

    matrix.add_row(
        Text("Evicted", style="warning"),
        *[
            _victim_text(step)
            for step in steps
        ],
    )

    return matrix


# ============================================================
# ADAPTIVE EXECUTION MATRIX
# ============================================================


def build_execution_matrix(
    result: PageReplacementResult,
    *,
    width: int = 100,
) -> Group | Text:
    """Display exact physical frame snapshots after every access.

    Small configurations use a horizontal execution matrix.

    Larger frame counts or long page identifiers use a
    detailed vertical trace to preserve the complete data.

    Raises:
        TypeError: If result is not a PageReplacementResult.
    """
    if not isinstance(result, PageReplacementResult):
        raise TypeError("Invalid replacement result.")

    width = min(width, MAX_RENDER_WIDTH)

    if not result.steps:
        return Text(
            "No references to display.",
            style="muted",
        )

    # Determine the longest identifier without storing a separate
    # collection containing every page reference and frame value.
    page_digits = max(
        (
            len(str(page))
            for step in result.steps
            for page in (step.page, *step.frames)
            if page is not None
        ),
        default=1,
    )

    digits = max(
        len(str(result.total_references)),
        page_digits,
        3,
    )

    if (
        result.frame_count > MAX_MATRIX_FRAMES
        or digits > width // 3
    ):
        return build_detailed_trace(
            result,
            width=width,
        )

    columns = max(
        1,
        min(
            MAX_MATRIX_COLUMNS,
            (width - 14) // (digits + 3),
        ),
    )

    elements: list[RenderableType] = []

    # Split long workloads into consecutive matrix sections.
    for start in range(0, len(result.steps), columns):
        steps = result.steps[start : start + columns]

        if elements:
            elements.append(Text(""))

        elements.extend(
            [
                Text(
                    f"Steps {steps[0].step_number}"
                    f"-{steps[-1].step_number}"
                    f" / {result.total_references}",
                    style="muted",
                ),
                _build_matrix_chunk(
                    steps,
                    result.frame_count,
                ),
            ]
        )

    elements.extend(
        [
            Text(""),
            Text.assemble(
                ("H = HIT", "success"),
                ("   |   ", "muted"),
                ("F = FAULT", "error"),
                ("   |   ", "muted"),
                ("- = empty / no eviction", "muted"),
            ),
            Text(
                "Highlighted frame: accessed or updated frame.",
                style="muted",
            ),
        ]
    )

    return Group(*elements)


# ============================================================
# LARGE CONFIGURATION FALLBACK
# ============================================================


def build_detailed_trace(
    result: PageReplacementResult,
    *,
    width: int = 100,
) -> Group:
    """Display complete frame snapshots in a vertical trace.

    Frame values remain in physical frame-index order.

    The width parameter is retained for compatibility.
    Rich determines the table's actual width during rendering.
    """
    trace = _centered_table(
        "Step",
        "Page",
        "Target",
        "Status",
        "Victim",
        "Frames after access",
    )

    for step in result.steps:
        snapshot = ", ".join(
            _page_text(page)
            for page in step.frames
        )

        trace.add_row(
            Text(str(step.step_number)),
            Text(str(step.page)),
            Text(f"F{step.frame_number}"),
            _outcome(step, compact=True),
            _victim_text(step),
            Text(
                "[" + snapshot + "]",
                overflow="fold",
            ),
        )

    return Group(
        Text(
            "Detailed trace mode",
            style="muted",
        ),
        Text(
            "Frame snapshots are listed in frame-index order.",
            style="muted",
        ),
        trace,
        Text(
            "H = HIT / F = FAULT / - = empty or no eviction",
            style="muted",
        ),
    )


# ============================================================
# ACCESS PERFORMANCE VISUALIZATION
# ============================================================


def build_access_bar(
    result: PageReplacementResult,
    *,
    width: int = 100,
) -> Group | Text:
    """Visualize the proportion of page hits and page faults."""
    bar_width = min(
        MAX_ACCESS_BAR_WIDTH,
        max(8, width - 8),
    )

    total = result.total_references

    if total == 0:
        return Text(
            "No accesses.",
            style="muted",
        )

    # Use integer arithmetic for nearest-cell rounding.
    hit_cells = (
        2 * result.page_hits * bar_width + total
    ) // (2 * total)

    fault_cells = bar_width - hit_cells

    bar = Text(
        no_wrap=True,
        overflow="crop",
    )

    bar.append(
        "█" * hit_cells,
        style="success",
    )

    bar.append(
        "█" * fault_cells,
        style="error",
    )

    details = Text()

    details.append(
        f"HITS {result.hit_rate:.2f}%",
        style="success",
    )

    details.append("   |   ", style="muted")

    details.append(
        f"FAULTS {result.fault_rate:.2f}%",
        style="error",
    )

    return Group(bar, details)


# ============================================================
# INDIVIDUAL REPLACEMENT DASHBOARD
# ============================================================


def build_visual_replacement(
    result: PageReplacementResult,
    *,
    width: int = 100,
) -> Constrain:
    """Build the complete individual page replacement dashboard.

    The report includes aggregate statistics, the execution
    matrix, access performance, and the final memory state.
    """
    if not isinstance(result, PageReplacementResult):
        raise TypeError("Invalid replacement result.")

    width = min(width, MAX_RENDER_WIDTH)

    title = ALGORITHM_NAMES.get(
        result.algorithm.upper(),
        result.algorithm,
    )

    metrics = metric_strip(
        [
            ("Page Faults", result.page_faults),
            ("Page Hits", result.page_hits),
            ("Replacements", result.replacements),
            ("Hit Rate", f"{result.hit_rate:.2f}%"),
        ],
        width=width,
        accent="memory",
    )

    final = ", ".join(
        _page_text(page)
        for page in result.final_frames
    )

    return Constrain(
        Group(
            _visual_header(
                title,
                f"{result.frame_count} physical frames"
                f" / {result.total_references} references",
                result.algorithm,
            ),
            Text(""),
            metrics,
            Text(""),
            section_title(
                "01 / EXECUTION MATRIX",
                style="memory",
            ),
            build_execution_matrix(
                result,
                width=width,
            ),
            Text(""),
            section_title(
                "02 / ACCESS PERFORMANCE",
                style="memory",
            ),
            build_access_bar(
                result,
                width=width,
            ),
            Text(""),
            section_title(
                "03 / FINAL MEMORY STATE",
                style="memory",
            ),
            Text(
                f"Final frames: [{final}]",
                overflow="fold",
            ),
            Text(
                "Frame values are listed in physical order.",
                style="muted",
            ),
            Text(""),
            status_message(
                "Simulation completed successfully.",
                level="success",
            ),
        ),
        width=width,
    )


# ============================================================
# ALGORITHM PERFORMANCE MATRIX
# ============================================================


def _build_performance_matrix(
    comparison: ReplacementComparison,
) -> Table:
    """Build the aggregate performance comparison table.

    Algorithms with the minimum fault count are highlighted.
    Replacement counts retain neutral styling.
    """
    results = comparison.results

    table = _centered_table(
        "Metric",
        *[result.algorithm for result in results],
    )

    metrics_rows = (
        ("Faults", "page_faults"),
        ("Hits", "page_hits"),
        ("Replacements", "replacements"),
        ("Hit Rate", "hit_rate"),
        ("Fault Rate", "fault_rate"),
    )

    for label, attribute in metrics_rows:
        row = [Text(label)]

        for result in results:
            value = getattr(result, attribute)

            display = (
                f"{value:.2f}%"
                if attribute.endswith("_rate")
                else str(value)
            )

            winner = (
                result.algorithm in comparison.best_algorithms
                and attribute != "replacements"
            )

            row.append(
                Text(
                    display,
                    style="success" if winner else "",
                )
            )

        table.add_row(*row)

    table.add_row(
        Text("Extra Faults"),
        *[
            Text(
                str(
                    comparison.extra_faults(
                        result.algorithm
                    )
                ),
                style=(
                    "success"
                    if result.algorithm in comparison.best_algorithms
                    else ""
                ),
            )
            for result in results
        ],
    )

    return table


# ============================================================
# COMMON-SCALE PAGE FAULT CHART
# ============================================================


def _build_fault_comparison(
    comparison: ReplacementComparison,
    width: int,
) -> Table:
    """Build proportional page fault bars using a common scale.

    Every algorithm uses the total reference count as the
    maximum scale, allowing a direct visual comparison.
    """
    chart = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    chart.add_column(width=8)
    chart.add_column(ratio=1)
    chart.add_column(justify="right")

    total = len(comparison.references)

    bar_width = min(
        MAX_COMPARISON_BAR_WIDTH,
        max(8, width - 24),
    )

    for index, result in enumerate(comparison.results):
        color = ALGORITHM_COLORS[index]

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
            Text(result.algorithm, style=color),
            bar,
            Text(str(result.page_faults)),
        )

    return chart


# ============================================================
# PERFORMANCE INSIGHTS
# ============================================================


def _build_performance_insights(
    comparison: ReplacementComparison,
) -> list[Text]:
    """Describe the optimal performance and additional faults."""
    winners = " / ".join(
        comparison.best_algorithms
    )

    insights = [
        Text(
            f"Minimum page faults: {comparison.minimum_faults}",
            style="success",
        ),
        Text(
            f"Best algorithms: {winners}",
            style="success",
        ),
    ]

    for result in comparison.results:
        insights.append(
            Text(
                f"{result.algorithm}: "
                f"{comparison.extra_faults(result.algorithm)}"
                " extra faults / "
                f"OPT reduction: "
                f"{comparison.optimal_reduction(result.algorithm):.2f}%"
            )
        )

    return insights


# ============================================================
# COMPLETE ALGORITHM COMPARISON DASHBOARD
# ============================================================


def build_visual_comparison(
    comparison: ReplacementComparison,
    *,
    width: int = 100,
) -> Constrain:
    """Build a complete visual comparison of FIFO, LRU, and OPT.

    The report includes aggregate metrics, proportional fault
    bars, performance insights, and complete execution matrices
    for all simulated algorithms.
    """
    if not isinstance(comparison, ReplacementComparison):
        raise TypeError("Invalid replacement comparison.")

    width = min(width, MAX_RENDER_WIDTH)

    metrics = metric_strip(
        [
            ("References", len(comparison.references)),
            ("Physical Frames", comparison.frame_count),
            ("Minimum Faults", comparison.minimum_faults),
        ],
        width=width,
        accent="memory",
    )

    elements: list[RenderableType] = [
        _visual_header(
            "Page Replacement Comparison",
            "Identical workload / FIFO, LRU and Optimal",
            "Comparison",
        ),
        Text(""),
        metrics,
        Text(""),
        Text(
            "References: "
            + " ".join(map(str, comparison.references)),
            style="muted",
        ),
        Text(""),
        section_title(
            "01 / PERFORMANCE MATRIX",
            style="memory",
        ),
        _build_performance_matrix(comparison),
        Text(""),
        section_title(
            "02 / PAGE FAULT COMPARISON",
            style="memory",
        ),
        _build_fault_comparison(
            comparison,
            width,
        ),
        Text(
            "All bars use the total reference count as scale.",
            style="muted",
        ),
        Text(""),
        section_title(
            "03 / PERFORMANCE INSIGHTS",
            style="memory",
        ),
        *_build_performance_insights(comparison),
        Text(""),
        Text(
            "Optimal uses future references as a theoretical benchmark.",
            style="muted",
        ),
    ]

    # Preserve every algorithm's complete execution matrix.
    for index, result in enumerate(
        comparison.results,
        start=4,
    ):
        elements.extend(
            [
                Text(""),
                Text(""),
                section_title(
                    f"{index:02} / {result.algorithm} EXECUTION MATRIX",
                    style="memory",
                ),
                build_execution_matrix(
                    result,
                    width=width,
                ),
            ]
        )

    elements.extend(
        [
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
# FRAME CAPACITY TABLE
# ============================================================


def _build_capacity_table(
    comparisons: Sequence[ReplacementComparison],
) -> tuple[Table, list[tuple[int, int, int, int]]]:
    """Build the capacity performance table and collect anomalies.

    Each anomaly records the previous capacity, current capacity,
    previous FIFO fault count, and current FIFO fault count.
    """
    table = _centered_table(
        "Frames",
        "FIFO",
        "LRU",
        "OPT",
        "FIFO Change",
    )

    anomalies: list[tuple[int, int, int, int]] = []

    previous = None

    for comparison in comparisons:
        change = _fifo_fault_change(
            previous,
            comparison,
        )

        anomaly = change is not None and change > 0

        if previous is not None and anomaly:
            anomalies.append(
                (
                    previous.frame_count,
                    comparison.frame_count,
                    previous.fifo.page_faults,
                    comparison.fifo.page_faults,
                )
            )

        table.add_row(
            Text(str(comparison.frame_count)),
            Text(
                str(comparison.fifo.page_faults),
                style="warning" if anomaly else "",
            ),
            Text(str(comparison.lru.page_faults)),
            Text(str(comparison.optimal.page_faults)),
            Text(
                "-" if change is None else f"{change:+d}",
                style=(
                    "warning"
                    if anomaly
                    else "success"
                    if change is not None and change < 0
                    else "muted"
                ),
            ),
        )

        previous = comparison

    return table, anomalies


# ============================================================
# BELADY ANOMALY PANEL
# ============================================================


def _build_anomaly_panel(
    first: int,
    second: int,
    before: int,
    after: int,
) -> Panel:
    """Describe a FIFO fault increase after adding one frame."""
    return Panel(
        Group(
            Text(
                f"FIFO: {first} -> {second} frames",
                style="warning",
            ),
            Text(
                f"{before} -> {after} faults",
                style="warning",
            ),
            Text(
                "Additional memory caused more page faults.",
                style="muted",
            ),
        ),
        title=Text(
            "BELADY ANOMALY DETECTED",
            style="warning",
        ),
        title_align="left",
        border_style="warning",
        box=box.ROUNDED,
        padding=(1, 1),
    )


# ============================================================
# COMPLETE FRAME CAPACITY DASHBOARD
# ============================================================


def build_visual_capacity(
    comparisons: Iterable[ReplacementComparison],
    *,
    width: int = 100,
) -> Constrain | Text:
    """Visualize page replacement performance across capacities.

    The report compares FIFO, LRU, and OPT fault counts and
    highlights Belady anomalies detected in FIFO simulations.

    Comparisons are expected to use an identical reference
    sequence and are processed in their supplied order.
    """
    width = min(width, MAX_RENDER_WIDTH)

    comparisons = tuple(comparisons)

    if not comparisons:
        return Text(
            "No capacities to analyze.",
            style="muted",
        )

    table, anomalies = _build_capacity_table(comparisons)

    elements: list[RenderableType] = [
        _visual_header(
            "Frame Capacity Analysis",
            "Page fault counts across memory capacities",
            "Capacity Analysis",
        ),
        Text(""),
        metric_strip(
            [
                (
                    "Minimum Frames",
                    min(c.frame_count for c in comparisons),
                ),
                (
                    "Maximum Frames",
                    max(c.frame_count for c in comparisons),
                ),
                ("FIFO Anomalies", len(anomalies)),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        section_title(
            "01 / CAPACITY PERFORMANCE",
            style="memory",
        ),
        table,
        Text(""),
        section_title(
            "02 / BELADY ANOMALY ANALYSIS",
            style="memory",
        ),
    ]

    if anomalies:
        for anomaly in anomalies:
            elements.append(
                _build_anomaly_panel(*anomaly)
            )

            elements.append(Text(""))

    else:
        elements.append(
            status_message(
                "No Belady anomaly detected in the tested range.",
                level="success",
            )
        )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# REPLACEMENT NAVIGATION DASHBOARD
# ============================================================


def build_replacement_navigation(
    references: Sequence[int],
    frame_count: int,
    *,
    width: int = 100,
) -> Constrain:
    """Build the page replacement laboratory navigation dashboard."""
    width = min(width, MAX_RENDER_WIDTH)

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    menu.add_column(
        width=4,
        no_wrap=True,
    )

    menu.add_column(ratio=1)

    operations = (
        (1, "FIFO Simulation"),
        (2, "LRU Simulation"),
        (3, "Optimal Simulation"),
        (4, "Compare All Algorithms"),
        (5, "Frame Capacity Analysis"),
        (6, "Change Configuration"),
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
            _visual_header(
                "Page Replacement Laboratory",
                "FIFO / LRU / Optimal",
                "Page Replacement",
            ),
            Text(""),
            metric_strip(
                [
                    ("References", len(references)),
                    ("Unique Pages", len(set(references))),
                    ("Physical Frames", frame_count),
                ],
                width=width,
                accent="memory",
            ),
            Text(""),
            section_title(
                "CONFIGURED REFERENCE STRING",
                style="memory",
            ),
            Text(
                "  ".join(map(str, references)),
                style="memory",
            ),
            Text(""),
            Panel(
                menu,
                title=Text(
                    "REPLACEMENT OPERATIONS",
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
