
"""Comparative analysis of page replacement algorithms for ESINOS.

This module compares FIFO, LRU, and Optimal page replacement
under identical workload and memory capacity conditions.

It provides performance indicators for identifying the algorithms
with the fewest page faults, measuring additional faults relative
to OPT, and evaluating the impact of different frame capacities.

OPT serves as the theoretical performance baseline.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal
from esinos.memory.replacement.replacement_result import PageReplacementResult


# ============================================================
# REPLACEMENT COMPARISON MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class ReplacementComparison:
    """Represent a comparison of FIFO, LRU, and OPT simulations.

    Attributes:
        references: Shared page reference sequence.
        frame_count: Number of available physical memory frames.
        fifo: FIFO simulation result.
        lru: LRU simulation result.
        optimal: Optimal simulation result.

    Comparisons produced by compare_replacement() use the same
    reference sequence and frame capacity for all three algorithms.
    """

    references: tuple[int, ...]
    frame_count: int

    fifo: PageReplacementResult
    lru: PageReplacementResult
    optimal: PageReplacementResult

    # ========================================================
    # 1. SIMULATION RESULTS
    # ========================================================

    @property
    def results(self) -> tuple[PageReplacementResult, ...]:
        """Return all simulation results in FIFO, LRU, OPT order."""
        return self.fifo, self.lru, self.optimal

    # ========================================================
    # 2. COMPARATIVE PERFORMANCE INDICATORS
    # ========================================================

    @property
    def minimum_faults(self) -> int:
        """Return the smallest page fault count among all algorithms."""
        return min(
            result.page_faults for result in self.results
        )

    @property
    def best_algorithms(self) -> tuple[str, ...]:
        """Return every algorithm achieving the minimum fault count.

        Multiple algorithms may achieve the same performance.
        All tied algorithms are retained in comparison order.
        """
        minimum = self.minimum_faults

        return tuple(
            result.algorithm
            for result in self.results
            if result.page_faults == minimum
        )

    # ========================================================
    # 3. ALGORITHM RESULT LOOKUP
    # ========================================================

    def get_result(self, algorithm: str) -> PageReplacementResult:
        """Retrieve a simulation result by its algorithm identifier.

        Supported identifiers are FIFO, LRU, and OPT for
        comparisons produced by compare_replacement().

        Algorithm identifiers are case-sensitive.

        Raises:
            ValueError: If the requested algorithm is unknown.
        """
        for result in self.results:
            if result.algorithm == algorithm:
                return result

        raise ValueError(f"unknown algorithm: {algorithm}")

    # ========================================================
    # 4. OPTIMAL BASELINE ANALYSIS
    # ========================================================

    def extra_faults(self, algorithm: str) -> int:
        """Return additional page faults relative to OPT.

        Formula:
            extra faults = algorithm faults - optimal faults
        """
        result = self.get_result(algorithm)

        return result.page_faults - self.optimal.page_faults

    def optimal_reduction(self, algorithm: str) -> float:
        """Return the percentage of faults avoided by using OPT.

        Formula:
            reduction = (algorithm faults - optimal faults)
                        / algorithm faults * 100

        Returns zero when the selected algorithm has no page faults,
        avoiding division by zero.
        """
        result = self.get_result(algorithm)
        page_faults = result.page_faults

        if page_faults == 0:
            return 0.0

        extra_faults = page_faults - self.optimal.page_faults

        return extra_faults / page_faults * 100


# ============================================================
# SINGLE-CAPACITY COMPARISON
# ============================================================


def compare_replacement(
    references: Iterable[int],
    frame_count: int,
) -> ReplacementComparison:
    """Compare FIFO, LRU, and OPT under identical conditions.

    Each algorithm receives the same reference sequence and
    number of physical memory frames.

    Args:
        references: Iterable of non-negative logical page numbers.
        frame_count: Number of available physical memory frames.

    Returns:
        A comparison containing all three simulation results.

    Input validation is delegated to the individual simulators,
    except for the shared reference sequence preparation.
    """
    if isinstance(references, (str, bytes)):
        raise TypeError("references must contain integers")

    # Materialize the iterable once so that generators can be
    # reused safely by all three simulation algorithms.
    references = tuple(references)

    return ReplacementComparison(
        references=references,
        frame_count=frame_count,
        fifo=simulate_fifo(references, frame_count),
        lru=simulate_lru(references, frame_count),
        optimal=simulate_optimal(references, frame_count),
    )


# ============================================================
# MULTI-CAPACITY COMPARISON
# ============================================================


def compare_frame_capacities(
    references: Iterable[int],
    min_frames: int,
    max_frames: int,
) -> tuple[ReplacementComparison, ...]:
    """Compare page replacement algorithms across frame capacities.

    The reference sequence remains unchanged while the number
    of available physical frames varies.

    Both capacity boundaries are inclusive.

    Args:
        references: Iterable of non-negative logical page numbers.
        min_frames: Smallest frame capacity to evaluate.
        max_frames: Largest frame capacity to evaluate.

    Returns:
        Comparison results ordered by increasing frame capacity.

    This analysis can reveal the effect of memory capacity on
    page fault counts, including Belady's anomaly in FIFO.
    """

    # Validate both capacity types before their values.
    if type(min_frames) is not int:
        raise TypeError("min_frames must be an integer")

    if type(max_frames) is not int:
        raise TypeError("max_frames must be an integer")

    if min_frames <= 0:
        raise ValueError("min_frames must be positive")

    if max_frames < min_frames:
        raise ValueError("max_frames must be >= min_frames")

    if isinstance(references, (str, bytes)):
        raise TypeError("references must contain integers")

    # Preserve one workload across every tested capacity.
    references = tuple(references)

    return tuple(
        compare_replacement(references, frame_count)
        for frame_count in range(min_frames, max_frames + 1)
    )
