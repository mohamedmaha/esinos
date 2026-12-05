
"""First Come, First Served CPU scheduling for ESINOS.

FCFS is a non-preemptive scheduling algorithm that executes
processes in ascending arrival-time order.

Once a process starts executing, it retains the CPU until
its entire burst time has been completed.

Processes with identical arrival times preserve their original
input order.

The simulation records individual process results, execution
intervals, and CPU idle periods.
"""

from collections.abc import Sequence

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.result import GanttSegment, ProcessResult


# ============================================================
# FIRST COME, FIRST SERVED SCHEDULING
# ============================================================


def schedule_fcfs(
    processes: Sequence[Process],
) -> tuple[list[ProcessResult], list[GanttSegment]]:
    """Simulate non-preemptive FCFS CPU scheduling.

    Processes are executed in arrival order. When multiple
    processes have the same arrival time, their original
    input order determines their execution order.

    Args:
        processes: Non-empty sequence of processes with unique
            process identifiers.

    Returns:
        A tuple containing:
            - Individual process scheduling results.
            - Chronologically ordered Gantt chart segments,
              including CPU idle periods.

    Raises:
        TypeError: If an item is not a Process instance.
        ValueError: If the sequence is empty or contains
            duplicate process identifiers.
    """

    # ========================================================
    # 1. INPUT VALIDATION
    # ========================================================

    if not processes:
        raise ValueError("At least one process is required")

    seen_pids: set[str] = set()

    for process in processes:
        if not isinstance(process, Process):
            raise TypeError("All items must be Process instances")

        # Every process must have a unique identifier.
        if process.pid in seen_pids:
            raise ValueError(
                f"Duplicate process identifier: {process.pid}"
            )

        seen_pids.add(process.pid)

    # ========================================================
    # 2. PROCESS ORDERING
    # ========================================================

    # Python's stable sorting preserves the original input order
    # when two or more processes have identical arrival times.
    ordered_processes = sorted(
        processes,
        key=lambda process: process.arrival_time,
    )

    # ========================================================
    # 3. SIMULATION INITIALIZATION
    # ========================================================

    # The simulation clock starts at time zero.
    current_time = 0

    # Store individual process results and CPU timeline segments.
    results: list[ProcessResult] = []
    gantt: list[GanttSegment] = []

    # ========================================================
    # 4. PROCESS EXECUTION
    # ========================================================

    for process in ordered_processes:

        # Record an idle interval if the next process has not
        # arrived when the CPU becomes available.
        if current_time < process.arrival_time:
            gantt.append(
                GanttSegment(
                    pid=None,
                    start=current_time,
                    end=process.arrival_time,
                )
            )

            # Advance directly to the next process arrival.
            current_time = process.arrival_time

        # FCFS is non-preemptive: the selected process runs
        # continuously until its complete CPU burst finishes.
        start_time = current_time
        completion_time = start_time + process.burst_time

        # Record the execution times used to calculate individual
        # waiting, turnaround, and response times.
        results.append(
            ProcessResult(
                process=process,
                start_time=start_time,
                completion_time=completion_time,
            )
        )

        # Record the process execution interval for the Gantt chart.
        gantt.append(
            GanttSegment(
                pid=process.pid,
                start=start_time,
                end=completion_time,
            )
        )

        # The CPU becomes available when the current process finishes.
        current_time = completion_time

    # ========================================================
    # 5. FINAL SCHEDULING RESULTS
    # ========================================================

    return results, gantt
