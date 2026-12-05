
"""CPU scheduling summary and consistency validation for ESINOS.

This module combines individual process results and chronological
Gantt chart segments into a complete scheduling simulation.

The summary validates the consistency between execution intervals
and individual process results before providing aggregated
performance metrics.

It supports both preemptive and non-preemptive scheduling
algorithms.
"""

from dataclasses import dataclass

from esinos.scheduling.models.result import GanttSegment, ProcessResult


@dataclass(frozen=True)
class SchedulingSummary:
    """Represent a validated CPU scheduling simulation.

    Attributes:
        results: Individual results of all completed processes.
        gantt: Chronologically ordered CPU execution and idle segments.

    The summary ensures that:

        - Scheduling collections are valid and non-empty.
        - The Gantt timeline starts at zero and is continuous.
        - Every process has a unique result.
        - Every executed process has a corresponding result.
        - Recorded execution durations match CPU burst times.
        - First execution and completion times match the timeline.

    Performance metrics are computed directly from the validated
    simulation data.
    """

    results: tuple[ProcessResult, ...]
    gantt: tuple[GanttSegment, ...]

    # ========================================================
    # 1. CONSISTENCY VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate the complete scheduling simulation."""
        self._validate_collections()
        self._validate_timeline()
        self._validate_process_execution()

    def _validate_collections(self) -> None:
        """Validate collection types, contents, and non-emptiness."""
        if not isinstance(self.results, tuple):
            raise TypeError("results must be a tuple")

        if not isinstance(self.gantt, tuple):
            raise TypeError("gantt must be a tuple")

        if not self.results or not self.gantt:
            raise ValueError("Scheduling data cannot be empty")

        if any(
            not isinstance(result, ProcessResult)
            for result in self.results
        ):
            raise TypeError("Invalid process result")

        if any(
            not isinstance(segment, GanttSegment)
            for segment in self.gantt
        ):
            raise TypeError("Invalid Gantt segment")

    def _validate_timeline(self) -> None:
        """Ensure that the CPU timeline is chronological and continuous.

        The timeline must start at zero. Every segment must begin
        exactly where the preceding segment ends.

        Idle periods must be represented explicitly rather than
        omitted from the timeline.
        """
        if self.gantt[0].start != 0:
            raise ValueError("Gantt timeline must start at 0")

        # Compare each segment with its immediate successor.
        # This rejects both gaps and overlapping intervals.
        for previous, current in zip(self.gantt, self.gantt[1:]):
            if current.start != previous.end:
                raise ValueError("Gantt segments must be continuous")

    def _validate_process_execution(self) -> None:
        """Verify consistency between process results and CPU execution.

        Each process must have exactly one result, although it may
        appear in multiple Gantt segments under preemptive scheduling.

        The accumulated execution duration, first execution time,
        and final completion time must match its recorded result.
        """
        process_ids = [result.pid for result in self.results]

        if len(process_ids) != len(set(process_ids)):
            raise ValueError("Duplicate process results")

        # Aggregate execution information by process identifier.
        cpu_durations: dict[str, int] = {
            pid: 0 for pid in process_ids
        }

        first_start: dict[str, int] = {}
        last_end: dict[str, int] = {}

        for segment in self.gantt:
            pid = segment.pid

            # Idle intervals do not belong to any process.
            if pid is None:
                continue

            if pid not in cpu_durations:
                raise ValueError("Unknown process in Gantt")

            # A process may execute through multiple time slices.
            cpu_durations[pid] += segment.duration

            # Preserve only the first execution time.
            first_start.setdefault(pid, segment.start)

            # The latest segment determines the final completion time.
            last_end[pid] = segment.end

        # Compare the recorded results against the execution timeline.
        for result in self.results:
            pid = result.pid

            if cpu_durations[pid] != result.process.burst_time:
                raise ValueError(f"CPU duration mismatch for {pid}")

            if first_start.get(pid) != result.start_time:
                raise ValueError(f"Start time mismatch for {pid}")

            if last_end.get(pid) != result.completion_time:
                raise ValueError(f"Completion time mismatch for {pid}")

    # ========================================================
    # 2. PROCESS STATISTICS
    # ========================================================

    @property
    def process_count(self) -> int:
        """Return the total number of completed processes."""
        return len(self.results)

    @property
    def average_waiting_time(self) -> float:
        """Return the mean CPU waiting time across all processes."""
        return (
            sum(result.waiting_time for result in self.results)
            / self.process_count
        )

    @property
    def average_turnaround_time(self) -> float:
        """Return the mean arrival-to-completion time."""
        return (
            sum(result.turnaround_time for result in self.results)
            / self.process_count
        )

    @property
    def average_response_time(self) -> float:
        """Return the mean delay before the first CPU execution."""
        return (
            sum(result.response_time for result in self.results)
            / self.process_count
        )

    # ========================================================
    # 3. CPU PERFORMANCE STATISTICS
    # ========================================================

    @property
    def cpu_busy_time(self) -> int:
        """Return the total time spent executing processes."""
        return sum(
            segment.duration
            for segment in self.gantt
            if segment.pid is not None
        )

    @property
    def cpu_idle_time(self) -> int:
        """Return the total time during which the CPU was idle."""
        return sum(
            segment.duration
            for segment in self.gantt
            if segment.pid is None
        )

    @property
    def makespan(self) -> int:
        """Return the total duration of the scheduling timeline.

        Because the validated timeline starts at zero, its final
        ending time equals the makespan.
        """
        return self.gantt[-1].end

    @property
    def cpu_utilization(self) -> float:
        """Return the percentage of time spent executing processes.

        Formula:
            CPU utilization = Busy Time / Makespan * 100
        """
        return (self.cpu_busy_time / self.makespan) * 100
