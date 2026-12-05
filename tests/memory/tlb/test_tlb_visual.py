"""Visual quality tests for the TLB Cache Monitor."""

from io import StringIO

import pytest
from rich.cells import cell_len

from esinos.memory.tlb.tlb_simulation import (
    simulate_with_tlb,
    compare_tlb_policies,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.memory.reports import tlb_report as report
from esinos.ui.memory.menus import tlb_menu


ADDRESSES = (0, 128, 10, 256, 20)


def simulate(policy="FIFO", addresses=ADDRESSES, frames=3):

    return simulate_with_tlb(
        addresses=addresses,
        page_count=8,
        frame_count=frames,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
        tlb_strategy=policy,
    )


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_report(width):

    output = render_plain(
        report.build_visual_tlb_report(
            simulate(), width=width
        ),
        width=width,
    )

    for title in (
        "ACCESS TIMELINE",
        "CACHE EVOLUTION",
        "EVICTIONS & INVALIDATIONS",
        "FINAL TLB CACHE",
        "ACCESS PERFORMANCE",
        "FINAL PAGE TABLE",
        "FINAL PHYSICAL MEMORY",
    ):
        assert title in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


@pytest.mark.parametrize(
    "policy,hits,misses,evictions,resident",
    [
        ("FIFO", 1, 4, 2, 1),
        ("LRU", 2, 3, 1, 0),
    ],
)
def test_real_policy_results(
    policy, hits, misses, evictions, resident
):

    result = simulate(policy)

    before = (
        result.memory.accesses,
        result.tlb_entries,
    )

    output = render_plain(
        report.build_visual_tlb_report(result)
    )

    assert result.tlb_hits == hits
    assert result.tlb_misses == misses
    assert result.tlb_evictions == evictions
    assert result.resident_page_misses == resident
    assert result.memory.page_faults == 3

    assert (
        hits + resident + result.memory.page_faults
        == result.total_accesses
    )

    assert f"{result.tlb_hit_rate:.2f}%" in output

    assert before == (
        result.memory.accesses,
        result.tlb_entries,
    )


def test_invalidation_is_not_eviction():

    result = simulate(
        addresses=(0, 128, 0),
        frames=1,
    )

    assert result.tlb_invalidations == 2
    assert result.tlb_evictions == 0

    output = render_plain(
        report.build_tlb_pipeline(result, 1)
    )

    assert "CACHE INVALIDATION" in output
    assert "CACHE EVICTION" not in output
    assert "P0->F0" in output
    assert "PAGE FAULT" in output


def test_resident_miss_pipeline():

    result = simulate()

    output = render_plain(
        report.build_tlb_pipeline(result, 4)
    )

    assert "TLB MISS" in output
    assert "RAM HIT" in output
    assert "PAGE FAULT" not in output
    assert "0 * 128 + 20 = 20" in output


def test_visual_comparison():

    fifo, lru = compare_tlb_policies(
        ADDRESSES, 8, 3, 128, "FIFO", 2
    )

    output = render_plain(
        report.build_visual_tlb_comparison(fifo, lru)
    )

    assert "Best TLB strategy: LRU" in output
    assert "Maximum TLB hits: 2" in output
    assert "+20.00" in output
    assert "FIFO CACHE EVOLUTION" in output
    assert "LRU CACHE EVOLUTION" in output


def test_different_workloads_rejected():

    fifo = simulate("FIFO")
    lru = simulate("LRU", addresses=(0,))

    with pytest.raises(ValueError):

        report.build_visual_tlb_comparison(fifo, lru)


def test_empty_simulation():

    result = simulate(addresses=())

    output = render_plain(
        report.build_visual_tlb_report(result)
    )

    assert "No memory accesses" in output
    assert "TLB is empty" in output
    assert "0.00%" in output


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
        "0 128 10 256 20",
        "1", "2",
        "1", "2", "3",
        "4", "2",
        "5", "3",
        "6", "4", "2", "64",
        "0 64 0", "1", "2",
        "0",
    ])

    tlb_menu.run_tlb_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "TLB Cache Laboratory" in output
    assert "RAM FIFO / TLB FIFO" in output
    assert "RAM FIFO / TLB LRU" in output
    assert "TLB Policy Comparison" in output


def test_plain_mode_compatibility():

    answers = iter([
        "8", "3", "128",
        "0 128 10 256 20",
        "1", "2",
        "1", "3", "0",
    ])

    messages = []

    tlb_menu.run_tlb_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "ESINOS | TLB SIMULATION REPORT" in output
    assert "ESINOS | TLB POLICY COMPARISON" in output
    assert "TLB STATISTICS" in output
    assert "Returning to main menu" in output
