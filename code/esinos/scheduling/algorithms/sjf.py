
"""Non-preemptive Shortest Job First CPU scheduling for ESINOS.

SJF selects the process with the shortest CPU burst among
processes that have already arrived.

Selection rules:
    1. Shortest CPU burst time.
    2. Earliest arrival time.
    3. Original input order.

Once selected, a process executes until completion without
preemption.

The simulation records individual process results, CPU execution
segments, and idle periods.
"""

from collections.abc import Sequence

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.result import GanttSegment, ProcessResult


# ============================================================
# INPUT VALIDATION
# ============================================================


def _validate_processes(
    processes: Sequence[Process],
) -> None:
    """Validate the process collection before SJF scheduling.

    The workload must be a non-empty sequence of Process
    instances with unique process identifiers.

    Raises:
        TypeError: If the collection or its elements are invalid.
        ValueError: If the sequence is empty or contains
            duplicate process identifiers.
    """
    if not isinstance(processes, Sequence) or isinstance(
        processes, (str, bytes)
    ):
        raise TypeError("processes must be a sequence")

    if len(processes) == 0:
        raise ValueError("processes cannot be empty")

    seen_pids: set[str] = set()

    for process in processes:
        if not isinstance(process, Process):
            raise TypeError("all elements must be Process objects")

        if process.pid in seen_pids:
            raise ValueError(f"duplicate process ID: {process.pid}")

        seen_pids.add(process.pid)


# ============================================================
# READY PROCESS SELECTION
# ============================================================


def _select_shortest_ready(
    pending: Sequence[Process],
    current_time: int,
) -> Process | None:
    """Select the shortest process that has already arrived.

    Equal burst times are resolved using arrival time.
    If both values are identical, the original relative
    input order is preserved.

    Returns:
        The selected process, or None if no process is ready.
    """

    # Filter eligible processes without creating an intermediate list.
    ready = (
        process
        for process in pending
        if process.arrival_time <= current_time
    )

    # min() preserves the first encountered candidate on equal keys.
    # The default value handles periods without ready processes.
    return min(
        ready,
        key=lambda process: (
            process.burst_time,
            process.arrival_time,
        ),
        default=None,
    )


# ============================================================
# NON-PREEMPTIVE SJF SCHEDULING
# ============================================================


def schedule_sjf(
    processes: Sequence[Process],
) -> tuple[list[ProcessResult], list[GanttSegment]]:
    """Simulate non-preemptive Shortest Job First scheduling.

    At each scheduling decision, the shortest ready process
    is selected and executed until its CPU burst is complete.

    Newly arriving processes cannot interrupt a running process,
    even when their CPU burst is shorter.

    Args:
        processes: Non-empty sequence of processes with unique PIDs.

    Returns:
        A tuple containing:
            - Individual process scheduling results.
            - Chronologically ordered Gantt chart segments,
              including CPU idle periods.

    Raises:
        TypeError: If the collection or its elements are invalid.
        ValueError: If the sequence is empty or contains
            duplicate process identifiers.
    """

    _validate_processes(processes)

    # Copy the workload to preserve the original input sequence.
    pending: list[Process] = list(processes)

    results: list[ProcessResult] = []
    gantt: list[GanttSegment] = []

    current_time = 0

    # Continue until every process has completed.
    while pending:
        selected = _select_shortest_ready(pending, current_time)

        # No process is ready: record an idle interval and advance
        # directly to the next process arrival.
        if selected is None:
            next_arrival = min(
                process.arrival_time
                for process in pending
            )

            gantt.append(
                GanttSegment(
                    pid=None,
                    start=current_time,
                    end=next_arrival,
                )
            )

            current_time = next_arrival
            continue

        # Execute the selected process without preemption.
        start_time = current_time
        completion_time = start_time + selected.burst_time

        # Record execution times for scheduling performance metrics.
        results.append(
            ProcessResult(
                process=selected,
                start_time=start_time,
                completion_time=completion_time,
            )
        )

        # Preserve the execution interval for the Gantt chart.
        gantt.append(
            GanttSegment(
                pid=selected.pid,
                start=start_time,
                end=completion_time,
            )
        )

        # Advance the simulation clock and remove the finished process.
        current_time = completion_time
        pending.remove(selected)

    return results, gantt
