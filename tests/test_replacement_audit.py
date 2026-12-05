
import random

from functools import lru_cache
from itertools import product

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_comparison import compare_replacement


SIMULATORS = {
    "FIFO": simulate_fifo,
    "LRU": simulate_lru,
    "OPT": simulate_optimal,
}


def exhaustive_minimum_faults(references, frame_count):
    """
    Compute the true minimum number of page faults
    by exploring every possible replacement.
    """

    references = tuple(references)

    @lru_cache(maxsize=None)
    def solve(index, resident):

        # End of the reference string
        if index == len(references):
            return 0

        page = references[index]

        # CASE A: Page Hit
        if page in resident:
            return solve(index + 1, resident)

        # CASE B: Free frame available
        if len(resident) < frame_count:

            updated = resident | {page}

            return 1 + solve(
                index + 1,
                updated,
            )

        # CASE C: Explore every possible victim
        possibilities = []

        for victim in resident:

            updated = (
                resident - {victim}
            ) | {page}

            faults = 1 + solve(
                index + 1,
                updated,
            )

            possibilities.append(faults)

        return min(possibilities)

    return solve(0, frozenset())

def assert_valid_simulation(
    result,
    references,
    frame_count,
):
    """Verify every step of a replacement simulation."""

    assert result.frame_count == frame_count
    assert result.total_references == len(references)
    assert len(result.steps) == len(references)

    previous = (None,) * frame_count

    hits = 0
    faults = 0
    replacements = 0

    loaded_at = {}

    for index, step in enumerate(result.steps):

        page = references[index]

        # Basic step information
        assert step.step_number == index + 1
        assert step.page == page
        assert len(step.frames) == frame_count

        assert 0 <= step.frame_number < frame_count

        assert step.frames[step.frame_number] == page

        # No duplicate resident pages
        resident = [
            p for p in step.frames
            if p is not None
        ]

        assert len(resident) == len(set(resident))

        expected = list(previous)

        expected_hit = page in previous

        assert step.hit == expected_hit
        assert step.page_fault == (not expected_hit)

        if expected_hit:

            hits += 1

            assert step.evicted_page is None
            assert step.frames == previous

            assert step.frame_number == (
                previous.index(page)
            )

        else:

            faults += 1

            # Free frames must be used first
            if None in previous:

                expected_frame = previous.index(None)

                assert step.evicted_page is None

            else:

                replacements += 1

                # Independently verify the victim
                if result.algorithm == "FIFO":

                    victim = min(
                        previous,
                        key=loaded_at.__getitem__,
                    )

                    expected_frame = previous.index(
                        victim
                    )

                elif result.algorithm == "LRU":

                    history = references[:index]

                    reversed_history = history[::-1]

                    victim = max(
                        previous,
                        key=reversed_history.index,
                    )

                    expected_frame = previous.index(
                        victim
                    )

                else:

                    def next_use(frame):

                        resident_page = previous[frame]

                        try:
                            return references.index(
                                resident_page,
                                index + 1,
                            )

                        except ValueError:
                            return len(references)

                    expected_frame = max(
                        range(frame_count),
                        key=next_use,
                    )

                victim = previous[expected_frame]

                assert step.evicted_page == victim

                del loaded_at[victim]

            assert step.frame_number == expected_frame

            expected[expected_frame] = page

            loaded_at[page] = index

        assert step.frames == tuple(expected)

        previous = step.frames

    # Verify final statistics
    assert result.page_hits == hits
    assert result.page_faults == faults
    assert result.replacements == replacements

    assert hits + faults == len(references)

    assert result.final_frames == previous

    if references:

        assert result.hit_rate == pytest.approx(
            hits / len(references) * 100
        )

        assert result.fault_rate == pytest.approx(
            faults / len(references) * 100
        )

        assert (
            result.hit_rate + result.fault_rate
        ) == pytest.approx(100.0)

    else:

        assert result.hit_rate == 0.0
        assert result.fault_rate == 0.0

@pytest.mark.parametrize(
    "algorithm",
    ["FIFO", "LRU", "OPT"],
)
def test_randomized_replacement_audit(algorithm):

    rng = random.Random(2026)

    simulator = SIMULATORS[algorithm]

    for _ in range(100):

        frame_count = rng.randint(1, 8)

        references = [
            rng.randint(0, 10)
            for _ in range(60)
        ]

        result = simulator(
            references,
            frame_count,
        )

        assert result.algorithm == algorithm

        assert_valid_simulation(
            result,
            references,
            frame_count,
        )

@pytest.mark.parametrize(
    "frame_count",
    [1, 2, 3],
)
def test_optimal_against_exhaustive_model(frame_count):

    alphabet = (0, 1, 2)

    # Explore all strings of length 0 through 6
    for length in range(7):

        for references in product(
            alphabet,
            repeat=length,
        ):

            result = simulate_optimal(
                references,
                frame_count,
            )

            expected = exhaustive_minimum_faults(
                references,
                frame_count,
            )

            assert result.page_faults == expected, (
                f"References: {references}, "
                f"Frames: {frame_count}, "
                f"Actual: {result.page_faults}, "
                f"Expected: {expected}"
            )

def test_optimal_dominates_other_algorithms():

    rng = random.Random(2028)

    for _ in range(100):

        references = [
            rng.randint(0, 10)
            for _ in range(50)
        ]

        frame_count = rng.randint(1, 8)

        comparison = compare_replacement(
            references,
            frame_count,
        )

        assert (
            comparison.optimal.page_faults
            <= comparison.fifo.page_faults
        )

        assert (
            comparison.optimal.page_faults
            <= comparison.lru.page_faults
        )

        assert "OPT" in comparison.best_algorithms


def test_belady_anomaly_cross_algorithm():

    references = [
        1, 2, 3, 4, 1, 2,
        5, 1, 2, 3, 4, 5,
    ]

    three = compare_replacement(references, 3)
    four = compare_replacement(references, 4)

    assert three.fifo.page_faults == 9
    assert four.fifo.page_faults == 10

    assert three.lru.page_faults == 10
    assert four.lru.page_faults == 8

    assert three.optimal.page_faults == 7
    assert four.optimal.page_faults == 6


def test_enough_frames_prevents_all_replacements():

    references = [
        0, 1, 2, 3, 4,
        0, 2, 4, 1, 3,
        0, 0, 4,
    ]

    distinct_pages = len(set(references))

    for simulator in SIMULATORS.values():

        result = simulator(
            references,
            distinct_pages,
        )

        assert result.page_faults == distinct_pages

        assert result.page_hits == (
            len(references) - distinct_pages
        )

        assert result.replacements == 0


def test_replacement_simulations_are_deterministic():

    references = [
        0, 1, 2, 0, 3,
        4, 2, 1, 0, 5,
    ]

    original = references.copy()

    for simulator in SIMULATORS.values():

        first = simulator(references, 3)

        for _ in range(10):

            repeated = simulator(references, 3)

            assert repeated == first

        assert references == original

        assert_valid_simulation(
            first,
            references,
            3,
        )

@pytest.mark.parametrize(
    "algorithm",
    ["LRU", "OPT"],
)
def test_faults_never_increase_with_capacity(algorithm):

    rng = random.Random(2027)

    simulator = SIMULATORS[algorithm]

    for _ in range(60):

        references = [
            rng.randint(0, 8)
            for _ in range(50)
        ]

        faults = [
            simulator(
                references,
                capacity,
            ).page_faults

            for capacity in range(1, 9)
        ]

        assert faults == sorted(
            faults,
            reverse=True,
        )
