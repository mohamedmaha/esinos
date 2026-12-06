
"""Three-way CPU scheduling performance comparison for ESINOS.

This module compares FCFS, SJF, and Round Robin scheduling
summaries generated from an identical process workload.

The report includes aggregate performance metrics, execution
orders, the Round Robin timeline, and the best algorithms
according to average waiting and response times.

All scheduling decisions remain delegated to the CPU
scheduling engine.
"""

from collections.abc import Mapping, Sequence

from esinos.scheduling.models.summary import SchedulingSummary


# ============================================================
# WORKLOAD VALIDATION
# ============================================================


def _workload(
    summary: SchedulingSummary,
) -> dict[str, tuple[int, int, int]]:
    """Return the original process configuration indexed by PID.

    Each process is represented by its arrival time, burst
    duration, and priority.

    Dictionary comparison makes workload validation independent
    of the order of scheduling results.
    """
    return {
        result.pid: (
            result.process.arrival_time,
            result.process.burst_time,
            result.process.priority,
        )
        for result in summary.results
    }


# ============================================================
# PERFORMANCE ANALYSIS
# ============================================================


def _best_algorithms(
    summaries: Mapping[str, SchedulingSummary],
    metric_name: str,
) -> str:
    """Return all algorithms achieving the minimum metric value.

    Tied algorithms are preserved in their original order.
    Comparisons use unrounded metric values.
    """
    values = {
        name: getattr(summary, metric_name)
        for name, summary in summaries.items()
    }

    minimum = min(values.values())

    return " / ".join(
        name
        for name, value in values.items()
        if value == minimum
    )


# ============================================================
# COMPARATIVE STATISTICS
# ============================================================


def _build_metric_rows(
    summaries: Mapping[str, SchedulingSummary],
) -> list[tuple[str, ...]]:
    """Build consistently formatted performance comparison rows.

    Metrics are displayed in the order of the supplied
    scheduling summaries.
    """
    metrics = (
        ("Average WT", "average_waiting_time", ".2f"),
        ("Average TAT", "average_turnaround_time", ".2f"),
        ("Average RT", "average_response_time", ".2f"),
        ("CPU Utilization", "cpu_utilization", ".2f"),
        ("CPU Busy Time", "cpu_busy_time", ""),
        ("CPU Idle Time", "cpu_idle_time", ""),
        ("Makespan", "makespan", ""),
    )

    rows: list[tuple[str, ...]] = []

    for label, attribute, specification in metrics:
        suffix = "%" if attribute == "cpu_utilization" else ""

        values = tuple(
            format(
                getattr(summary, attribute),
                specification,
            ) + suffix
            for summary in summaries.values()
        )

        rows.append((label, *values))

    return rows


# ============================================================
# DYNAMIC TABLE FORMATTING
# ============================================================


def _format_row(
    values: Sequence[str],
    widths: Sequence[int],
) -> str:
    """Left-align metric names and right-align numerical values."""
    cells = [
        value.ljust(width)
        if index == 0
        else value.rjust(width)
        for index, (value, width) in enumerate(
            zip(values, widths, strict=True)
        )
    ]

    return " | ".join(cells)


# ============================================================
# COMPLETE THREE-WAY COMPARISON
# ============================================================


def render_three_way_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
    rr: SchedulingSummary,
    quantum: int,
) -> str:
    """Compare FCFS, SJF, and Round Robin scheduling performance.

    All three summaries must represent an identical workload.

    The report includes aggregate performance metrics,
    execution orders, the exact Round Robin timeline, and
    the algorithms achieving the lowest average waiting
    and response times.

    Args:
        fcfs: Validated FCFS scheduling summary.
        sjf: Validated SJF scheduling summary.
        rr: Validated Round Robin scheduling summary.
        quantum: Positive Round Robin time quantum.

    Returns:
        A formatted multiline comparison report.

    Raises:
        TypeError: If a summary or quantum has an invalid type.
        ValueError: If quantum is not positive or the
            workloads are different.
    """
    summaries = {
        "FCFS": fcfs,
        "SJF": sjf,
        "RR": rr,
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

    # Ensure every algorithm uses the same process configuration.
    expected_workload = _workload(fcfs)

    if (
        _workload(sjf) != expected_workload
        or _workload(rr) != expected_workload
    ):
        raise ValueError(
            "All algorithms must use identical workloads"
        )

    headers = (
        "METRIC",
        "FCFS",
        "SJF",
        f"RR(q={quantum})",
    )

    rows = _build_metric_rows(summaries)

    # Adapt column widths to both headers and displayed values.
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

    # Preserve the result order of both non-preemptive algorithms.
    fcfs_order = " -> ".join(
        result.pid for result in fcfs.results
    )

    sjf_order = " -> ".join(
        result.pid for result in sjf.results
    )

    # Preserve every Round Robin execution interval, including
    # repeated process executions and idle CPU periods.
    rr_timeline = " -> ".join(
        f"{segment.label}[{segment.start}-{segment.end}]"
        for segment in rr.gantt
    )

    lines = [
        "FCFS VS SJF VS ROUND ROBIN",
        border,
        _format_row(headers, widths),
        separator,
        *(_format_row(row, widths) for row in rows),
        border,
        "",
        "EXECUTION ORDER",
        f"FCFS: {fcfs_order}",
        f"SJF : {sjf_order}",
        f"RR Gantt: {rr_timeline}",
        "",
        "PERFORMANCE ANALYSIS",
        "Best average WT: "
        + _best_algorithms(
            summaries,
            "average_waiting_time",
        ),
        "Best average RT: "
        + _best_algorithms(
            summaries,
            "average_response_time",
        ),
    ]

    return "\n".join(lines)
