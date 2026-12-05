
"""Process model for ESINOS CPU scheduling.

This module defines the immutable process representation shared
by FCFS, SJF, Round Robin, and Priority scheduling algorithms.

A process contains its original scheduling parameters, while
execution results and performance metrics are managed separately.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Process:
    """Represent a process in the ESINOS scheduling simulator.

    Attributes:
        pid: Non-empty process identifier.
        arrival_time: Time at which the process becomes ready.
            Must be a non-negative integer.
        burst_time: Total required CPU execution time.
            Must be a strictly positive integer.
        priority: Numerical scheduling priority.
            Lower values indicate higher priorities, with 1
            representing the highest priority.

    Process attributes remain unchanged throughout the simulation.
    Scheduling algorithms maintain their execution state separately.
    """

    pid: str
    arrival_time: int
    burst_time: int
    priority: int = 1

    def __post_init__(self) -> None:
        """Validate the process attributes during initialization.

        Raises:
            ValueError: If any process attribute is invalid.
        """

        # Reject invalid, empty, or whitespace-only identifiers.
        if not isinstance(self.pid, str) or not self.pid.strip():
            raise ValueError("pid must be a non-empty string")

        # Exact integer checks also reject boolean values.
        if type(self.arrival_time) is not int or self.arrival_time < 0:
            raise ValueError(
                "arrival_time must be a non-negative integer"
            )

        if type(self.burst_time) is not int or self.burst_time <= 0:
            raise ValueError("burst_time must be a positive integer")

        if type(self.priority) is not int or self.priority < 1:
            raise ValueError("priority must be a positive integer")
