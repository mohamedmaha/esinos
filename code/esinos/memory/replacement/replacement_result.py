
"""Page replacement simulation results for ESINOS.

This module defines the common result models used by FIFO,
LRU, and Optimal page replacement algorithms.

Each simulation records individual memory accesses as immutable
snapshots and provides aggregated performance statistics.

The result models are independent of the replacement policy
and the user interface.
"""

from dataclasses import dataclass


# ============================================================
# INDIVIDUAL PAGE REPLACEMENT STEP
# ============================================================


@dataclass(frozen=True, slots=True)
class PageReplacementStep:
    """Represent an immutable snapshot of one page access.

    Attributes:
        step_number: Sequential access number, starting from one.
        page: Requested logical page number.
        frame_number: Physical frame containing the requested page
            after the access.
        frames: Complete physical memory state after the access.
            None represents an unoccupied frame.
        hit: Whether the requested page was already resident.
        evicted_page: Replaced page, or None if no eviction occurred.
    """

    step_number: int
    page: int
    frame_number: int
    frames: tuple[int | None, ...]
    hit: bool
    evicted_page: int | None = None

    @property
    def page_fault(self) -> bool:
        """Return whether the requested page was absent from memory."""
        return not self.hit


# ============================================================
# COMPLETE PAGE REPLACEMENT SIMULATION RESULT
# ============================================================


@dataclass(frozen=True, slots=True)
class PageReplacementResult:
    """Represent the complete result of a page replacement simulation.

    Attributes:
        algorithm: Identifier of the replacement algorithm.
        frame_count: Number of available physical memory frames.
        steps: Ordered history of all simulated page accesses.

    Performance statistics are derived from the recorded steps
    rather than stored as separate mutable counters.
    """

    algorithm: str
    frame_count: int
    steps: tuple[PageReplacementStep, ...]

    # ========================================================
    # 1. ACCESS STATISTICS
    # ========================================================

    @property
    def total_references(self) -> int:
        """Return the total number of simulated page accesses."""
        return len(self.steps)

    @property
    def page_hits(self) -> int:
        """Return the number of accesses to resident pages."""
        return sum(step.hit for step in self.steps)

    @property
    def page_faults(self) -> int:
        """Return the number of accesses to non-resident pages.

        Every simulated access is either a hit or a page fault.
        """
        return self.total_references - self.page_hits

    @property
    def replacements(self) -> int:
        """Return the number of page evictions.

        Loading a missing page into a free frame causes a page
        fault but does not count as a replacement.
        """
        # Page zero is valid, so eviction must be checked
        # explicitly against None.
        return sum(
            step.evicted_page is not None
            for step in self.steps
        )

    # ========================================================
    # 2. PERFORMANCE RATES
    # ========================================================

    @property
    def hit_rate(self) -> float:
        """Return the percentage of successful page accesses.

        An empty simulation has a hit rate of zero.
        """
        total = self.total_references

        if total == 0:
            return 0.0

        return self.page_hits / total * 100

    @property
    def fault_rate(self) -> float:
        """Return the percentage of accesses causing page faults.

        An empty simulation has a fault rate of zero.
        """
        total = self.total_references

        if total == 0:
            return 0.0

        return self.page_faults / total * 100

    # ========================================================
    # 3. FINAL PHYSICAL MEMORY STATE
    # ========================================================

    @property
    def final_frames(self) -> tuple[int | None, ...]:
        """Return the physical memory state after the final access.

        If no accesses were simulated, all frames remain empty.
        """
        if not self.steps:
            return (None,) * self.frame_count

        return self.steps[-1].frames
