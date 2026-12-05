
"""Non-preemptive Priority CPU scheduling for ESINOS.

The scheduler selects the highest-priority process among those
that have already arrived.

Selection rules:
    1. Lower numerical values represent higher priorities.
    2. Earlier arrival times resolve equal priorities.
    3. Original input order resolves remaining ties.

Once selected, a process executes until its CPU burst is complete.
The simulation also records CPU idle periods and individual
process execution results.
"""

from collections.abc import Sequence

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.result import GanttSegment, ProcessResult


# ============================================================
# INPUT VALIDATION
# ============================================================


def _validate_priority_inputs(
    processes: Sequence[Process],
) -> None:
    """Validate the process collection before scheduling.

    The collection must be a non-empty sequence of Process
    instances with unique process identifiers.

    Raises:
        TypeError: If the collection or an element has an invalid type.
        ValueError: If the sequence is empty or contains duplicate PIDs.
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


def _select_highest_priority_ready(
    pending: Sequence[Process],
    current_time: int,
) -> Process | None:
    """Select the highest-priority process that has already arrived.

    Lower numerical priority values are preferred.

    Equal priorities are resolved by arrival time. If both
    values are identical, the original input order is preserved.

    Returns:
        The selected process, or None if no process is ready.
    """

    # Only processes that have arrived are eligible for execution.
    ready = (
        process
        for process in pending
        if process.arrival_time <= current_time
    )

    # min() retains the first encountered candidate on equal keys.
    # This preserves the original input order for remaining ties.
    return min(
        ready,
        key=lambda process: (
            process.priority,
            process.arrival_time,
        ),
        default=None,
    )


# ============================================================
# NON-PREEMPTIVE PRIORITY SCHEDULING
# ============================================================


def schedule_priority(
    processes: Sequence[Process],
) -> tuple[list[ProcessResult], list[GanttSegment]]:
    """Simulate non-preemptive Priority CPU scheduling.

    At each scheduling decision, the highest-priority ready
    process is selected and executed until completion.

    Newly arriving processes cannot interrupt a running process,
    even if they have a higher priority.

    Args:
        processes: Non-empty sequence of processes with unique PIDs.

    Returns:
        A tuple containing:
            - Individual process scheduling results.
            - Chronologically ordered Gantt chart segments,
              including CPU idle periods.

    Raises:
        TypeError: If the input collection or its elements are invalid.
        ValueError: If the sequence is empty or contains duplicate PIDs.
    """

    # Validate the complete workload before starting the simulation.
    _validate_priority_inputs(processes)

    # Copy the input sequence so scheduling does not modify it.
    # The remaining processes retain their original relative order.
    pending: list[Process] = list(processes)

    results: list[ProcessResult] = []
    gantt: list[GanttSegment] = []

    current_time = 0

    # Continue scheduling until every process has completed.
    while pending:
        selected = _select_highest_priority_ready(
            pending,
            current_time,
        )

        # No process is ready: advance directly to the next arrival.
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
        current_time += selected.burst_time

        # Record the CPU execution interval.
        gantt.append(
            GanttSegment(
                pid=selected.pid,
                start=start_time,
                end=current_time,
            )
        )

        # Preserve the execution times used by scheduling metrics.
        results.append(
            ProcessResult(
                process=selected,
                start_time=start_time,
                completion_time=current_time,
            )
        )

        # Remove the completed process from future scheduling decisions.
        pending.remove(selected)

    return results, gantt
