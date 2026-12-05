
"""CPU scheduling result models for ESINOS.

This module defines the shared output models used by FCFS,
SJF, Round Robin, and Priority scheduling algorithms.

GanttSegment represents a CPU execution or idle interval.
ProcessResult stores individual process execution times and
provides standard scheduling performance metrics.

Both models are immutable and independent of the scheduling
algorithm and presentation layer.
"""

from dataclasses import dataclass

from esinos.scheduling.models.process import Process


# ============================================================
# GANTT CHART SEGMENT MODEL
# ============================================================


@dataclass(frozen=True)
class GanttSegment:
    """Represent an immutable CPU execution or idle interval.

    Attributes:
        pid: Process identifier, or None for an idle interval.
        start: Inclusive starting time of the interval.
        end: Exclusive ending time of the interval.

    Each segment represents the half-open interval [start, end).
    Its duration must be strictly positive.
    """

    pid: str | None
    start: int
    end: int

    def __post_init__(self) -> None:
        """Validate the process identifier and temporal boundaries."""

        # None explicitly represents an idle CPU interval.
        if self.pid is not None:
            if not isinstance(self.pid, str) or not self.pid.strip():
                raise ValueError("pid must be a non-empty string or None")

        # Exact integer checks also reject boolean time values.
        if type(self.start) is not int or self.start < 0:
            raise ValueError("start must be a non-negative integer")

        # Zero-length and reversed execution intervals are invalid.
        if type(self.end) is not int or self.end <= self.start:
            raise ValueError("end must be greater than start")

    @property
    def duration(self) -> int:
        """Return the duration of the CPU interval."""
        return self.end - self.start

    @property
    def label(self) -> str:
        """Return the process identifier or the CPU idle label."""
        return self.pid if self.pid is not None else "IDLE"


# ============================================================
# INDIVIDUAL PROCESS SCHEDULING RESULT
# ============================================================


@dataclass(frozen=True)
class ProcessResult:
    """Represent the scheduling result of a completed process.

    Attributes:
        process: Original immutable process information.
        start_time: Time of the first CPU execution.
        completion_time: Time at which the entire CPU burst finishes.

    The model supports both preemptive and non-preemptive
    scheduling algorithms.

    Waiting, turnaround, and response times are derived from
    the original process parameters and recorded execution times.
    """

    process: Process
    start_time: int
    completion_time: int

    # ========================================================
    # 1. RESULT VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate process information and execution times."""

        if not isinstance(self.process, Process):
            raise TypeError("process must be a Process instance")

        if type(self.start_time) is not int:
            raise ValueError("start_time must be an integer")

        if type(self.completion_time) is not int:
            raise ValueError("completion_time must be an integer")

        # A process cannot execute before entering the system.
        if self.start_time < self.process.arrival_time:
            raise ValueError("start_time cannot be before arrival_time")

        # Completion must allow enough time for the full CPU burst.
        # Preemptive scheduling may introduce additional delays
        # between the first execution and final completion.
        if self.completion_time < self.start_time + self.process.burst_time:
            raise ValueError(
                "completion_time is too early for the CPU burst"
            )

    # ========================================================
    # 2. PROCESS IDENTIFICATION
    # ========================================================

    @property
    def pid(self) -> str:
        """Return the original process identifier."""
        return self.process.pid

    # ========================================================
    # 3. SCHEDULING PERFORMANCE METRICS
    # ========================================================

    @property
    def turnaround_time(self) -> int:
        """Return the total time from arrival to completion.

        Formula:
            Turnaround Time = Completion Time - Arrival Time
        """
        return self.completion_time - self.process.arrival_time

    @property
    def waiting_time(self) -> int:
        """Return the total time spent waiting for CPU execution.

        Formula:
            Waiting Time = Turnaround Time - Burst Time

        For preemptive scheduling, this includes waiting periods
        between successive CPU execution slices.
        """
        return self.turnaround_time - self.process.burst_time

    @property
    def response_time(self) -> int:
        """Return the delay before the first CPU execution.

        Formula:
            Response Time = First Start Time - Arrival Time

        Subsequent preemptions do not affect the response time.
        """
        return self.start_time - self.process.arrival_time
