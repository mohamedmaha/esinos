
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.tlb.tlb import TLBEntry

from esinos.memory.tlb.tlb_simulation import TLBSimulationResult
from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.tlb_report import (
    render_tlb_report,
    render_tlb_comparison,
)


ADDRESSES = [0, 128, 10, 256, 20]


@pytest.mark.parametrize(
    "strategy,hits,misses,evictions",
    [
        ("FIFO", 1, 4, 2),
        ("LRU", 2, 3, 1),
    ],
)
def test_tlb_simulation_statistics(
    strategy,
    hits,
    misses,
    evictions,
):

    result = simulate_with_tlb(
        ADDRESSES,
        8,
        3,
        128,
        tlb_capacity=2,
        tlb_strategy=strategy,
    )

    assert isinstance(
        result, TLBSimulationResult
    )

    assert result.total_accesses == 5

    assert result.tlb_strategy == strategy
    assert result.tlb_capacity == 2

    assert result.tlb_hits == hits
    assert result.tlb_misses == misses

    assert result.tlb_evictions == evictions
    assert result.tlb_invalidations == 0

    assert result.memory.page_faults == 3
    assert result.memory.page_hits == 2

    assert result.tlb_hit_rate == pytest.approx(
        hits / 5 * 100
    )

    assert result.tlb_miss_rate == pytest.approx(
        misses / 5 * 100
    )


def test_empty_tlb_simulation():

    for strategy in ("FIFO", "LRU"):

        result = simulate_with_tlb(
            [],
            8,
            3,
            128,
            tlb_strategy=strategy,
        )

        assert result.total_accesses == 0

        assert result.tlb_hits == 0
        assert result.tlb_misses == 0

        assert result.tlb_evictions == 0
        assert result.tlb_invalidations == 0

        assert result.tlb_hit_rate == 0.0
        assert result.tlb_miss_rate == 0.0

        assert result.resident_page_misses == 0

        assert result.tlb_entries == ()

        output = render_tlb_report(result)

        assert "No memory accesses." in output
        assert "TLB is empty." in output


def test_tlb_comparison_accepts_generators():

    before = ADDRESSES.copy()

    direct = compare_tlb_policies(
        ADDRESSES, 8, 3, 128
    )

    generated = compare_tlb_policies(
        (address for address in ADDRESSES),
        8, 3, 128,
    )

    assert direct == generated

    assert ADDRESSES == before


def test_tlb_simulation_counts_invalidations():

    result = simulate_with_tlb(
        [0, 128, 256, 0],
        8, 2, 128,
        tlb_capacity=3,
    )

    assert result.tlb_invalidations == 2
    assert result.tlb_evictions == 0

    assert result.memory.page_faults == 4
    assert result.memory.replacements == 2

    assert result.tlb_hits == 0
    assert result.tlb_misses == 4


def test_resident_page_miss_statistics():

    result = simulate_with_tlb(
        [0, 128, 10],
        8, 3, 128,
        tlb_capacity=1,
    )

    assert result.tlb_misses == 3
    assert result.memory.page_faults == 2

    assert result.resident_page_misses == 1

    assert result.tlb_misses == (
        result.memory.page_faults
        + result.resident_page_misses
    )


def test_compare_tlb_policies():

    fifo, lru = compare_tlb_policies(
        ADDRESSES, 8, 3, 128
    )

    assert fifo.tlb_strategy == "FIFO"
    assert lru.tlb_strategy == "LRU"

    assert fifo.tlb_hits == 1
    assert lru.tlb_hits == 2

    assert fifo.memory.page_faults == (
        lru.memory.page_faults
    )

    assert fifo.memory.frames == (
        lru.memory.frames
    )

    for first, second in zip(
        fifo.memory.accesses,
        lru.memory.accesses,
        strict=True,
    ):

        assert first.translation == (
            second.translation
        )

        assert first.frames == second.frames

        assert first.evicted_page == (
            second.evicted_page
        )

    output = render_tlb_comparison(
        fifo,
        lru,
    )

    assert "ESINOS | TLB POLICY COMPARISON" in output

    assert "Best TLB strategy: LRU" in output

    assert "Maximum TLB hits: 2" in output


def test_tlb_comparison_handles_ties():

    fifo, lru = compare_tlb_policies(
        [0, 128, 0, 128],
        8, 3, 128,
        tlb_capacity=2,
    )

    assert fifo.tlb_hits == 2
    assert lru.tlb_hits == 2

    output = render_tlb_comparison(
        fifo,
        lru,
    )

    assert "Best TLB strategy: FIFO / LRU" in output


def test_tlb_simulation_rejects_invalid_inputs():

    for capacity in (None, True, "2", 2.5):

        with pytest.raises(TypeError):

            simulate_with_tlb(
                ADDRESSES,
                8, 3, 128,
                tlb_capacity=capacity,
            )

    for capacity in (0, -1):

        with pytest.raises(ValueError):

            simulate_with_tlb(
                ADDRESSES,
                8, 3, 128,
                tlb_capacity=capacity,
            )

    with pytest.raises(ValueError):

        simulate_with_tlb(
            ADDRESSES,
            8, 3, 128,
            tlb_strategy="OPT",
        )

    with pytest.raises(ValueError):

        simulate_with_tlb(
            [1024],
            8, 3, 128,
        )

    with pytest.raises(TypeError):

        simulate_with_tlb(
            "012",
            8, 3, 128,
        )

    fifo, lru = compare_tlb_policies(
        ADDRESSES, 8, 3, 128
    )

    different = simulate_with_tlb(
        [0],
        8, 3, 128,
        tlb_strategy="LRU",
    )

    with pytest.raises(ValueError):
        render_tlb_comparison(fifo, different)

    with pytest.raises(ValueError):
        render_tlb_comparison(lru, fifo)

    with pytest.raises(TypeError):
        render_tlb_report(None)


def test_tlb_simulation_result_is_immutable():

    result = simulate_with_tlb(
        ADDRESSES,
        8, 3, 128,
    )

    assert isinstance(
        result.tlb_entries, tuple
    )

    first = result.memory.accesses[0]

    assert first.tlb_entries == (
        TLBEntry(0, 0),
    )

    with pytest.raises(FrozenInstanceError):

        result.tlb_capacity = 10

    with pytest.raises(FrozenInstanceError):

        first.tlb_hit = True

    with pytest.raises(FrozenInstanceError):

        first.tlb_entries[0].frame_number = 9


def test_tlb_report_contains_all_sections():

    result = simulate_with_tlb(
        ADDRESSES,
        8, 3, 128,
        tlb_strategy="LRU",
    )

    output = render_tlb_report(result)

    for section in (
        "ESINOS | TLB SIMULATION REPORT",
        "TLB CONFIGURATION",
        "TLB ACCESS TIMELINE",
        "FINAL TLB CACHE",
        "TLB STATISTICS",
        "ESINOS | VIRTUAL MEMORY REPORT",
    ):

        assert section in output

    assert "RAM Strategy: FIFO" in output
    assert "TLB Strategy: LRU" in output

    assert "TLB Capacity: 2" in output

    assert "TLB Hits: 2" in output
    assert "TLB Misses: 3" in output

    assert "TLB Hit Rate: 40.00%" in output
    assert "TLB Miss Rate: 60.00%" in output

    assert "TLB Evictions: 1" in output
    assert "TLB Invalidations: 0" in output

    assert "Resident Page Misses: 0" in output


def test_report_preserves_zero_mapping():

    result = simulate_with_tlb(
        [0, 128, 256],
        8, 2, 128,
        tlb_capacity=2,
    )

    output = render_tlb_report(result)

    assert "Invalidated: P0->F0" in output

    assert "TLB Invalidations: 1" in output

    assert "TLB Evictions: 0" in output

    assert "P2->F0" in output
