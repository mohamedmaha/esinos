
from esinos.memory.replacement.replacement_comparison import ReplacementComparison


def render_replacement_comparison(
    comparison: ReplacementComparison,
) -> str:
    """Render detailed page replacement statistics."""

    if not isinstance(
        comparison, ReplacementComparison
    ):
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
    ]

    lines.append(
        f"{'Algorithm':<12} | "
        f"{'Faults':>7} | "
        f"{'Hits':>7} | "
        f"{'Fault Rate':>10} | "
        f"{'Hit Rate':>10}"
    )

    lines.append("-" * 62)

    for result in comparison.results:

        lines.append(
            f"{result.algorithm:<12} | "
            f"{result.page_faults:>7} | "
            f"{result.page_hits:>7} | "
            f"{result.fault_rate:>9.2f}% | "
            f"{result.hit_rate:>9.2f}%"
        )

    lines.extend([
        "",
        "OPTIMAL PERFORMANCE ANALYSIS",
        f"Minimum page faults: {comparison.minimum_faults}",
        "Best algorithms: "
        + " / ".join(comparison.best_algorithms),
    ])

    for result in comparison.results:

        name = result.algorithm

        lines.append(
            f"{name}: "
            f"{comparison.extra_faults(name)} extra faults | "
            f"OPT reduction: "
            f"{comparison.optimal_reduction(name):.2f}%"
        )

    # Detailed timeline for each algorithm
    for result in comparison.results:

        lines.extend([
            "",
            f"{result.algorithm} - FRAME TIMELINE",
            "-" * 60,
        ])

        for step in result.steps:

            frames = " ".join(
                "-" if page is None else str(page)
                for page in step.frames
            )

            status = "HIT" if step.hit else "FAULT"

            victim = (
                "-"
                if step.evicted_page is None
                else str(step.evicted_page)
            )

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


def render_capacity_comparison(
    comparisons: tuple[ReplacementComparison, ...],
) -> str:
    """Render page fault counts across frame capacities."""

    lines = [
        "ESINOS | FRAME CAPACITY ANALYSIS",
        "=" * 45,
        "Frames | FIFO | LRU | OPT",
        "-" * 45,
    ]

    previous = None

    for comparison in comparisons:

        lines.append(
            f"{comparison.frame_count:>6} | "
            f"{comparison.fifo.page_faults:>4} | "
            f"{comparison.lru.page_faults:>3} | "
            f"{comparison.optimal.page_faults:>3}"
        )

    lines.extend([
        "",
        "BELADY ANOMALY ANALYSIS",
    ])

    anomaly_found = False

    for comparison in comparisons:

        if previous is not None:

            before = previous.fifo.page_faults
            after = comparison.fifo.page_faults

            if (
                comparison.frame_count
                == previous.frame_count + 1
                and after > before
            ):
                anomaly_found = True

                lines.append(
                    "Belady anomaly detected: "
                    f"{previous.frame_count} -> "
                    f"{comparison.frame_count} frames, "
                    f"{before} -> {after} faults."
                )

        previous = comparison

    if not anomaly_found:

        lines.append(
            "No Belady anomaly detected "
            "in the tested range."
        )

    return "\n".join(lines)



from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
)

from esinos.ui.common.layout import metric_strip

from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)

from esinos.ui.common.messages import status_message


ALGORITHM_COLORS = (
    "#60A5FA",
    "#C084FC",
    "#2DD4BF",
)


def _visual_header(title, subtitle, section):

    return Group(
        breadcrumb("Memory Management", section),
        Text(""),
        Text(title, style="memory"),
        Text(subtitle, style="muted"),
    )


def _centered_table(*headers):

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


def _page_text(page):

    return "-" if page is None else str(page)


def _outcome(step, compact=False):

    if step.hit:

        return Text(
            "H" if compact else "HIT",
            style="success",
        )

    return Text(
        "F" if compact else "FAULT",
        style="error",
    )


# ==================================================
# 3. ADAPTIVE EXECUTION MATRIX
# ==================================================

def build_execution_matrix(result, *, width=100):
    """Display exact frame snapshots after each access."""

    if not isinstance(result, PageReplacementResult):
        raise TypeError("Invalid replacement result.")

    width = min(width, 112)

    if not result.steps:

        return Text(
            "No references to display.",
            style="muted",
        )

    pages = [
        page
        for step in result.steps
        for page in (step.page, *step.frames)
        if page is not None
    ]

    digits = max(
        len(str(result.total_references)),
        max((len(str(page)) for page in pages), default=1),
        3,
    )

    # Large frame counts or very long page identifiers
    # are better displayed as a detailed vertical trace.

    if result.frame_count > 12 or digits > width // 3:

        return build_detailed_trace(
            result,
            width=width,
        )

    columns = max(
        1,
        min(12, (width - 14) // (digits + 3)),
    )

    elements = []

    for start in range(0, len(result.steps), columns):

        steps = result.steps[start:start + columns]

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

        # All frame values represent memory AFTER
        # the reference has been processed.

        for frame in range(result.frame_count):

            row = [
                Text(f"Frame {frame}", style="muted")
            ]

            for step in steps:

                page = step.frames[frame]

                if page is None:

                    style = "muted"

                elif step.frame_number == frame:

                    style = (
                        "success" if step.hit else "error"
                    )

                else:

                    style = ""

                row.append(
                    Text(_page_text(page), style=style)
                )

            matrix.add_row(*row)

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
                Text(
                    _page_text(step.evicted_page),
                    style=(
                        "warning"
                        if step.evicted_page is not None
                        else "muted"
                    ),
                )
                for step in steps
            ],
        )

        if elements:

            elements.append(Text(""))

        elements.extend([
            Text(
                f"Steps {steps[0].step_number}"
                f"-{steps[-1].step_number}"
                f" / {result.total_references}",
                style="muted",
            ),
            matrix,
        ])

    elements.extend([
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
    ])

    return Group(*elements)


# ==================================================
# 4. LARGE CONFIGURATION FALLBACK
# ==================================================

def build_detailed_trace(result, *, width=100):
    """Preserve all frame values for large configurations."""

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
            Text(
                _page_text(step.evicted_page),
                style=(
                    "warning"
                    if step.evicted_page is not None
                    else "muted"
                ),
            ),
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


# ==================================================
# 5. ACCESS PERFORMANCE VISUALIZATION
# ==================================================

def build_access_bar(result, *, width=100):

    bar_width = min(72, max(8, width - 8))

    total = result.total_references

    if total == 0:

        return Text(
            "No accesses.",
            style="muted",
        )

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


# ==================================================
# 6. INDIVIDUAL REPLACEMENT DASHBOARD
# ==================================================

def build_visual_replacement(result, *, width=100):

    if not isinstance(result, PageReplacementResult):
        raise TypeError("Invalid replacement result.")

    width = min(width, 112)

    names = {
        "FIFO": "First In First Out",
        "LRU": "Least Recently Used",
        "OPT": "Optimal Page Replacement",
        "OPTIMAL": "Optimal Page Replacement",
    }

    title = names.get(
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


# ==================================================
# 7. ALGORITHM COMPARISON DASHBOARD
# ==================================================

def build_visual_comparison(comparison, *, width=100):

    if not isinstance(comparison, ReplacementComparison):
        raise TypeError("Invalid replacement comparison.")

    width = min(width, 112)

    metrics = metric_strip(
        [
            ("References", len(comparison.references)),
            ("Physical Frames", comparison.frame_count),
            ("Minimum Faults", comparison.minimum_faults),
        ],
        width=width,
        accent="memory",
    )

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

            if attribute.endswith("_rate"):

                display = f"{value:.2f}%"

            else:

                display = str(value)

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
                str(comparison.extra_faults(result.algorithm)),
                style=(
                    "success"
                    if result.algorithm in comparison.best_algorithms
                    else ""
                ),
            )
            for result in results
        ],
    )

    # ----------------------------------------------
    # COMMON SCALE FOR FAULT COMPARISON
    # ----------------------------------------------

    chart = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    chart.add_column(width=8)
    chart.add_column(ratio=1)
    chart.add_column(justify="right")

    total = len(comparison.references)

    bar_width = min(60, max(8, width - 24))

    for index, result in enumerate(results):

        color = ALGORITHM_COLORS[index]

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

    for result in results:

        insights.append(
            Text(
                f"{result.algorithm}: "
                f"{comparison.extra_faults(result.algorithm)}"
                " extra faults / "
                f"OPT reduction: "
                f"{comparison.optimal_reduction(result.algorithm):.2f}%"
            )
        )

    elements = [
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
        table,
        Text(""),
        section_title(
            "02 / PAGE FAULT COMPARISON",
            style="memory",
        ),
        chart,
        Text(
            "All bars use the total reference count as scale.",
            style="muted",
        ),
        Text(""),
        section_title(
            "03 / PERFORMANCE INSIGHTS",
            style="memory",
        ),
        *insights,
        Text(""),
        Text(
            "Optimal uses future references as a theoretical benchmark.",
            style="muted",
        ),
    ]

    # ----------------------------------------------
    # COMPLETE MATRICES WITH VERTICAL SPACING
    # ----------------------------------------------

    for index, result in enumerate(results, start=4):

        elements.extend([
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
        ])

    elements.extend([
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
# 8. FRAME CAPACITY & BELADY ANOMALY
# ==================================================

def build_visual_capacity(comparisons, *, width=100):

    width = min(width, 112)

    comparisons = tuple(comparisons)

    if not comparisons:

        return Text(
            "No capacities to analyze.",
            style="muted",
        )

    table = _centered_table(
        "Frames",
        "FIFO",
        "LRU",
        "OPT",
        "FIFO Change",
    )

    anomalies = []

    previous = None

    for comparison in comparisons:

        change = None
        anomaly = False

        if (
            previous is not None
            and comparison.frame_count
            == previous.frame_count + 1
        ):

            change = (
                comparison.fifo.page_faults
                - previous.fifo.page_faults
            )

            if change > 0:

                anomaly = True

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

    elements = [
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

        for first, second, before, after in anomalies:

            elements.append(
                Panel(
                    Group(
                        Text(
                            "FIFO: "
                            f"{first} -> {second} frames",
                            style="warning",
                        ),
                        Text(
                            f"{before} -> {after} faults",
                            style="warning",
                        ),
                        Text(
                            "Additional memory caused "
                            "more page faults.",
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


# ==================================================
# 9. REPLACEMENT NAVIGATION DASHBOARD
# ==================================================

def build_replacement_navigation(
    references,
    frame_count,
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
