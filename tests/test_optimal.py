
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_result import PageReplacementResult
from esinos.memory.replacement.replacement_result import PageReplacementStep


def test_optimal_empty_reference_string():
    result = simulate_optimal([], 3)

    assert isinstance(result, PageReplacementResult)
    assert result.algorithm == "OPT"

    assert result.total_references == 0
    assert result.page_faults == 0
    assert result.page_hits == 0
    assert result.replacements == 0
    assert result.hit_rate == 0.0
    assert result.fault_rate == 0.0

    assert result.final_frames == (
        None, None, None
    )


def test_optimal_reference_scenario():
    references = [
        7, 0, 1, 2, 0, 3, 0,
        4, 2, 3, 0, 3, 2,
    ]

    result = simulate_optimal(references, 3)

    assert result.total_references == 13
    assert result.page_faults == 7
    assert result.page_hits == 6
    assert result.replacements == 4

    assert result.fault_rate == pytest.approx(
        53.8461538
    )

    assert result.hit_rate == pytest.approx(
        46.1538462
    )

    assert result.final_frames == (2, 0, 3)

    fifo = simulate_fifo(references, 3)
    lru = simulate_lru(references, 3)

    assert result.page_faults <= fifo.page_faults
    assert result.page_faults <= lru.page_faults


def test_optimal_evicts_farthest_future_page():
    references = [
        1, 2, 3, 4,
        2, 1, 5, 2, 3,
    ]

    result = simulate_optimal(references, 3)

    replacement = result.steps[3]

    assert replacement.page == 4
    assert replacement.page_fault is True
    assert replacement.evicted_page == 3
    assert replacement.frame_number == 2
    assert replacement.frames == (1, 2, 4)


def test_optimal_prefers_never_used_again_page():
    result = simulate_optimal(
        [1, 2, 3, 2],
        2,
    )

    replacement = result.steps[2]

    assert replacement.evicted_page == 1
    assert replacement.frames == (3, 2)

    assert result.steps[3].hit is True


def test_optimal_tie_uses_lowest_frame_index():
    result = simulate_optimal(
        [1, 2, 3],
        2,
    )

    replacement = result.steps[-1]

    # Pages 1 and 2 are never referenced again.
    # Frame 0 must be selected.
    assert replacement.evicted_page == 1
    assert replacement.frame_number == 0
    assert replacement.frames == (3, 2)


def test_optimal_fills_free_frames_first():
    result = simulate_optimal(
        [1, 2, 3, 1],
        3,
    )

    assert result.page_faults == 3
    assert result.page_hits == 1
    assert result.replacements == 0

    assert result.steps[0].frames == (
        1, None, None
    )

    assert result.steps[1].frames == (
        1, 2, None
    )

    assert result.final_frames == (1, 2, 3)


def test_optimal_single_frame():
    result = simulate_optimal(
        [1, 1, 2, 2, 1],
        1,
    )

    assert result.page_faults == 3
    assert result.page_hits == 2
    assert result.replacements == 2
    assert result.final_frames == (1,)


def test_optimal_can_evict_page_zero():
    result = simulate_optimal(
        [0, 1, 2, 1],
        2,
    )

    replacement = result.steps[2]

    assert replacement.evicted_page == 0
    assert replacement.frame_number == 0

    assert result.replacements == 1
    assert result.final_frames == (2, 1)


def test_optimal_belady_reference_string():
    references = [
        1, 2, 3, 4, 1, 2,
        5, 1, 2, 3, 4, 5,
    ]

    three_frames = simulate_optimal(
        references, 3
    )

    four_frames = simulate_optimal(
        references, 4
    )

    assert three_frames.page_faults == 7
    assert four_frames.page_faults == 6

    faults = [
        simulate_optimal(
            references, capacity
        ).page_faults
        for capacity in range(1, 7)
    ]

    assert faults == sorted(
        faults,
        reverse=True,
    )

    for capacity in range(1, 7):

        optimal = simulate_optimal(
            references, capacity
        )

        fifo = simulate_fifo(
            references, capacity
        )

        lru = simulate_lru(
            references, capacity
        )

        assert optimal.page_faults <= fifo.page_faults
        assert optimal.page_faults <= lru.page_faults


def test_optimal_rejects_invalid_frame_count():

    for invalid in (None, True, "3", 2.5):

        with pytest.raises(TypeError):
            simulate_optimal([1, 2], invalid)

    for invalid in (0, -1):

        with pytest.raises(ValueError):
            simulate_optimal([1, 2], invalid)


def test_optimal_rejects_invalid_references():

    for invalid in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            simulate_optimal([1, invalid], 3)

    with pytest.raises(ValueError):
        simulate_optimal([1, -1], 3)

    for invalid in ("123", "", b"123", None):

        with pytest.raises(TypeError):
            simulate_optimal(invalid, 3)


def test_optimal_preserves_inputs_and_snapshots():
    references = [1, 2, 1, 3, 2]

    before = references.copy()

    first = simulate_optimal(references, 2)

    second = simulate_optimal(
        (page for page in references),
        2,
    )

    assert references == before
    assert first == second

    assert isinstance(first.steps, tuple)

    assert isinstance(
        first.steps[0],
        PageReplacementStep,
    )

    assert first.steps[0].frames == (1, None)
    assert first.final_frames == (3, 2)

    assert first.page_faults == 3
    assert first.page_hits == 2

    assert first.total_references == (
        first.page_hits + first.page_faults
    )

    with pytest.raises(FrozenInstanceError):
        first.steps[0].page = 99

    with pytest.raises(FrozenInstanceError):
        first.algorithm = "FIFO"
