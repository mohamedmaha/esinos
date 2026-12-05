
from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_result import PageReplacementResult


@dataclass(frozen=True, slots=True)
class ReplacementComparison:
    """Compare three page replacement simulations."""

    references: tuple[int, ...]
    frame_count: int

    fifo: PageReplacementResult
    lru: PageReplacementResult
    optimal: PageReplacementResult

    @property
    def results(self) -> tuple[PageReplacementResult, ...]:
        return (
            self.fifo,
            self.lru,
            self.optimal,
        )

    @property
    def minimum_faults(self) -> int:
        return min(
            result.page_faults
            for result in self.results
        )

    @property
    def best_algorithms(self) -> tuple[str, ...]:
        """Return all algorithms with minimum faults."""

        return tuple(
            result.algorithm
            for result in self.results
            if result.page_faults == self.minimum_faults
        )

    def get_result(
        self,
        algorithm: str,
    ) -> PageReplacementResult:

        for result in self.results:

            if result.algorithm == algorithm:
                return result

        raise ValueError(
            f"unknown algorithm: {algorithm}"
        )

    def extra_faults(self, algorithm: str) -> int:
        """Additional faults compared with OPT."""

        result = self.get_result(algorithm)

        return (
            result.page_faults
            - self.optimal.page_faults
        )

    def optimal_reduction(
        self,
        algorithm: str,
    ) -> float:
        """Percentage of faults avoided by using OPT."""

        result = self.get_result(algorithm)

        if result.page_faults == 0:
            return 0.0

        return (
            self.extra_faults(algorithm)
            / result.page_faults
            * 100
        )


def compare_replacement(
    references: Iterable[int],
    frame_count: int,
) -> ReplacementComparison:
    """Compare FIFO, LRU and OPT on the same workload."""

    if isinstance(references, (str, bytes)):
        raise TypeError(
            "references must contain integers"
        )

    # Materialize once to support generators
    references = tuple(references)

    return ReplacementComparison(
        references=references,
        frame_count=frame_count,
        fifo=simulate_fifo(references, frame_count),
        lru=simulate_lru(references, frame_count),
        optimal=simulate_optimal(references, frame_count),
    )


def compare_frame_capacities(
    references: Iterable[int],
    min_frames: int,
    max_frames: int,
) -> tuple[ReplacementComparison, ...]:
    """Compare algorithms across a range of capacities."""

    if type(min_frames) is not int:
        raise TypeError(
            "min_frames must be an integer"
        )

    if type(max_frames) is not int:
        raise TypeError(
            "max_frames must be an integer"
        )

    if min_frames <= 0:
        raise ValueError(
            "min_frames must be positive"
        )

    if max_frames < min_frames:
        raise ValueError(
            "max_frames must be >= min_frames"
        )

    if isinstance(references, (str, bytes)):
        raise TypeError(
            "references must contain integers"
        )

    references = tuple(references)

    return tuple(
        compare_replacement(references, frame_count)
        for frame_count in range(
            min_frames,
            max_frames + 1,
        )
    )
