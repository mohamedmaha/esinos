
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.replacement_result import PageReplacementResult
from esinos.memory.replacement.replacement_result import PageReplacementStep


def test_lru_empty_reference_string():
    result = simulate_lru([], 3)

    assert isinstance(result, PageReplacementResult)
    assert result.algorithm == "LRU"
    assert result.total_references == 0
    assert result.page_faults == 0
    assert result.page_hits == 0
    assert result.replacements == 0
    assert result.fault_rate == 0.0
    assert result.hit_rate == 0.0
    assert result.final_frames == (None, None, None)


def test_lru_reference_scenario():
    references = [
        7, 0, 1, 2, 0, 3, 0,
        4, 2, 3, 0, 3, 2,
    ]

    result = simulate_lru(references, 3)

    assert result.total_references == 13
    assert result.page_faults == 9
    assert result.page_hits == 4
    assert result.replacements == 6

    assert result.fault_rate == pytest.approx(
        69.2307692
    )

    assert result.hit_rate == pytest.approx(
        30.7692308
    )

    assert result.final_frames == (0, 3, 2)


def test_lru_hit_updates_recency():
    result = simulate_lru(
        [1, 2, 1, 3],
        2,
    )

    assert result.steps[2].hit is True

    last = result.steps[-1]

    assert last.page_fault is True
    assert last.evicted_page == 2
    assert last.frame_number == 1
    assert last.frames == (1, 3)


def test_lru_fills_free_frames_first():
    result = simulate_lru(
        [1, 2, 3],
        3,
    )

    assert result.page_faults == 3
    assert result.page_hits == 0
    assert result.replacements == 0

    assert result.steps[0].frames == (
        1, None, None
    )

    assert result.steps[1].frames == (
        1, 2, None
    )

    assert result.final_frames == (1, 2, 3)


def test_lru_single_frame():
    result = simulate_lru(
        [1, 1, 2, 2, 1],
        1,
    )

    assert result.page_faults == 3
    assert result.page_hits == 2
    assert result.replacements == 2
    assert result.final_frames == (1,)


def test_lru_repeated_same_page():
    result = simulate_lru(
        [5, 5, 5, 5, 5],
        3,
    )

    assert result.page_faults == 1
    assert result.page_hits == 4
    assert result.replacements == 0

    assert result.hit_rate == 80.0
    assert result.fault_rate == 20.0


def test_lru_can_evict_page_zero():
    result = simulate_lru(
        [0, 1, 2],
        2,
    )

    assert result.steps[-1].evicted_page == 0
    assert result.replacements == 1
    assert result.final_frames == (2, 1)


def test_lru_differs_from_fifo():
    references = [1, 2, 1, 3, 1]

    fifo = simulate_fifo(references, 2)
    lru = simulate_lru(references, 2)

    assert fifo.steps[3].evicted_page == 1
    assert lru.steps[3].evicted_page == 2

    assert fifo.page_faults == 4
    assert lru.page_faults == 3

    assert fifo.page_hits == 1
    assert lru.page_hits == 2


def test_lru_belady_reference_string():
    references = [
        1, 2, 3, 4, 1, 2,
        5, 1, 2, 3, 4, 5,
    ]

    three_frames = simulate_lru(
        references, 3
    )

    four_frames = simulate_lru(
        references, 4
    )

    assert three_frames.page_faults == 10
    assert four_frames.page_faults == 8

    faults = [
        simulate_lru(
            references, capacity
        ).page_faults
        for capacity in range(1, 7)
    ]

    # More frames cannot increase LRU faults
    # for this reference string.
    assert faults == sorted(
        faults,
        reverse=True,
    )


def test_lru_rejects_invalid_frame_count():

    for invalid in (None, True, "3", 2.5):

        with pytest.raises(TypeError):
            simulate_lru([1, 2], invalid)

    for invalid in (0, -1):

        with pytest.raises(ValueError):
            simulate_lru([1, 2], invalid)


def test_lru_rejects_invalid_references():

    for invalid in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            simulate_lru([1, invalid], 3)

    with pytest.raises(ValueError):
        simulate_lru([1, -1], 3)

    for invalid in ("123", "", b"123", None):

        with pytest.raises(TypeError):
            simulate_lru(invalid, 3)


def test_lru_preserves_inputs_and_snapshots():
    references = [1, 2, 3, 1, 4]

    before = references.copy()

    first = simulate_lru(references, 3)

    second = simulate_lru(
        (page for page in references),
        3,
    )

    assert references == before
    assert first == second

    assert isinstance(
        first.steps[0],
        PageReplacementStep,
    )

    assert isinstance(first.steps, tuple)
    assert isinstance(first.steps[0].frames, tuple)

    assert first.steps[0].frames == (
        1, None, None
    )

    assert first.final_frames == (1, 4, 3)

    assert first.total_references == (
        first.page_hits + first.page_faults
    )

    with pytest.raises(FrozenInstanceError):
        first.steps[0].page = 99

    with pytest.raises(FrozenInstanceError):
        first.algorithm = "FIFO"
