
"""Round Robin CPU scheduling for ESINOS.

Round Robin (RR) is a preemptive scheduling algorithm that assigns
each ready process a limited execution interval called a quantum.

Processes that do not complete within their allocated quantum are
returned to the end of the ready queue.

Scheduling rules:
    - Ready processes are executed in FIFO order.
    - Equal arrival times preserve the original input order.
    - New arrivals are enqueued before the interrupted process
      is returned to the ready queue.
    - Context-switch overhead is assumed to be zero.

The simulation records individual process results, execution
segments, and CPU idle intervals.
"""

from collections import deque
from collections.abc import Sequence

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.result import GanttSegment, ProcessResult


# ============================================================
# INPUT VALIDATION
# ============================================================


def _validate_rr_inputs(
    processes: Sequence[Process],
    quantum: int,
) -> None:
    """Validate the process collection and scheduling quantum.

    The workload must be a non-empty sequence of Process
    instances with unique identifiers.

    The quantum must be a strictly positive integer.

    Raises:
        TypeError: If an input has an invalid type.
        ValueError: If the workload is empty, contains duplicate
            process identifiers, or has a non-positive quantum.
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

    # Exact integer comparison rejects boolean quantum values.
    if type(quantum) is not int:
        raise TypeError("quantum must be an integer")

    if quantum <= 0:
        raise ValueError("quantum must be positive")


# ============================================================
# PROCESS ARRIVAL MANAGEMENT
# ============================================================


def _enqueue_arrivals(
    ordered: Sequence[Process],
    next_index: int,
    current_time: int,
    ready: deque[Process],
) -> int:
    """Append newly arrived processes to the ready queue.

    Preconditions:
        - The process sequence is sorted by arrival time.
        - Equal arrival times preserve the original input order.
        - next_index identifies the first process that has not
          yet been admitted to the ready queue.

    Returns:
        The updated index of the next pending arrival.
    """

    # Each process is admitted exactly once, including processes
    # arriving precisely at the current scheduling boundary.
    while (
        next_index < len(ordered)
        and ordered[next_index].arrival_time <= current_time
    ):
        ready.append(ordered[next_index])
        next_index += 1

    return next_index


# ============================================================
# ROUND ROBIN SCHEDULING
# ============================================================


def schedule_rr(
    processes: Sequence[Process],
    quantum: int,
) -> tuple[list[ProcessResult], list[GanttSegment]]:
    """Simulate preemptive Round Robin CPU scheduling.

    Each ready process executes for at most one quantum.

    If its CPU burst is not completed, the process is appended
    to the end of the ready queue after admitting new arrivals.

    Args:
        processes: Non-empty sequence of processes with unique PIDs.
        quantum: Maximum execution duration of one CPU time slice.

    Returns:
        A tuple containing:
            - Individual process results in completion order.
            - Chronologically ordered Gantt chart segments,
              including CPU idle periods.

    Context-switch overhead is not included in the simulation.
    """

    # ========================================================
    # 1. INPUT VALIDATION AND PROCESS ORDERING
    # ========================================================

    _validate_rr_inputs(processes, quantum)

    # Stable sorting preserves the input order of simultaneous
    # process arrivals without modifying the original sequence.
    ordered = sorted(
        processes,
        key=lambda process: process.arrival_time,
    )

    # ========================================================
    # 2. SIMULATION INITIALIZATION
    # ========================================================

    # FIFO queue of processes eligible for CPU execution.
    ready: deque[Process] = deque()

    # Track unfinished CPU burst time independently of the
    # original Process objects.
    remaining_time: dict[str, int] = {
        process.pid: process.burst_time
        for process in ordered
    }

    # Preserve the first execution time of each process.
    # This is required to calculate its response time.
    first_start_time: dict[str, int] = {}

    results: list[ProcessResult] = []
    gantt: list[GanttSegment] = []

    current_time = 0

    # Index of the next process that has not yet arrived.
    next_index = 0

    # ========================================================
    # 3. SCHEDULING LOOP
    # ========================================================

    while len(results) < len(ordered):
        next_index = _enqueue_arrivals(
            ordered,
            next_index,
            current_time,
            ready,
        )

        # ----------------------------------------------------
        # CPU idle handling
        # ----------------------------------------------------

        if not ready:
            # Unfinished processes exist, but none are ready.
            # Advance directly to the next arrival.
            next_arrival = ordered[next_index].arrival_time

            gantt.append(
                GanttSegment(
                    pid=None,
                    start=current_time,
                    end=next_arrival,
                )
            )

            current_time = next_arrival
            continue

        # ----------------------------------------------------
        # Ready process selection
        # ----------------------------------------------------

        process = ready.popleft()
        pid = process.pid

        # Record only the first execution, even when a process
        # requires multiple CPU time slices.
        first_start_time.setdefault(pid, current_time)

        # ----------------------------------------------------
        # CPU time slice execution
        # ----------------------------------------------------

        # A process executes for one quantum at most, or less
        # if its remaining CPU burst is shorter.
        execution_time = min(quantum, remaining_time[pid])

        start_time = current_time
        current_time += execution_time

        remaining_time[pid] -= execution_time

        # Preserve every execution slice as a separate segment.
        gantt.append(
            GanttSegment(
                pid=pid,
                start=start_time,
                end=current_time,
            )
        )

        # ----------------------------------------------------
        # Admit new arrivals
        # ----------------------------------------------------

        # Processes arriving during or exactly at the end of
        # the time slice must be enqueued before requeuing
        # the interrupted process.
        next_index = _enqueue_arrivals(
            ordered,
            next_index,
            current_time,
            ready,
        )

        # ----------------------------------------------------
        # Process completion or preemption
        # ----------------------------------------------------

        if remaining_time[pid] == 0:
            # Record the completed process using its original
            # first execution time and final completion time.
            results.append(
                ProcessResult(
                    process=process,
                    start_time=first_start_time[pid],
                    completion_time=current_time,
                )
            )

        else:
            # The process still requires CPU time and must wait
            # for its next turn in the ready queue.
            ready.append(process)

    # ========================================================
    # 4. FINAL SCHEDULING RESULTS
    # ========================================================

    return results, gantt
