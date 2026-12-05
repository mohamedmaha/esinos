
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.replacement_result import PageReplacementResult
from esinos.memory.replacement.replacement_result import PageReplacementStep


def test_fifo_empty_reference_string():
    result = simulate_fifo([], 3)

    assert isinstance(result, PageReplacementResult)
    assert result.algorithm == "FIFO"
    assert result.total_references == 0
    assert result.page_faults == 0
    assert result.page_hits == 0
    assert result.replacements == 0
    assert result.fault_rate == 0.0
    assert result.hit_rate == 0.0
    assert result.final_frames == (None, None, None)


def test_fifo_reference_scenario():
    references = [
        7, 0, 1, 2, 0, 3, 0,
        4, 2, 3, 0, 3, 2,
    ]

    result = simulate_fifo(references, 3)

    assert result.total_references == 13
    assert result.page_faults == 10
    assert result.page_hits == 3
    assert result.replacements == 7

    assert result.fault_rate == pytest.approx(
        76.9230769
    )

    assert result.hit_rate == pytest.approx(
        23.0769231
    )

    assert result.final_frames == (0, 2, 3)


def test_fifo_hits_do_not_refresh_queue():
    result = simulate_fifo(
        [1, 2, 1, 3],
        2,
    )

    assert result.steps[2].hit is True

    last = result.steps[-1]

    # Page 1 remains the oldest loaded page
    assert last.evicted_page == 1
    assert last.frames == (3, 2)


def test_fifo_fills_free_frames_first():
    result = simulate_fifo(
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


def test_fifo_single_frame():
    result = simulate_fifo(
        [1, 1, 2, 2, 1],
        1,
    )

    assert result.page_faults == 3
    assert result.page_hits == 2
    assert result.replacements == 2
    assert result.final_frames == (1,)


def test_fifo_repeated_same_page():
    result = simulate_fifo(
        [5, 5, 5, 5, 5],
        3,
    )

    assert result.page_faults == 1
    assert result.page_hits == 4
    assert result.replacements == 0

    assert result.hit_rate == 80.0
    assert result.fault_rate == 20.0


def test_fifo_page_zero_can_be_evicted():
    result = simulate_fifo(
        [0, 1, 2],
        2,
    )

    assert result.steps[0].frame_number == 0
    assert result.steps[-1].evicted_page == 0
    assert result.replacements == 1
    assert result.final_frames == (2, 1)


def test_fifo_belady_anomaly():
    references = [
        1, 2, 3, 4, 1, 2,
        5, 1, 2, 3, 4, 5,
    ]

    three_frames = simulate_fifo(
        references, 3
    )

    four_frames = simulate_fifo(
        references, 4
    )

    assert three_frames.page_faults == 9
    assert four_frames.page_faults == 10

    assert (
        four_frames.page_faults
        > three_frames.page_faults
    )


def test_fifo_rejects_invalid_frame_count():
    for invalid in (None, True, "3", 2.5):

        with pytest.raises(TypeError):
            simulate_fifo([1, 2], invalid)

    for invalid in (0, -1):

        with pytest.raises(ValueError):
            simulate_fifo([1, 2], invalid)


def test_fifo_rejects_invalid_references():
    for invalid in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            simulate_fifo([1, invalid], 3)

    with pytest.raises(ValueError):
        simulate_fifo([1, -1], 3)

    for invalid in ("123", "", b"123", None):

        with pytest.raises(TypeError):
            simulate_fifo(invalid, 3)


def test_fifo_preserves_input_and_supports_generators():
    references = [1, 2, 3, 1, 4]

    before = references.copy()

    first = simulate_fifo(references, 3)

    second = simulate_fifo(
        (page for page in references),
        3,
    )

    assert references == before
    assert first == second

    assert first.total_references == (
        first.page_hits + first.page_faults
    )


def test_fifo_result_snapshots_are_immutable():
    result = simulate_fifo(
        [1, 2, 3],
        2,
    )

    first = result.steps[0]

    assert isinstance(first, PageReplacementStep)
    assert isinstance(result.steps, tuple)
    assert isinstance(first.frames, tuple)

    assert first.frames == (1, None)
    assert result.final_frames == (3, 2)

    assert first.page_fault is True

    with pytest.raises(FrozenInstanceError):
        first.page = 99

    with pytest.raises(FrozenInstanceError):
        result.algorithm = "LRU"
