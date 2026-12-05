"""Quality tests for the virtual memory dashboard."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.virtual.virtual_memory_simulation import (
    simulate_virtual_memory,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.memory.reports import virtual_memory_report as report
from esinos.ui.memory.menus import virtual_memory_menu


ADDRESSES = (915, 10, 130, 275, 15, 400, 20)


def simulate(strategy="FIFO"):

    return simulate_virtual_memory(
        addresses=ADDRESSES,
        page_count=8,
        frame_count=3,
        page_size=128,
        strategy=strategy,
    )


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_dashboard(width):

    result = simulate()

    output = render_plain(
        report.build_visual_virtual_memory(
            result,
            width=width,
        ),
        width=width,
    )

    for title in (
        "MEMORY ACCESS SEQUENCE",
        "ADDRESS TRANSLATION TRACE",
        "FRAME EVOLUTION",
        "FINAL PAGE TABLE",
        "FINAL PHYSICAL MEMORY",
        "ACCESS PERFORMANCE",
    ):
        assert title in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


@pytest.mark.parametrize(
    "strategy,faults",
    [
        ("FIFO", 6),
        ("LRU", 5),
        ("OPT", 5),
    ],
)
def test_real_results(strategy, faults):

    result = simulate(strategy)

    before = (
        result.accesses,
        result.page_table_entries,
        result.frames,
    )

    output = render_plain(
        report.build_visual_virtual_memory(result)
    )

    assert result.page_faults == faults
    assert f"FAULTS {faults}" in output
    assert "All 7 memory accesses completed" in output

    assert before == (
        result.accesses,
        result.page_table_entries,
        result.frames,
    )


def test_eviction_pipeline():

    result = simulate()

    access = result.accesses[3]

    output = render_plain(
        report.build_access_pipeline(access, 128)
    )

    assert "PAGE FAULT" in output
    assert "Evict Page 7" in output
    assert "Load Page 2" in output
    assert "0 * 128 + 19 = 19" in output


def test_hit_pipeline():

    result = simulate()

    access = result.accesses[4]

    output = render_plain(
        report.build_access_pipeline(access, 128)
    )

    assert "PAGE HIT" in output
    assert "PAGE REPLACEMENT" not in output
    assert "1 * 128 + 15 = 143" in output


def test_free_frame_pipeline():

    result = simulate()

    output = render_plain(
        report.build_access_pipeline(
            result.accesses[0],
            128,
        )
    )

    assert "PAGE FAULT" in output
    assert "Free Frame 0" in output
    assert "No eviction required" in output


def test_strategy_comparison():

    results = tuple(
        simulate(strategy)
        for strategy in ("FIFO", "LRU", "OPT")
    )

    output = render_plain(
        report.build_visual_vm_comparison(results)
    )

    assert "PERFORMANCE MATRIX" in output
    assert "Minimum page faults: 5" in output
    assert "Best strategy: LRU / OPT" in output


def test_empty_simulation():

    result = simulate_virtual_memory(
        addresses=(),
        page_count=8,
        frame_count=3,
        page_size=128,
    )

    output = render_plain(
        report.build_visual_virtual_memory(result)
    )

    assert "No memory accesses" in output
    assert "0.00%" in output


def test_large_configuration():

    result = simulate_virtual_memory(
        addresses=(0, 65535),
        page_count=256,
        frame_count=256,
        page_size=256,
    )

    output = render_plain(
        report.build_visual_virtual_memory(
            result,
            width=48,
        ),
        width=48,
    )

    assert "P255" in output
    assert "F255" in output
    assert "65536" in output

    assert all(
        cell_len(line) <= 48
        for line in output.splitlines()
    )


def test_interactive_routes(monkeypatch):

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
        "8", "3", "128",
        "915 10 130 275 15 400 20",
        "1", "2", "3", "4",
        "5", "4", "2", "64", "0 64",
        "0",
    ])

    virtual_memory_menu.run_virtual_memory_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "FIFO / Virtual Memory Simulator" in output
    assert "LRU / Virtual Memory Simulator" in output
    assert "OPT / Virtual Memory Simulator" in output
    assert "Virtual Memory Comparison" in output
    assert "Configuration updated" in output
    assert "Returning to main menu" in output


def test_plain_mode_compatibility():

    answers = iter([
        "8", "3", "128",
        "915 10 130 275 15 400 20",
        "1", "4", "0",
    ])

    messages = []

    virtual_memory_menu.run_virtual_memory_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "ESINOS | VIRTUAL MEMORY REPORT" in output
    assert "ESINOS | VIRTUAL MEMORY COMPARISON" in output
    assert "MEMORY STATISTICS" in output
