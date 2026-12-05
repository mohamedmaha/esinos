from esinos.scheduling.models.summary import SchedulingSummary


def render_four_way_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    priority: SchedulingSummary,
    quantum: int,
) -> str:
    """Compare all four CPU scheduling algorithms."""

    summaries = _validated_summaries(
        fcfs, sjf, rr, priority, quantum
    )

    # Step 3: Build the metric table
    metrics = [
        ("Average WT", "average_waiting_time"),
        ("Average TAT", "average_turnaround_time"),
        ("Average RT", "average_response_time"),
        ("CPU Utilization", "cpu_utilization"),
        ("CPU Busy Time", "cpu_busy_time"),
        ("CPU Idle Time", "cpu_idle_time"),
        ("Makespan", "makespan"),
    ]

    rows = []

    for label, attribute in metrics:
        values = []

        for summary in summaries.values():
            value = getattr(summary, attribute)

            if attribute == "cpu_utilization":
                values.append(f"{value:.2f}%")

            elif attribute.startswith("average_"):
                values.append(f"{value:.2f}")

            else:
                values.append(str(value))

        rows.append((label, *values))

    # Step 4: Find the best average metrics
    def best_algorithms(attribute):
        values = {
            name: getattr(summary, attribute)
            for name, summary in summaries.items()
        }

        best_value = min(values.values())

        winners = [
            name
            for name, value in values.items()
            if value == best_value
        ]

        return " / ".join(winners)

    # Step 5: Format the table
    headers = (
        "METRIC",
        "FCFS",
        "SJF",
        f"RR(q={quantum})",
        "PRIORITY",
    )

    widths = [
        max(
            [len(headers[i])]
            + [len(row[i]) for row in rows]
        )
        for i in range(len(headers))
    ]

    def format_row(values):
        cells = []

        for i, value in enumerate(values):
            if i == 0:
                cells.append(value.ljust(widths[i]))
            else:
                cells.append(value.rjust(widths[i]))

        return " | ".join(cells)

    separator = "-+-".join(
        "-" * width for width in widths
    )

    # Step 6: Show execution orders
    def completion_order(summary):
        return " -> ".join(
            result.pid for result in summary.results
        )

    rr_timeline = " -> ".join(
        f"{segment.label}[{segment.start}-{segment.end}]"
        for segment in rr.gantt
    )

    # Step 7: Assemble the final report
    lines = [
        "ESINOS - FOUR-WAY SCHEDULING COMPARISON",
        "=" * len(separator),
        format_row(headers),
        separator,
    ]

    for row in rows:
        lines.append(format_row(row))

    lines.extend([
        "=" * len(separator),
        "",
        "EXECUTION ORDER",
        f"FCFS: {completion_order(fcfs)}",
        f"SJF: {completion_order(sjf)}",
        f"PRIORITY: {completion_order(priority)}",
        f"RR Gantt: {rr_timeline}",
        "",
        "PERFORMANCE ANALYSIS",
        "Best average WT: "
        + best_algorithms("average_waiting_time"),
        "Best average TAT: "
        + best_algorithms("average_turnaround_time"),
        "Best average RT: "
        + best_algorithms("average_response_time"),
    ])

    return "\n".join(lines)


def _validated_summaries(fcfs, sjf, rr, priority, quantum):
    """Validate the shared comparison workload."""

    summaries = {
        "FCFS": fcfs,
        "SJF": sjf,
        "RR": rr,
        "PRIORITY": priority,
    }

    # Step 1: Validate summaries
    for name, summary in summaries.items():
        if not isinstance(summary, SchedulingSummary):
            raise TypeError(
                f"{name} must be a SchedulingSummary"
            )

    if type(quantum) is not int:
        raise TypeError("quantum must be an integer")

    if quantum <= 0:
        raise ValueError("quantum must be positive")

    # Step 2: Validate identical workloads
    def workload(summary):
        return {
            result.pid: (
                result.process.arrival_time,
                result.process.burst_time,
                result.process.priority,
            )
            for result in summary.results
        }

    expected = workload(fcfs)

    for name, summary in summaries.items():
        if workload(summary) != expected:
            raise ValueError(
                f"{name} has a different workload"
            )

    return summaries



COMPARISON_METRICS = (
    ("Average WT", "average_waiting_time"),
    ("Average TAT", "average_turnaround_time"),
    ("Average RT", "average_response_time"),
    ("CPU Util.", "cpu_utilization"),
    ("Busy Time", "cpu_busy_time"),
    ("Idle Time", "cpu_idle_time"),
    ("Makespan", "makespan"),
)


def comparison_winners(summaries, attribute):
    """Return every algorithm sharing the lowest value."""

    values = {
        name: getattr(summary, attribute)
        for name, summary in summaries.items()
    }

    minimum = min(values.values())

    return tuple(
        name for name, value in values.items()
        if value == minimum
    )


def build_comparison_bar(summary, total, width, palette):
    """Draw an execution bar using a shared time scale."""

    from rich.cells import cell_len
    from rich.style import Style
    from rich.text import Text

    from esinos.ui.scheduling.reports.gantt_visual import (
        scaled_position,
        segment_color,
        safe_label,
        LABEL_COLOR,
    )

    if total < summary.makespan:
        raise ValueError("Shared scale is too short.")

    if width < 1:
        raise ValueError("Width must be positive.")

    bar = Text(no_wrap=True, overflow="crop")

    bar.append("│", style="muted")

    for segment in summary.gantt:

        start = scaled_position(
            segment.start, total, width
        )

        end = scaled_position(
            segment.end, total, width
        )

        length = end - start

        if length <= 0:
            continue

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
            bar.append(" " * interior, style=style)

        bar.append("│", style="muted")

    occupied = scaled_position(
        summary.makespan, total, width
    )

    if occupied < width:
        bar.append(
            " " * (width - occupied),
            style="muted",
        )

    return bar


def build_shared_axis(total, width):
    """Generate non-overlapping shared time labels."""

    from rich.text import Text

    from esinos.ui.scheduling.reports.gantt_visual import (
        scaled_position,
    )

    axis = [" "] * (width + 1)

    final = str(total)

    if len(final) + 2 > len(axis):
        return Text(f"0 - {final}", style="muted")

    axis[0] = "0"

    final_start = len(axis) - len(final)
    axis[final_start:] = list(final)

    next_free = 2

    for time in sorted({
        total // 4,
        total // 2,
        (total * 3) // 4,
    }):

        if not 0 < time < total:
            continue

        label = str(time)

        position = scaled_position(
            time, total, width
        )

        start = position - len(label) // 2
        end = start + len(label)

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


def build_visual_comparison(
    fcfs,
    sjf,
    rr,
    priority,
    quantum,
    *,
    width=100,
):
    """Build a complete four-algorithm CPU dashboard."""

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

    from esinos.ui.scheduling.reports.gantt_visual import (
        timeline_palette,
        segment_color,
        safe_label,
        scaled_position,
    )

    summaries = _validated_summaries(
        fcfs, sjf, rr, priority, quantum
    )

    width = min(width, 112)

    total = max(
        summary.makespan
        for summary in summaries.values()
    )

    palette = timeline_palette(fcfs)

    # ----------------------------------------------
    # SCREEN IDENTITY
    # ----------------------------------------------

    header = Group(
        breadcrumb("CPU Scheduling", "Comparison"),
        Text(""),
        Text("Scheduling Comparison", style="cpu"),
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

    # ----------------------------------------------
    # SHARED EXECUTION TIMELINES
    # ----------------------------------------------

    prefix_width = 10

    chart_width = width - 4 - prefix_width - 1

    timeline_rows = []
    small_intervals = False

    if chart_width >= 12:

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

            for segment in summary.gantt:

                start = scaled_position(
                    segment.start, total, chart_width
                )

                end = scaled_position(
                    segment.end, total, chart_width
                )

                if end - start <= 1:
                    small_intervals = True

        axis = Text(" " * prefix_width)

        axis.append(
            build_shared_axis(total, chart_width)
        )

        timeline_rows.append(axis)

        legend = Text()

        for pid, color in palette.items():

            legend.append("■ ", style=color)
            legend.append(safe_label(pid), style=color)
            legend.append("    ")

        if any(
            summary.cpu_idle_time
            for summary in summaries.values()
        ):
            legend.append("■ IDLE", style="#94A3B8")

        timeline_rows.extend([
            Text(""),
            legend,
        ])

    timeline_rows.append(Text(""))

    # Exact intervals remain available at every width.

    for name, summary in summaries.items():

        exact = Text()

        exact.append(f"{name}: ", style="cpu")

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

        timeline_rows.append(exact)

    if small_intervals:
        timeline_rows.append(
            Text(
                "Short intervals may be below chart "
                "resolution. Exact times are shown above.",
                style="warning",
            )
        )

    timeline = Panel(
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

    # ----------------------------------------------
    # PERFORMANCE MATRIX
    # ----------------------------------------------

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
            if name == "PRIORITY" and width < 72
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

            value = getattr(summary, attribute)

            if attribute == "cpu_utilization":
                display = f"{value:.2f}%"

            elif attribute.startswith("average_"):
                display = f"{value:.2f}"

            else:
                display = str(value)

            row.append(
                Text(
                    display,
                    style=(
                        "success"
                        if name in winners
                        else ""
                    ),
                )
            )

        matrix.add_row(*row)

    # ----------------------------------------------
    # PERFORMANCE INSIGHTS
    # ----------------------------------------------

    insights = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    insights.add_column(ratio=1)
    insights.add_column(justify="center")
    insights.add_column(justify="right")

    for label, attribute in (
        ("Lowest waiting time", "average_waiting_time"),
        ("Lowest turnaround", "average_turnaround_time"),
        ("Fastest response", "average_response_time"),
    ):

        winners = comparison_winners(
            summaries, attribute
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

    # ----------------------------------------------
    # COMPLETE COMPARISON SCREEN
    # ----------------------------------------------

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


def show_visual_comparison(
    fcfs,
    sjf,
    rr,
    priority,
    quantum,
):
    """Render a visual comparison in interactive mode."""

    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if not supports_visuals():
        return False

    console = create_console()

    if console.width < 48:
        return False

    console.print()

    console.print(
        build_visual_comparison(
            fcfs,
            sjf,
            rr,
            priority,
            quantum,
            width=min(console.width, 112),
        )
    )

    console.print()

    return True
