
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.replacement_comparison import ReplacementComparison
from esinos.memory.replacement.replacement_comparison import compare_replacement
from esinos.memory.replacement.replacement_comparison import compare_frame_capacities

from esinos.ui.memory.reports.replacement_report import (
    render_replacement_comparison,
    render_capacity_comparison,
)


REFERENCES = [
    7, 0, 1, 2, 0, 3, 0,
    4, 2, 3, 0, 3, 2,
]

BELADY_REFERENCES = [
    1, 2, 3, 4, 1, 2,
    5, 1, 2, 3, 4, 5,
]


def test_reference_comparison():

    comparison = compare_replacement(
        REFERENCES, 3
    )

    assert isinstance(
        comparison, ReplacementComparison
    )

    assert comparison.frame_count == 3
    assert comparison.references == tuple(REFERENCES)

    assert comparison.fifo.page_faults == 10
    assert comparison.lru.page_faults == 9
    assert comparison.optimal.page_faults == 7

    assert comparison.minimum_faults == 7
    assert comparison.best_algorithms == ("OPT",)


def test_comparison_extra_faults_and_reduction():

    comparison = compare_replacement(
        REFERENCES, 3
    )

    assert comparison.extra_faults("FIFO") == 3
    assert comparison.extra_faults("LRU") == 2
    assert comparison.extra_faults("OPT") == 0

    assert comparison.optimal_reduction(
        "FIFO"
    ) == pytest.approx(30.0)

    assert comparison.optimal_reduction(
        "LRU"
    ) == pytest.approx(22.2222222)

    assert comparison.optimal_reduction(
        "OPT"
    ) == 0.0


def test_comparison_handles_ties():

    comparison = compare_replacement(
        [1, 2, 3, 1], 3
    )

    assert comparison.minimum_faults == 3

    assert comparison.best_algorithms == (
        "FIFO", "LRU", "OPT"
    )


def test_comparison_empty_references():

    comparison = compare_replacement([], 3)

    assert comparison.minimum_faults == 0

    for result in comparison.results:

        assert result.total_references == 0
        assert result.page_faults == 0
        assert result.page_hits == 0

        assert comparison.optimal_reduction(
            result.algorithm
        ) == 0.0


def test_comparison_supports_generators():

    before = REFERENCES.copy()

    direct = compare_replacement(
        REFERENCES, 3
    )

    generated = compare_replacement(
        (page for page in REFERENCES),
        3,
    )

    assert direct == generated
    assert REFERENCES == before

    with pytest.raises(FrozenInstanceError):
        direct.frame_count = 10


def test_comparison_rejects_invalid_inputs():

    for invalid in (
        None, True, "3", 3.5
    ):
        with pytest.raises(TypeError):
            compare_replacement(
                REFERENCES, invalid
            )

    for invalid in (0, -1):

        with pytest.raises(ValueError):
            compare_replacement(
                REFERENCES, invalid
            )

    for invalid in ("123", b"123", None):

        with pytest.raises(TypeError):
            compare_replacement(invalid, 3)

    with pytest.raises(ValueError):
        compare_replacement([1, -1], 3)


def test_unknown_algorithm_is_rejected():

    comparison = compare_replacement(
        REFERENCES, 3
    )

    assert comparison.get_result(
        "FIFO"
    ) == comparison.fifo

    with pytest.raises(ValueError):
        comparison.get_result("UNKNOWN")

    with pytest.raises(ValueError):
        comparison.extra_faults("UNKNOWN")


def test_frame_capacity_comparison():

    comparisons = compare_frame_capacities(
        BELADY_REFERENCES,
        min_frames=3,
        max_frames=4,
    )

    first, second = comparisons

    assert first.frame_count == 3
    assert second.frame_count == 4

    assert first.fifo.page_faults == 9
    assert second.fifo.page_faults == 10

    assert first.lru.page_faults == 10
    assert second.lru.page_faults == 8

    assert first.optimal.page_faults == 7
    assert second.optimal.page_faults == 6


def test_capacity_comparison_rejects_invalid_range():

    for invalid in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            compare_frame_capacities(
                REFERENCES, invalid, 5
            )

        with pytest.raises(TypeError):
            compare_frame_capacities(
                REFERENCES, 1, invalid
            )

    for minimum, maximum in (
        (0, 5),
        (-1, 5),
        (4, 3),
    ):
        with pytest.raises(ValueError):
            compare_frame_capacities(
                REFERENCES, minimum, maximum
            )


def test_capacity_comparison_supports_generators():

    comparisons = compare_frame_capacities(
        (page for page in REFERENCES),
        1,
        6,
    )

    assert len(comparisons) == 6

    for comparison in comparisons:

        assert comparison.references == tuple(
            REFERENCES
        )

        for result in comparison.results:

            assert result.total_references == 13

            assert result.page_faults == (
                result.total_references
                - result.page_hits
            )


def test_replacement_comparison_report():

    comparison = compare_replacement(
        REFERENCES, 3
    )

    output = render_replacement_comparison(
        comparison
    )

    assert (
        "ESINOS | PAGE REPLACEMENT COMPARISON"
        in output
    )

    assert "Frames: 3" in output
    assert "References: 13" in output
    assert "Minimum page faults: 7" in output
    assert "Best algorithms: OPT" in output

    assert "76.92%" in output
    assert "69.23%" in output
    assert "53.85%" in output

    assert "FIFO - FRAME TIMELINE" in output
    assert "LRU - FRAME TIMELINE" in output
    assert "OPT - FRAME TIMELINE" in output

    assert (
        "FIFO: 3 extra faults | "
        "OPT reduction: 30.00%"
    ) in output

    with pytest.raises(TypeError):
        render_replacement_comparison(None)


def test_capacity_report_detects_belady():

    comparisons = compare_frame_capacities(
        BELADY_REFERENCES,
        3,
        4,
    )

    output = render_capacity_comparison(
        comparisons
    )

    assert (
        "ESINOS | FRAME CAPACITY ANALYSIS"
        in output
    )

    assert (
        "Belady anomaly detected: "
        "3 -> 4 frames, 9 -> 10 faults."
    ) in output

    no_anomaly = compare_frame_capacities(
        [1, 2, 3],
        3,
        5,
    )

    output = render_capacity_comparison(
        no_anomaly
    )

    assert "No Belady anomaly detected" in output
