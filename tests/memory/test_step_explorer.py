"""Tests for interactive memory trace exploration."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.replacement.fifo import simulate_fifo

from esinos.memory.virtual.virtual_memory_simulation import (
    simulate_virtual_memory,
)

from esinos.memory.tlb.tlb_simulation import (
    simulate_with_tlb,
)

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.memory import step_explorer as explorer


REFERENCES = (
    7, 0, 1, 2, 0, 3, 0,
    4, 2, 3, 0, 3, 2,
)


def sample(kind):

    if kind == "replacement":
        return simulate_fifo(REFERENCES, 3)

    if kind == "virtual":
        return simulate_virtual_memory(
            (915, 10, 130, 275, 15, 400, 20),
            8, 3, 128, "FIFO",
        )

    if kind == "tlb":
        return simulate_with_tlb(
            (0, 128, 10, 256, 20),
            8, 3, 128, "FIFO", 2, "FIFO",
        )

    raise ValueError("Unknown sample.")


@pytest.mark.parametrize("width", [48, 80, 112])
@pytest.mark.parametrize(
    "kind",
    ["replacement", "virtual", "tlb"],
)
def test_responsive_dashboard(kind, width):

    result = sample(kind)

    trace = explorer.make_trace(result)

    output = render_plain(
        explorer.build_step_dashboard(
            trace, 1, width=width,
        ),
        width=width,
    )

    assert "STEP 02 /" in output
    assert "MEMORY BEFORE / AFTER" in output
    assert "CUMULATIVE STATISTICS" in output

    if kind == "tlb":
        assert "TLB BEFORE / AFTER" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_exact_snapshots_and_statistics():

    result = sample("replacement")

    trace = explorer.make_trace(result)

    before, after = explorer.step_snapshot(trace, 3)

    assert before == (7, 0, 1)
    assert after == (2, 0, 1)

    assert trace.steps is result.steps

    final = explorer.cumulative_statistics(
        trace, trace.total - 1,
    )

    assert final["hits"] == result.page_hits
    assert final["faults"] == result.page_faults
    assert final["replacements"] == result.replacements

    with pytest.raises(IndexError):
        explorer.step_snapshot(trace, -1)

    with pytest.raises(IndexError):
        explorer.step_snapshot(trace, trace.total)


def test_tlb_invalidation_exploration():

    result = simulate_with_tlb(
        (0, 128, 0),
        8, 1, 128, "FIFO", 2, "FIFO",
    )

    trace = explorer.make_trace(result)

    output = render_plain(
        explorer.build_step_dashboard(trace, 1)
    )

    assert "TLB invalidation: P0->F0" in output
    assert "TLB eviction:" not in output

    final = explorer.cumulative_statistics(trace, 2)

    assert final["tlb_invalidations"] == 2
    assert final["tlb_evictions"] == 0


def test_navigation_without_mutation():

    result = sample("replacement")

    original_steps = result.steps

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    answers = iter([
        "p",
        "n",
        "g 4",
        "a",
        "g 13",
        "n",
        "r",
        "g 99",
        "invalid",
        "0",
    ])

    explorer.run_step_explorer(
        result,
        console=terminal,
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    for expected in (
        "Already at the first step.",
        "STEP 02 / 13",
        "STEP 04 / 13",
        "COMPLETE TRACE",
        "STEP 13 / 13",
        "Already at the last step.",
        "Use G followed by a step from 1 to 13.",
        "Invalid step command.",
        "Returning to laboratory.",
    ):

        assert expected in output

    assert result.steps is original_steps


def test_empty_trace():

    result = simulate_virtual_memory(
        (), 8, 3, 128, "FIFO",
    )

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    def unexpected(prompt):
        pytest.fail("Empty traces must not request input.")

    explorer.run_step_explorer(
        result,
        console=terminal,
        input_fn=unexpected,
    )

    assert "No simulation steps available." in buffer.getvalue()


@pytest.mark.parametrize(
    "exception",
    [EOFError, KeyboardInterrupt],
)
def test_interrupts_propagate(exception):

    result = sample("replacement")

    terminal = create_console(
        file=StringIO(),
        plain=True,
        width=100,
    )

    def interrupted(prompt):
        raise exception()

    with pytest.raises(exception):

        explorer.run_step_explorer(
            result,
            console=terminal,
            input_fn=interrupted,
        )
