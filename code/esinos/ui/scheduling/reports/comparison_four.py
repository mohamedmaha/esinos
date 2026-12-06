
"""Four-way CPU scheduling performance comparison for ESINOS.

This module compares FCFS, SJF, Round Robin, and Priority
Scheduling on an identical process workload.

Two presentation modes are supported:

    - Plain-text performance comparison reports.
    - Responsive Rich dashboards with shared execution timelines.

The visual comparison uses a common time scale, deterministic
process colors, exact execution intervals, and aggregate
performance indicators.

All scheduling results remain unchanged during rendering.
"""

from collections.abc import Mapping, Sequence

from rich import box
from rich.cells import cell_len
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text

from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.common.layout import metric_strip
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.scheduling.reports.gantt_visual import (
    LABEL_COLOR,
    safe_label,
    scaled_position,
    segment_color,
    timeline_palette,
)


# ============================================================
# COMPARISON CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
MIN_INTERACTIVE_WIDTH = 48
MIN_CHART_WIDTH = 12
PRIORITY_LABEL_THRESHOLD = 72
TIMELINE_PREFIX_WIDTH = 10

IDLE_COLOR = "#94A3B8"

COMPARISON_METRICS = (
    ("Average WT", "average_waiting_time"),
    ("Average TAT", "average_turnaround_time"),
    ("Average RT", "average_response_time"),
    ("CPU Util.", "cpu_utilization"),
    ("Busy Time", "cpu_busy_time"),
    ("Idle Time", "cpu_idle_time"),
    ("Makespan", "makespan"),
)

PLAIN_METRIC_LABELS = {
    "cpu_utilization": "CPU Utilization",
    "cpu_busy_time": "CPU Busy Time",
    "cpu_idle_time": "CPU Idle Time",
}

PERFORMANCE_INSIGHTS = (
    ("Lowest waiting time", "average_waiting_time"),
    ("Lowest turnaround", "average_turnaround_time"),
    ("Fastest response", "average_response_time"),
)

SummaryMapping = Mapping[str, SchedulingSummary]


# ============================================================
# WORKLOAD VALIDATION
# ============================================================


def _workload(
    summary: SchedulingSummary,
) -> dict[str, tuple[int, int, int]]:
    """Return the original process configuration indexed by PID.

    Workload identity includes process identifiers, arrival
    times, burst durations, and priorities.

    Dictionary comparison is independent of execution order.
    """
    return {
        result.pid: (
            result.process.arrival_time,
            result.process.burst_time,
            result.process.priority,
        )
        for result in summary.results
    }


def _validated_summaries(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    priority: SchedulingSummary,
    quantum: int,
) -> dict[str, SchedulingSummary]:
    """Validate summaries, quantum, and shared workload identity.

    The returned dictionary preserves the FCFS, SJF, RR,
    and PRIORITY presentation order.

    Raises:
        TypeError: If a summary or quantum has an invalid type.
        ValueError: If quantum is not positive or a workload
            differs from the FCFS reference workload.
    """
    summaries = {
        "FCFS": fcfs,
        "SJF": sjf,
        "RR": rr,
        "PRIORITY": priority,
    }

    for name, summary in summaries.items():
        if not isinstance(summary, SchedulingSummary):
            raise TypeError(
                f"{name} must be a SchedulingSummary"
            )

    if type(quantum) is not int:
        raise TypeError("quantum must be an integer")

    if quantum <= 0:
        raise ValueError("quantum must be positive")

    expected = _workload(fcfs)

    # FCFS defines the reference workload.
    for name, summary in summaries.items():
        if name == "FCFS":
            continue

        if _workload(summary) != expected:
            raise ValueError(
                f"{name} has a different workload"
            )

    return summaries


# ============================================================
# SHARED PERFORMANCE UTILITIES
# ============================================================


def comparison_winners(
    summaries: SummaryMapping,
    attribute: str,
) -> tuple[str, ...]:
    """Return every algorithm sharing the lowest metric value.

    Comparisons use unrounded values and preserve the original
    algorithm order when multiple algorithms are tied.
    """
    values = {
        name: getattr(summary, attribute)
        for name, summary in summaries.items()
    }

    minimum = min(values.values())

    return tuple(
        name
        for name, value in values.items()
        if value == minimum
    )


def _format_metric(
    summary: SchedulingSummary,
    attribute: str,
) -> str:
    """Format one scheduling metric consistently across reports."""
    value = getattr(summary, attribute)

    if attribute == "cpu_utilization":
        return f"{value:.2f}%"

    if attribute.startswith("average_"):
        return f"{value:.2f}"

    return str(value)


def _format_row(
    values: Sequence[str],
    widths: Sequence[int],
) -> str:
    """Left-align metric labels and right-align numerical values."""
    cells = [
        value.ljust(width)
        if index == 0
        else value.rjust(width)
        for index, (value, width) in enumerate(
            zip(values, widths, strict=True)
        )
    ]

    return " | ".join(cells)


def _completion_order(summary: SchedulingSummary) -> str:
    """Format process identifiers in their recorded result order."""
    return " -> ".join(
        result.pid for result in summary.results
    )


# ============================================================
# PLAIN-TEXT FOUR-WAY COMPARISON
# ============================================================


def render_four_way_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    priority: SchedulingSummary,
    quantum: int,
) -> str:
    """Render a complete plain-text scheduling comparison.

    The report includes aggregate statistics, process execution
    orders, the complete Round Robin timeline, and the best
    algorithms for average waiting, turnaround, and response
    times.

    All four algorithms must use the same process workload.
    """
    summaries = _validated_summaries(
        fcfs,
        sjf,
        rr,
        priority,
        quantum,
    )

    headers = (
        "METRIC",
        "FCFS",
        "SJF",
        f"RR(q={quantum})",
        "PRIORITY",
    )

    # Preserve the longer metric labels of the plain-text report.
    rows = [
        (
            PLAIN_METRIC_LABELS.get(attribute, label),
            *(
                _format_metric(summary, attribute)
                for summary in summaries.values()
            ),
        )
        for label, attribute in COMPARISON_METRICS
    ]

    widths = [
        max(
            len(header),
            max(len(row[index]) for row in rows),
        )
        for index, header in enumerate(headers)
    ]

    separator = "-+-".join(
        "-" * width for width in widths
    )

    border = "=" * len(separator)

    # Round Robin may execute the same process several times.
    rr_timeline = " -> ".join(
        f"{segment.label}[{segment.start}-{segment.end}]"
        for segment in rr.gantt
    )

    lines = [
        "ESINOS - FOUR-WAY SCHEDULING COMPARISON",
        border,
        _format_row(headers, widths),
        separator,
        *(_format_row(row, widths) for row in rows),
        border,
        "",
        "EXECUTION ORDER",
        f"FCFS: {_completion_order(fcfs)}",
        f"SJF: {_completion_order(sjf)}",
        f"PRIORITY: {_completion_order(priority)}",
        f"RR Gantt: {rr_timeline}",
        "",
        "PERFORMANCE ANALYSIS",
        "Best average WT: "
        + " / ".join(
            comparison_winners(
                summaries,
                "average_waiting_time",
            )
        ),
        "Best average TAT: "
        + " / ".join(
            comparison_winners(
                summaries,
                "average_turnaround_time",
            )
        ),
        "Best average RT: "
        + " / ".join(
            comparison_winners(
                summaries,
                "average_response_time",
            )
        ),
    ]

    return "\n".join(lines)


# ============================================================
# SHARED-SCALE EXECUTION BAR
# ============================================================


def build_comparison_bar(
    summary: SchedulingSummary,
    total: int,
    width: int,
    palette: Mapping[str, str],
) -> Text:
    """Render a proportional execution bar on a shared time scale.

    Each visible interval reserves one cell for its ending
    separator.

    Process labels are centered when sufficient space is
    available, using Unicode-aware terminal cell widths.

    Any remaining time after the algorithm's makespan is
    displayed as neutral space.
    """
    if total < summary.makespan:
        raise ValueError("Shared scale is too short.")

    if width < 1:
        raise ValueError("Width must be positive.")

    bar = Text(
        no_wrap=True,
        overflow="crop",
    )

    bar.append("│", style="muted")

    for segment in summary.gantt:
        start = scaled_position(
            segment.start,
            total,
            width,
        )

        end = scaled_position(
            segment.end,
            total,
            width,
        )

        length = end - start

        if length <= 0:
            continue

        # Reserve one cell for the next interval boundary.
        interior = length - 1

        color = segment_color(segment, palette)

        style = Style(
            color=LABEL_COLOR,
            bgcolor=color,
            bold=True,
        )

        label = safe_label(segment.label)
        label_width = cell_len(label)

        if label_width <= interior:
            left = (interior - label_width) // 2
            right = interior - left - label_width

            bar.append(
                " " * left + label + " " * right,
                style=style,
            )

        else:
            bar.append(
                " " * interior,
                style=style,
            )

        bar.append("│", style="muted")

    occupied = scaled_position(
        summary.makespan,
        total,
        width,
    )

    # Preserve alignment when algorithms have different makespans.
    if occupied < width:
        bar.append(
            " " * (width - occupied),
            style="muted",
        )

    return bar


# ============================================================
# SHARED TIME AXIS
# ============================================================


def build_shared_axis(
    total: int,
    width: int,
) -> Text:
    """Build a shared time axis with non-overlapping labels.

    The initial and final timestamps are prioritized.

    Intermediate timestamps are placed at quarter points
    when sufficient display space is available.
    """
    axis = [" "] * (width + 1)

    final = str(total)

    if len(final) + 2 > len(axis):
        return Text(
            f"0 - {final}",
            style="muted",
        )

    axis[0] = "0"

    final_start = len(axis) - len(final)
    axis[final_start:] = list(final)

    next_free = 2

    quarter_points = sorted(
        {
            total // 4,
            total // 2,
            (total * 3) // 4,
        }
    )

    for time in quarter_points:
        if not 0 < time < total:
            continue

        label = str(time)

        position = scaled_position(
            time,
            total,
            width,
        )

        start = position - len(label) // 2
        end = start + len(label)

        # Avoid overlapping neighboring timestamps.
        if start < next_free or end >= final_start:
            continue

        axis[start:end] = list(label)

        next_free = end + 1

    return Text(
        "".join(axis),
        style="muted",
        no_wrap=True,
        overflow="crop",
    )


# ============================================================
# TIMELINE LEGEND
# ============================================================


def _build_comparison_legend(
    summaries: SummaryMapping,
    palette: Mapping[str, str],
) -> Text:
    """Explain the shared process colors and idle intervals."""
    legend = Text()

    for pid, color in palette.items():
        legend.append("■ ", style=color)
        legend.append(safe_label(pid), style=color)
        legend.append("    ")

    if any(
        summary.cpu_idle_time
        for summary in summaries.values()
    ):
        legend.append(
            "■ IDLE",
            style=IDLE_COLOR,
        )

    return legend


# ============================================================
# EXACT EXECUTION INTERVALS
# ============================================================


def _build_exact_timeline(
    name: str,
    summary: SchedulingSummary,
    palette: Mapping[str, str],
) -> Text:
    """Display every execution interval with its exact timestamps.

    Intervals remain available even when they cannot be
    represented by the proportional execution bar.
    """
    exact = Text()

    exact.append(
        f"{name}: ",
        style="cpu",
    )

    for index, segment in enumerate(summary.gantt):
        if index:
            exact.append(" | ", style="muted")

        exact.append(
            safe_label(segment.label),
            style=segment_color(segment, palette),
        )

        exact.append(
            f" {segment.start}-{segment.end}"
        )

    return exact


def _has_short_intervals(
    summary: SchedulingSummary,
    total: int,
    width: int,
) -> bool:
    """Detect intervals with insufficient graphical resolution."""
    return any(
        scaled_position(segment.end, total, width)
        - scaled_position(segment.start, total, width)
        <= 1
        for segment in summary.gantt
    )


# ============================================================
# COMPLETE SHARED EXECUTION TIMELINES
# ============================================================


def _build_execution_timelines(
    summaries: SummaryMapping,
    total: int,
    palette: Mapping[str, str],
    width: int,
) -> Panel:
    """Build the shared execution timeline comparison panel.

    All algorithms use an identical time horizon and chart
    width, allowing direct graphical comparison.

    Exact execution intervals remain available at every width.
    """
    prefix_width = TIMELINE_PREFIX_WIDTH

    chart_width = width - 4 - prefix_width - 1

    timeline_rows: list[Text] = []
    small_intervals = False

    if chart_width >= MIN_CHART_WIDTH:
        for name, summary in summaries.items():
            row = Text(
                f"{name:<{prefix_width}}",
                style="cpu",
                no_wrap=True,
                overflow="crop",
            )

            row.append(
                build_comparison_bar(
                    summary,
                    total,
                    chart_width,
                    palette,
                )
            )

            if timeline_rows:
                timeline_rows.append(Text(""))

            timeline_rows.append(row)

            if not small_intervals:
                small_intervals = _has_short_intervals(
                    summary,
                    total,
                    chart_width,
                )

        axis = Text(" " * prefix_width)

        axis.append(
            build_shared_axis(
                total,
                chart_width,
            )
        )

        timeline_rows.extend(
            [
                axis,
                Text(""),
                _build_comparison_legend(
                    summaries,
                    palette,
                ),
            ]
        )

    timeline_rows.append(Text(""))

    # Preserve the complete execution history at every width.
    timeline_rows.extend(
        _build_exact_timeline(
            name,
            summary,
            palette,
        )
        for name, summary in summaries.items()
    )

    if small_intervals:
        timeline_rows.append(
            Text(
                "Short intervals may be below chart "
                "resolution. Exact times are shown above.",
                style="warning",
            )
        )

    return Panel(
        Group(*timeline_rows),
        title=Text(
            "01 / EXECUTION TIMELINES",
            style="cpu",
        ),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# PERFORMANCE MATRIX
# ============================================================


def _build_performance_matrix(
    summaries: SummaryMapping,
    width: int,
) -> Table:
    """Build the visual scheduling performance matrix.

    The lowest average waiting, turnaround, and response
    times are highlighted.

    All algorithms tied for the minimum value are highlighted.
    Other metrics retain neutral styling.
    """
    matrix = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="cpu",
        border_style="border",
        padding=(0, 1),
    )

    matrix.add_column(
        "Metric",
        justify="center",
    )

    for name in summaries:
        label = (
            "PRIO"
            if name == "PRIORITY"
            and width < PRIORITY_LABEL_THRESHOLD
            else name
        )

        matrix.add_column(
            label,
            justify="center",
        )

    for label, attribute in COMPARISON_METRICS:
        winners = (
            comparison_winners(summaries, attribute)
            if attribute.startswith("average_")
            else ()
        )

        row = [Text(label)]

        for name, summary in summaries.items():
            row.append(
                Text(
                    _format_metric(summary, attribute),
                    style=(
                        "success"
                        if name in winners
                        else ""
                    ),
                )
            )

        matrix.add_row(*row)

    return matrix


# ============================================================
# PERFORMANCE INSIGHTS
# ============================================================


def _build_performance_insights(
    summaries: SummaryMapping,
) -> Table:
    """Summarize the algorithms achieving the best average metrics.

    Tied algorithms are explicitly identified, and their
    shared metric value is displayed.
    """
    insights = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    insights.add_column(ratio=1)
    insights.add_column(justify="center")
    insights.add_column(justify="right")

    for label, attribute in PERFORMANCE_INSIGHTS:
        winners = comparison_winners(
            summaries,
            attribute,
        )

        value = getattr(
            summaries[winners[0]],
            attribute,
        )

        winner_label = " / ".join(winners)

        if len(winners) > 1:
            winner_label += " (tie)"

        insights.add_row(
            Text(label),
            Text(winner_label, style="success"),
            Text(f"{value:.2f} u"),
        )

    return insights


# ============================================================
# COMPLETE VISUAL COMPARISON DASHBOARD
# ============================================================


def build_visual_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    priority: SchedulingSummary,
    quantum: int,
    *,
    width: int = 100,
) -> Constrain:
    """Build the complete responsive four-algorithm dashboard.

    The dashboard contains:

        - Shared workload configuration.
        - Proportional execution timelines.
        - Exact execution intervals.
        - Aggregate performance comparison.
        - Best algorithm insights.

    A common time horizon ensures that every execution
    timeline is rendered using the same proportional scale.
    """
    summaries = _validated_summaries(
        fcfs,
        sjf,
        rr,
        priority,
        quantum,
    )

    width = min(width, MAX_RENDER_WIDTH)

    total = max(
        summary.makespan
        for summary in summaries.values()
    )

    palette = timeline_palette(fcfs)

    header = Group(
        breadcrumb("CPU Scheduling", "Comparison"),
        Text(""),
        Text(
            "Scheduling Comparison",
            style="cpu",
        ),
        Text(
            f"Identical workload / RR quantum: {quantum}",
            style="muted",
        ),
    )

    overview = metric_strip(
        [
            ("Processes", fcfs.process_count),
            ("Algorithms", len(summaries)),
            ("Time horizon", f"{total} u"),
        ],
        width=width,
        accent="cpu",
    )

    timeline = _build_execution_timelines(
        summaries,
        total,
        palette,
        width,
    )

    matrix = _build_performance_matrix(
        summaries,
        width,
    )

    insights = _build_performance_insights(summaries)

    return Constrain(
        Group(
            header,
            Text(""),
            overview,
            Text(""),
            timeline,
            Text(""),
            section_title(
                "02 / PERFORMANCE MATRIX",
                style="cpu",
            ),
            matrix,
            Text(
                "WT: Waiting / TAT: Turnaround / RT: Response",
                style="muted",
            ),
            Text(""),
            section_title(
                "03 / PERFORMANCE INSIGHTS",
                style="cpu",
            ),
            insights,
            Text(""),
            Text(
                "Results depend on the workload and quantum.",
                style="muted",
            ),
            Text(
                "No algorithm is universally optimal.",
                style="muted",
            ),
            status_message(
                "Comparison completed successfully.",
                level="success",
            ),
        ),
        width=width,
    )


# ============================================================
# INTERACTIVE COMPARISON INTEGRATION
# ============================================================


def show_visual_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    priority: SchedulingSummary,
    quantum: int,
) -> bool:
    """Display the comparison dashboard in an interactive terminal.

    Visual rendering requires a compatible terminal and
    sufficient available width.

    Returns:
        True if the visual comparison was displayed.
        False if the caller must use the plain-text report.
    """
    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if not supports_visuals():
        return False

    console = create_console()

    if console.width < MIN_INTERACTIVE_WIDTH:
        return False

    console.print()

    console.print(
        build_visual_comparison(
            fcfs,
            sjf,
            rr,
            priority,
            quantum,
            width=min(
                console.width,
                MAX_RENDER_WIDTH,
            ),
        )
    )

    console.print()

    return True
