
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.virtual.virtual_memory_simulation import VirtualMemorySimulation
from esinos.memory.virtual.virtual_memory_simulation import simulate_virtual_memory

from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)


ADDRESSES = [
    915, 10, 130, 275, 15, 400, 20
]


def simulate(addresses=ADDRESSES, strategy="FIFO"):

    return simulate_virtual_memory(
        addresses=addresses,
        page_count=8,
        frame_count=3,
        page_size=128,
        strategy=strategy,
    )


@pytest.mark.parametrize(
    "strategy,faults,hits,frames",
    [
        ("FIFO", 6, 1, (2, 3, 0)),
        ("LRU", 5, 2, (2, 0, 3)),
        ("OPT", 5, 2, (3, 0, 1)),
    ],
)
def test_unified_simulation(
    strategy,
    faults,
    hits,
    frames,
):

    result = simulate(strategy=strategy)

    assert isinstance(
        result, VirtualMemorySimulation
    )

    assert result.strategy == strategy
    assert result.total_accesses == 7

    assert result.page_faults == faults
    assert result.page_hits == hits
    assert result.replacements == faults - 3

    assert result.frames == frames

    assert result.fault_rate == pytest.approx(
        faults / 7 * 100
    )

    assert result.hit_rate == pytest.approx(
        hits / 7 * 100
    )


def test_empty_simulation():

    for strategy in ("FIFO", "LRU", "OPT"):

        result = simulate([], strategy)

        assert result.total_accesses == 0
        assert result.page_hits == 0
        assert result.page_faults == 0
        assert result.replacements == 0

        assert result.hit_rate == 0.0
        assert result.fault_rate == 0.0

        assert result.frames == (
            None, None, None
        )

        assert result.accesses == ()


def test_simulation_accepts_generators():

    addresses = ADDRESSES.copy()

    for strategy in ("FIFO", "LRU", "OPT"):

        direct = simulate(addresses, strategy)

        generated = simulate(
            (address for address in addresses),
            strategy,
        )

        assert direct == generated

    assert addresses == ADDRESSES


def test_simulation_preserves_offsets():

    result = simulate(
        [275, 300, 383],
        "LRU",
    )

    assert result.page_faults == 1
    assert result.page_hits == 2

    assert [
        access.translation.offset
        for access in result.accesses
    ] == [19, 44, 127]

    assert [
        access.translation.physical_address
        for access in result.accesses
    ] == [19, 44, 127]


def test_final_page_table_matches_frames():

    for strategy in ("FIFO", "LRU", "OPT"):

        result = simulate(strategy=strategy)

        assert result.page_count == 8
        assert result.frame_count == 3

        assert result.logical_memory_size == 1024
        assert result.physical_memory_size == 384

        for entry in result.page_table_entries:

            if entry.present:

                assert result.frames[
                    entry.frame_number
                ] == entry.page_number

            else:

                assert entry.page_number not in (
                    result.frames
                )

        for frame, page in enumerate(result.frames):

            if page is not None:

                assert result.page_table_entries[
                    page
                ].frame_number == frame


def test_simulation_rejects_invalid_inputs():

    for strategy in ("UNKNOWN", ""):

        with pytest.raises(ValueError):
            simulate(strategy=strategy)

    for strategy in (None, True, 1):

        with pytest.raises(TypeError):
            simulate(strategy=strategy)

    for strategy in ("FIFO", "LRU", "OPT"):

        with pytest.raises(ValueError):
            simulate([-1], strategy)

        with pytest.raises(ValueError):
            simulate([1024], strategy)

        with pytest.raises(TypeError):
            simulate([True], strategy)

        with pytest.raises(TypeError):
            simulate("123", strategy)


def test_simulation_result_is_immutable():

    result = simulate()

    assert isinstance(result.accesses, tuple)
    assert isinstance(result.frames, tuple)

    assert result.accesses[0].frames == (
        7, None, None
    )

    with pytest.raises(FrozenInstanceError):
        result.strategy = "OPT"

    with pytest.raises(FrozenInstanceError):
        result.accesses[0].hit = True


def test_report_contains_all_sections():

    result = simulate(strategy="OPT")

    output = render_virtual_memory_report(result)

    for section in (
        "ESINOS | VIRTUAL MEMORY REPORT",
        "MEMORY CONFIGURATION",
        "MEMORY ACCESS TIMELINE",
        "FINAL PAGE TABLE",
        "FINAL PHYSICAL MEMORY",
        "MEMORY STATISTICS",
    ):

        assert section in output

    assert "Strategy: OPT" in output

    assert "Virtual Memory: 1024 B" in output
    assert "Physical Memory: 384 B" in output

    assert "Page Faults: 5" in output
    assert "Page Hits: 2" in output
    assert "Replacements: 2" in output

    assert "Fault Rate: 71.43%" in output
    assert "Hit Rate: 28.57%" in output

    assert "Memory Utilization: 100.00%" in output

    with pytest.raises(TypeError):
        render_virtual_memory_report(None)


def test_empty_simulation_report():

    result = simulate([])

    output = render_virtual_memory_report(result)

    assert "No memory accesses." in output

    assert "Total Accesses: 0" in output
    assert "Page Hits: 0" in output
    assert "Page Faults: 0" in output

    assert "Free Frames: 3" in output

    assert "Memory Utilization: 0.00%" in output

    assert "Frame 0: [0, 128) | FREE" in output


def test_report_handles_page_zero_as_victim():

    result = simulate_virtual_memory(
        addresses=[0, 128, 256],
        page_count=4,
        frame_count=2,
        page_size=128,
        strategy="FIFO",
    )

    assert result.accesses[-1].evicted_page == 0

    output = render_virtual_memory_report(result)

    timeline = output.split(
        "MEMORY ACCESS TIMELINE"
    )[1].split(
        "FINAL PAGE TABLE"
    )[0]

    last_row = timeline.strip().splitlines()[-1]

    cells = [
        cell.strip()
        for cell in last_row.split("|")
    ]

    assert cells[6] == "FAULT"
    assert cells[7] == "0"
    assert cells[8] == "[2, 1]"

    assert "Replacements: 1" in output
