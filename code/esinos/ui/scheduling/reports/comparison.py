
"""Plain-text FCFS and SJF performance comparison for ESINOS.

This module compares two scheduling summaries generated
from an identical process workload.

The comparison includes aggregate performance metrics,
process execution orders, and average waiting time improvement.

All scheduling decisions and individual process metrics
remain delegated to the CPU scheduling engine.
"""

from esinos.scheduling.models.summary import SchedulingSummary


# ============================================================
# WORKLOAD VALIDATION
# ============================================================


def _workload(
    summary: SchedulingSummary,
) -> dict[str, tuple[int, int, int]]:
    """Return the original process configuration indexed by PID.

    Each process is identified by its arrival time, burst
    duration, and priority.

    Dictionary comparison makes workload validation independent
    of the order in which processes completed execution.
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
# FCFS AND SJF PERFORMANCE COMPARISON
# ============================================================


def render_scheduling_comparison(
    fcfs: SchedulingSummary,
    sjf: SchedulingSummary,
) -> str:
    """Compare FCFS and SJF scheduling performance.

    Both summaries must represent the same process workload.

    The report includes aggregate metrics, execution orders,
    and waiting time improvement relative to FCFS.

    A zero FCFS waiting time produces an undefined percentage
    improvement, represented as N/A.

    Args:
        fcfs: Validated FCFS scheduling summary.
        sjf: Validated SJF scheduling summary.

    Returns:
        A formatted multiline comparison report.

    Raises:
        TypeError: If either argument is not a SchedulingSummary.
        ValueError: If the workloads are different.
    """
    if not isinstance(fcfs, SchedulingSummary):
        raise TypeError("fcfs must be a SchedulingSummary")

    if not isinstance(sjf, SchedulingSummary):
        raise TypeError("sjf must be a SchedulingSummary")

    if _workload(fcfs) != _workload(sjf):
        raise ValueError(
            "FCFS and SJF must use identical workloads"
        )

    # Reuse waiting time values throughout the comparison.
    fcfs_waiting = fcfs.average_waiting_time
    sjf_waiting = sjf.average_waiting_time

    metrics = (
        (
            "Average WT",
            f"{fcfs_waiting:.2f}",
            f"{sjf_waiting:.2f}",
        ),
        (
            "Average TAT",
            f"{fcfs.average_turnaround_time:.2f}",
            f"{sjf.average_turnaround_time:.2f}",
        ),
        (
            "Average RT",
            f"{fcfs.average_response_time:.2f}",
            f"{sjf.average_response_time:.2f}",
        ),
        (
            "CPU Utilization",
            f"{fcfs.cpu_utilization:.2f}%",
            f"{sjf.cpu_utilization:.2f}%",
        ),
        (
            "CPU Busy Time",
            str(fcfs.cpu_busy_time),
            str(sjf.cpu_busy_time),
        ),
        (
            "CPU Idle Time",
            str(fcfs.cpu_idle_time),
            str(sjf.cpu_idle_time),
        ),
        (
            "Makespan",
            str(fcfs.makespan),
            str(sjf.makespan),
        ),
    )

    # Positive differences indicate lower waiting time with SJF.
    difference = fcfs_waiting - sjf_waiting

    # Percentage improvement is undefined for a zero baseline.
    improvement = (
        "N/A"
        if fcfs_waiting == 0
        else f"{difference / fcfs_waiting * 100:.2f}%"
    )

    if difference > 0:
        best = "SJF"
    elif difference < 0:
        best = "FCFS"
    else:
        best = "Tie"

    # Preserve the execution order recorded in each summary.
    fcfs_order = " -> ".join(
        result.pid for result in fcfs.results
    )

    sjf_order = " -> ".join(
        result.pid for result in sjf.results
    )

    lines = [
        "FCFS VS SJF COMPARISON",
        "=" * 49,
        f"{'METRIC':<25}{'FCFS':>12}{'SJF':>12}",
        "-" * 49,
        *(
            f"{name:<25}{fcfs_value:>12}{sjf_value:>12}"
            for name, fcfs_value, sjf_value in metrics
        ),
        "=" * 49,
        "",
        "EXECUTION ORDER",
        f"FCFS: {fcfs_order}",
        f"SJF : {sjf_order}",
        "",
        "PERFORMANCE ANALYSIS",
        f"Average WT difference (FCFS - SJF): {difference:+.2f}",
        f"Average WT improvement with SJF: {improvement}",
        f"Best average WT: {best}",
    ]

    return "\n".join(lines)
