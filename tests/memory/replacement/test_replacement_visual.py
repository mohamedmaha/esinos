"""Quality tests for visual page replacement reports."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_comparison import (
    compare_replacement,
    compare_frame_capacities,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.memory.reports import replacement_report as report

from esinos.ui.memory.menus import replacement_menu


REFERENCES = (
    7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2
)

BELADY = (
    1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5
)


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_replacement_report(width):

    result = simulate_fifo(REFERENCES, 3)

    output = render_plain(
        report.build_visual_replacement(
            result,
            width=width,
        ),
        width=width,
    )

    assert "EXECUTION MATRIX" in output
    assert "ACCESS PERFORMANCE" in output
    assert "FINAL MEMORY STATE" in output
    assert "23.08%" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


@pytest.mark.parametrize(
    "simulator,faults",
    [
        (simulate_fifo, 10),
        (simulate_lru, 9),
        (simulate_optimal, 7),
    ],
)
def test_all_algorithm_results(simulator, faults):

    result = simulator(REFERENCES, 3)

    before = result.steps

    output = render_plain(
        report.build_visual_replacement(result)
    )

    assert result.page_faults == faults
    assert str(faults) in output
    assert "Evicted" in output
    assert "Simulation completed successfully" in output

    assert result.steps == before


def test_long_reference_matrix():

    references = tuple(range(40))

    result = simulate_fifo(references, 3)

    output = render_plain(
        report.build_execution_matrix(
            result,
            width=48,
        ),
        width=48,
    )

    assert output.count("Steps ") > 1
    assert "/ 40" in output
    assert "Evicted" in output


def test_large_frame_configuration():

    result = simulate_fifo(
        (7, 0, 1),
        64,
    )

    output = render_plain(
        report.build_execution_matrix(
            result,
            width=80,
        ),
        width=80,
    )

    assert "Detailed trace mode" in output
    assert "frame-index order" in output


def test_visual_comparison():

    comparison = compare_replacement(
        REFERENCES,
        3,
    )

    output = render_plain(
        report.build_visual_comparison(comparison),
        width=100,
    )

    assert "PERFORMANCE MATRIX" in output
    assert "PAGE FAULT COMPARISON" in output
    assert "Minimum page faults: 7" in output
    assert "Extra Faults" in output
    assert "Best algorithms:" in output

    for result in comparison.results:
        assert (
            f"{result.algorithm} EXECUTION MATRIX"
            in output
        )


@pytest.mark.parametrize("anomaly", [True, False])
def test_capacity_analysis(anomaly):

    references = (
        BELADY if anomaly else (1, 2, 3)
    )

    comparisons = compare_frame_capacities(
        references,
        3,
        4,
    )

    output = render_plain(
        report.build_visual_capacity(comparisons)
    )

    if anomaly:

        assert "BELADY ANOMALY DETECTED" in output
        assert "9 -> 10 faults" in output

    else:

        assert "No Belady anomaly detected" in output


def test_plain_callback_compatibility():

    answers = iter([
        "7 0 1",
        "3",
        "1",
        "0",
    ])

    messages = []

    replacement_menu.run_replacement_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "PAGE REPLACEMENT TIMELINE" in output
    assert "SIMULATION STATISTICS" in output
    assert "Returning to main menu" in output


def test_all_visual_routes(monkeypatch):

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        console,
        "get_interactive_console",
        lambda *args: terminal,
    )

    answers = iter([
        "1 2 3 4 1 2 5 1 2 3 4 5",
        "3",
        "1",
        "2",
        "3",
        "4",
        "5", "3", "4",
        "6", "7 0 1", "3",
        "0",
    ])

    replacement_menu.run_replacement_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "REPLACEMENT OPERATIONS" in output
    assert "First In First Out" in output
    assert "Least Recently Used" in output
    assert "Optimal Page Replacement" in output
    assert "Page Replacement Comparison" in output
    assert "BELADY ANOMALY DETECTED" in output
    assert "Configuration updated" in output
