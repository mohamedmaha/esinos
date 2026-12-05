from esinos.scheduling.models.summary import SchedulingSummary

from esinos.ui.scheduling.reports.table import render_process_table
from esinos.ui.scheduling.reports.gantt import render_gantt

from rich.constrain import Constrain as _ESINOSWidthConstraint


def render_scheduling_report(
    summary: SchedulingSummary,
    algorithm: str,
) -> str:
    """
    Build a complete CPU scheduling report.

    Combines:
    - Process results table
    - CPU Gantt chart
    - Global scheduling statistics
    """

    # Step 1: Validate inputs
    if not isinstance(summary, SchedulingSummary):
        raise TypeError(
            "summary must be a SchedulingSummary"
        )

    if not isinstance(algorithm, str) or not algorithm.strip():
        raise ValueError(
            "algorithm must be a non-empty string"
        )

    # Step 2: Build the report header
    title = (
        f"ESINOS | CPU SCHEDULING | "
        f"{algorithm.strip().upper()}"
    )

    # Step 3: Build the statistics section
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

    # Step 4: Assemble all report sections
    sections = [
        title,
        "=" * 50,
        "",
        render_process_table(summary),
        "",
        render_gantt(summary),
        "",
        "\n".join(statistics),
    ]

    return "\n".join(sections)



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


def build_visual_report(summary, algorithm, *,
                        width=100, quantum=None):
    """Build the complete ESINOS CPU dashboard."""

    from rich import box
    from rich.console import Group
    from rich.table import Table
    from rich.text import Text

    from esinos.ui.common.components import make_metrics
    from esinos.ui.common.layout import metric_strip, ratio_bar
    from esinos.ui.common.navigation import breadcrumb, section_title
    from esinos.ui.common.messages import status_message

    from esinos.ui.scheduling.reports.gantt_visual import (
        build_report_timeline,
        timeline_palette,
        safe_label,
    )

    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    if not isinstance(algorithm, str) or not algorithm.strip():
        raise ValueError("Invalid algorithm.")

    algorithm = algorithm.strip().upper()
    width = min(width, 112)

    title, description = ALGORITHM_DETAILS.get(
        algorithm,
        (algorithm, "CPU scheduling simulation"),
    )

    if quantum is not None:
        description += f" / Quantum: {quantum}"

    palette = timeline_palette(summary)

    metrics = [
        ("Average Waiting Time",
         f"{summary.average_waiting_time:.2f} u"),

        ("Average Turnaround",
         f"{summary.average_turnaround_time:.2f} u"),

        ("Average Response Time",
         f"{summary.average_response_time:.2f} u"),

        ("CPU Utilization",
         f"{summary.cpu_utilization:.2f}%"),
    ]

    performance = (
        metric_strip(metrics, width=width, accent="cpu")
        if width >= 64
        else make_metrics(metrics)
    )

    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="cpu",
        padding=(0, 1),
    )

    if width >= 72:

        headers = ["PID", "AT", "BT"]

        if algorithm == "PRIORITY":
            headers.append("PR")

        headers += ["ST", "CT", "WT", "TAT", "RT"]

        for index, name in enumerate(headers):
            table.add_column(
                name,
                justify="left" if index == 0 else "right",
            )

        for result in summary.results:

            process = result.process

            row = [
                Text(safe_label(result.pid),
                     style=palette[result.pid]),
                Text(str(process.arrival_time)),
                Text(str(process.burst_time)),
            ]

            if algorithm == "PRIORITY":
                row.append(Text(str(process.priority)))

            row += [
                Text(str(result.start_time)),
                Text(str(result.completion_time)),
                Text(str(result.waiting_time)),
                Text(str(result.turnaround_time)),
                Text(str(result.response_time)),
            ]

            table.add_row(*row)

    else:

        table.add_column("PID")
        table.add_column("Process details", ratio=1)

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

            if algorithm == "PRIORITY":
                details += f"\nPR {process.priority}"

            table.add_row(
                Text(safe_label(result.pid),
                     style=palette[result.pid]),
                Text(details),
            )

    for column in table.columns:
        column.justify = "center"

    glossary = Text(
        "AT Arrival / BT Burst / ST Start / CT Completion\n"
        "WT Waiting / TAT Turnaround / RT Response"
        + (" / PR Priority" if algorithm == "PRIORITY" else ""),
        style="muted",
    )

    activity = ratio_bar(
        summary.cpu_busy_time,
        summary.makespan,
        width=min(50, width - 12),
        style="success",
    )

    activity_details = Text()

    activity_details.append(
        f"BUSY {summary.cpu_busy_time} units",
        style="success",
    )

    activity_details.append(
        f"   |   IDLE {summary.cpu_idle_time} units",
        style="muted",
    )

    return _ESINOSWidthConstraint((Group(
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
        build_report_timeline(summary, width=width),
        Text(""),
        section_title("02 / PROCESS ANALYSIS", style="cpu"),
        table,
        glossary,
        Text(""),
        section_title("03 / CPU ACTIVITY", style="cpu"),
        activity,
        activity_details,
        Text(""),
        status_message(
            "Simulation completed successfully.",
            level="success",
        ),
    )), width=min(width, 112))


def show_visual_report(summary, algorithm, *, quantum=None):
    """Display the complete interactive report."""

    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if not supports_visuals():
        return False

    console = create_console()

    if console.width < 48:
        return False

    width = min(console.width, 112)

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
