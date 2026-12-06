
"""Complete CPU scheduling reports for ESINOS.

This module combines scheduling results, execution timelines,
individual process metrics, and CPU activity statistics.

Two presentation modes are supported:

    - Plain-text reports for standard output and automated tests.
    - Responsive Rich dashboards for interactive terminal sessions.

All performance metrics are obtained from validated scheduling
summaries without modifying or rerunning the scheduling algorithms.
"""

from collections.abc import Mapping

from rich import box
from rich.console import Group, RenderableType
from rich.constrain import Constrain as _ESINOSWidthConstraint
from rich.table import Table
from rich.text import Text

from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.common.components import make_metrics
from esinos.ui.common.layout import metric_strip, ratio_bar
from esinos.ui.common.messages import status_message
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.scheduling.reports.gantt import render_gantt
from esinos.ui.scheduling.reports.gantt_visual import (
    build_report_timeline,
    safe_label,
    timeline_palette,
)
from esinos.ui.scheduling.reports.table import render_process_table


# ============================================================
# REPORT CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
MIN_INTERACTIVE_WIDTH = 48
METRIC_CARD_THRESHOLD = 64
WIDE_PROCESS_TABLE_THRESHOLD = 72
MAX_ACTIVITY_BAR_WIDTH = 50

ALGORITHM_DETAILS = {
    "FCFS": (
        "First Come First Served",
        "Non-preemptive / Arrival-order scheduling",
    ),
    "SJF": (
        "Shortest Job First",
        "Non-preemptive / Shortest available CPU burst",
    ),
    "RR": (
        "Round Robin",
        "Preemptive / Time-sharing scheduling",
    ),
    "PRIORITY": (
        "Priority Scheduling",
        "Non-preemptive / Lower number = higher priority",
    ),
}


# ============================================================
# PLAIN-TEXT SCHEDULING REPORT
# ============================================================


def render_scheduling_report(
    summary: SchedulingSummary,
    algorithm: str,
) -> str:
    """Render a complete CPU scheduling report as plain text.

    The report combines individual process results, the CPU
    Gantt chart, and aggregate scheduling statistics.

    Args:
        summary: A validated scheduling summary.
        algorithm: A non-empty algorithm identifier.

    Returns:
        A formatted multiline scheduling report.

    Raises:
        TypeError: If summary is not a SchedulingSummary.
        ValueError: If algorithm is not a non-empty string.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("summary must be a SchedulingSummary")

    if not isinstance(algorithm, str) or not algorithm.strip():
        raise ValueError("algorithm must be a non-empty string")

    algorithm = algorithm.strip().upper()

    title = f"ESINOS | CPU SCHEDULING | {algorithm}"

    statistics = [
        "SCHEDULING SUMMARY",
        "-" * 50,
        f"Process Count: {summary.process_count}",
        f"Average Waiting Time: {summary.average_waiting_time:.2f}",
        f"Average Turnaround Time: {summary.average_turnaround_time:.2f}",
        f"Average Response Time: {summary.average_response_time:.2f}",
        f"CPU Busy Time: {summary.cpu_busy_time}",
        f"CPU Idle Time: {summary.cpu_idle_time}",
        f"Makespan: {summary.makespan}",
        f"CPU Utilization: {summary.cpu_utilization:.2f}%",
    ]

    return "\n".join(
        [
            title,
            "=" * 50,
            "",
            render_process_table(summary),
            "",
            render_gantt(summary),
            "",
            "\n".join(statistics),
        ]
    )


# ============================================================
# PERFORMANCE METRICS
# ============================================================


def _build_performance_metrics(
    summary: SchedulingSummary,
    width: int,
) -> RenderableType:
    """Build responsive scheduling performance indicators.

    Wider terminals use metric cards, while narrower terminals
    display the same information in a compact metrics table.
    """
    metrics = [
        (
            "Average Waiting Time",
            f"{summary.average_waiting_time:.2f} u",
        ),
        (
            "Average Turnaround",
            f"{summary.average_turnaround_time:.2f} u",
        ),
        (
            "Average Response Time",
            f"{summary.average_response_time:.2f} u",
        ),
        (
            "CPU Utilization",
            f"{summary.cpu_utilization:.2f}%",
        ),
    ]

    if width >= METRIC_CARD_THRESHOLD:
        return metric_strip(
            metrics,
            width=width,
            accent="cpu",
        )

    return make_metrics(metrics)


# ============================================================
# INDIVIDUAL PROCESS ANALYSIS
# ============================================================


def _build_process_table(
    summary: SchedulingSummary,
    algorithm: str,
    palette: Mapping[str, str],
    width: int,
) -> Table:
    """Build the adaptive process results table.

    Wide terminals display individual metric columns.
    Narrow terminals use multiline process details.

    Priority values are included only for priority scheduling.
    All rows preserve the ordering of the scheduling summary.
    """
    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="cpu",
        padding=(0, 1),
    )

    show_priority = algorithm == "PRIORITY"

    if width >= WIDE_PROCESS_TABLE_THRESHOLD:
        headers = ["PID", "AT", "BT"]

        if show_priority:
            headers.append("PR")

        headers.extend(
            ["ST", "CT", "WT", "TAT", "RT"]
        )

        for name in headers:
            table.add_column(
                name,
                justify="center",
            )

        for result in summary.results:
            process = result.process

            row = [
                Text(
                    safe_label(result.pid),
                    style=palette[result.pid],
                ),
                Text(str(process.arrival_time)),
                Text(str(process.burst_time)),
            ]

            if show_priority:
                row.append(
                    Text(str(process.priority))
                )

            row.extend(
                [
                    Text(str(result.start_time)),
                    Text(str(result.completion_time)),
                    Text(str(result.waiting_time)),
                    Text(str(result.turnaround_time)),
                    Text(str(result.response_time)),
                ]
            )

            table.add_row(*row)

    else:
        table.add_column(
            "PID",
            justify="center",
        )

        table.add_column(
            "Process details",
            ratio=1,
            justify="center",
        )

        for result in summary.results:
            process = result.process

            details = (
                f"AT {process.arrival_time}  "
                f"BT {process.burst_time}  "
                f"ST {result.start_time}  "
                f"CT {result.completion_time}\n"
                f"WT {result.waiting_time}  "
                f"TAT {result.turnaround_time}  "
                f"RT {result.response_time}"
            )

            if show_priority:
                details += f"\nPR {process.priority}"

            table.add_row(
                Text(
                    safe_label(result.pid),
                    style=palette[result.pid],
                ),
                Text(details),
            )

    return table


def _build_process_glossary(algorithm: str) -> Text:
    """Explain the abbreviations used in the process table."""
    glossary = (
        "AT Arrival / BT Burst / ST Start / CT Completion\n"
        "WT Waiting / TAT Turnaround / RT Response"
    )

    if algorithm == "PRIORITY":
        glossary += " / PR Priority"

    return Text(glossary, style="muted")


# ============================================================
# CPU ACTIVITY VISUALIZATION
# ============================================================


def _build_cpu_activity(
    summary: SchedulingSummary,
    width: int,
) -> tuple[Text, Text]:
    """Build the CPU utilization bar and exact activity details.

    The bar represents the proportion of the makespan during
    which the CPU executes processes.

    Exact busy and idle durations remain available below it.
    """
    activity = ratio_bar(
        summary.cpu_busy_time,
        summary.makespan,
        width=min(
            MAX_ACTIVITY_BAR_WIDTH,
            width - 12,
        ),
        style="success",
    )

    details = Text()

    details.append(
        f"BUSY {summary.cpu_busy_time} units",
        style="success",
    )

    details.append(
        f"   |   IDLE {summary.cpu_idle_time} units",
        style="muted",
    )

    return activity, details


# ============================================================
# COMPLETE VISUAL SCHEDULING REPORT
# ============================================================


def build_visual_report(
    summary: SchedulingSummary,
    algorithm: str,
    *,
    width: int = 100,
    quantum: int | None = None,
) -> _ESINOSWidthConstraint:
    """Build the complete responsive CPU scheduling dashboard.

    The dashboard includes:

        - Algorithm information.
        - Aggregate performance indicators.
        - Proportional CPU execution timeline.
        - Individual process analysis.
        - CPU activity statistics.

    Algorithm identifiers are normalized before presentation.
    Unknown non-empty identifiers use a generic description.

    The complete report is constrained to the maximum
    supported dashboard width.

    Raises:
        TypeError: If summary is not a SchedulingSummary.
        ValueError: If algorithm is invalid.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    if not isinstance(algorithm, str) or not algorithm.strip():
        raise ValueError("Invalid algorithm.")

    algorithm = algorithm.strip().upper()
    width = min(width, MAX_RENDER_WIDTH)

    title, description = ALGORITHM_DETAILS.get(
        algorithm,
        (algorithm, "CPU scheduling simulation"),
    )

    if quantum is not None:
        description += f" / Quantum: {quantum}"

    palette = timeline_palette(summary)

    performance = _build_performance_metrics(
        summary,
        width,
    )

    table = _build_process_table(
        summary,
        algorithm,
        palette,
        width,
    )

    glossary = _build_process_glossary(algorithm)

    activity, activity_details = _build_cpu_activity(
        summary,
        width,
    )

    return _ESINOSWidthConstraint(
        Group(
            breadcrumb("CPU Scheduling", algorithm),
            Text(""),
            Text(title, style="cpu"),
            Text(description, style="muted"),
            Text(
                f"{summary.process_count} processes"
                f"  |  Makespan: {summary.makespan} units",
                style="muted",
            ),
            Text(""),
            performance,
            Text(""),
            build_report_timeline(
                summary,
                width=width,
            ),
            Text(""),
            section_title(
                "02 / PROCESS ANALYSIS",
                style="cpu",
            ),
            table,
            glossary,
            Text(""),
            section_title(
                "03 / CPU ACTIVITY",
                style="cpu",
            ),
            activity,
            activity_details,
            Text(""),
            status_message(
                "Simulation completed successfully.",
                level="success",
            ),
        ),
        width=width,
    )


# ============================================================
# INTERACTIVE REPORT INTEGRATION
# ============================================================


def show_visual_report(
    summary: SchedulingSummary,
    algorithm: str,
    *,
    quantum: int | None = None,
) -> bool:
    """Display the complete report in an interactive terminal.

    Visual rendering requires a compatible terminal and a
    minimum available width.

    Returns:
        True if the visual report was displayed.
        False if the caller must display the plain-text report.
    """
    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if not supports_visuals():
        return False

    console = create_console()

    if console.width < MIN_INTERACTIVE_WIDTH:
        return False

    width = min(console.width, MAX_RENDER_WIDTH)

    console.print()

    console.print(
        build_visual_report(
            summary,
            algorithm,
            width=width,
            quantum=quantum,
        ),
        width=width,
    )

    console.print()

    return True
