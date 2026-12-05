
import random

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.virtual.virtual_memory_simulation import simulate_virtual_memory

from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)


SIMULATORS = {
    "FIFO": simulate_fifo,
    "LRU": simulate_lru,
    "OPT": simulate_optimal,
}


def assert_valid_virtual_memory(
    result,
    addresses,
    page_count,
    frame_count,
    page_size,
    strategy,
):
    """Audit the complete virtual memory simulation."""

    assert result.strategy == strategy

    assert result.page_count == page_count
    assert result.frame_count == frame_count
    assert result.page_size == page_size

    assert result.logical_memory_size == (
        page_count * page_size
    )

    assert result.physical_memory_size == (
        frame_count * page_size
    )

    assert result.total_accesses == len(addresses)

    # Build the reference simulation
    references = [
        address // page_size
        for address in addresses
    ]

    reference = SIMULATORS[strategy](
        references,
        frame_count,
    )

    # Verify every memory access
    for index, access in enumerate(result.accesses):

        address = addresses[index]

        page = address // page_size
        offset = address - page * page_size

        expected = reference.steps[index]

        translation = access.translation

        assert access.access_number == index + 1

        assert translation.logical_address == address
        assert translation.page_number == page
        assert translation.offset == offset

        assert translation.frame_number == (
            expected.frame_number
        )

        assert translation.physical_address == (
            expected.frame_number * page_size
            + offset
        )

        assert (
            0 <= translation.physical_address
            < result.physical_memory_size
        )

        # Offset must be preserved
        assert (
            translation.physical_address % page_size
            == address % page_size
        )

        # Replacement decisions
        assert access.hit == expected.hit

        assert access.page_fault == (
            expected.page_fault
        )

        assert access.evicted_page == (
            expected.evicted_page
        )

        assert access.frames == expected.frames

        # The requested page must be present
        assert access.frames[
            translation.frame_number
        ] == page

        # No duplicated pages in physical memory
        resident = [
            p for p in access.frames
            if p is not None
        ]

        assert len(resident) <= frame_count

        assert len(resident) == len(
            set(resident)
        )

        assert all(
            0 <= p < page_count
            for p in resident
        )

    # Verify final statistics
    assert result.page_hits == reference.page_hits
    assert result.page_faults == reference.page_faults

    assert result.replacements == (
        reference.replacements
    )

    assert result.total_accesses == (
        result.page_hits + result.page_faults
    )

    assert result.hit_rate == pytest.approx(
        reference.hit_rate
    )

    assert result.fault_rate == pytest.approx(
        reference.fault_rate
    )

    assert result.frames == reference.final_frames

    # Verify the final page table
    for page, entry in enumerate(
        result.page_table_entries
    ):

        assert entry.page_number == page

        if page in result.frames:

            assert entry.present is True

            assert entry.frame_number == (
                result.frames.index(page)
            )

        else:

            assert entry.present is False
            assert entry.frame_number is None

    # Verify the inverse mapping
    for frame, page in enumerate(result.frames):

        if page is not None:

            assert result.page_table_entries[
                page
            ].frame_number == frame

@pytest.mark.parametrize(
    "strategy",
    ["FIFO", "LRU", "OPT"],
)
def test_randomized_virtual_memory_integration(
    strategy,
):

    rng = random.Random(2026)

    for _ in range(60):

        page_count = rng.randint(1, 16)

        frame_count = rng.randint(1, 8)

        page_size = rng.choice([
            1, 16, 64, 100,
            128, 256, 4096,
        ])

        logical_size = page_count * page_size

        addresses = [
            rng.randrange(logical_size)
            for _ in range(40)
        ]

        result = simulate_virtual_memory(
            addresses=addresses,
            page_count=page_count,
            frame_count=frame_count,
            page_size=page_size,
            strategy=strategy,
        )

        assert_valid_virtual_memory(
            result,
            addresses,
            page_count,
            frame_count,
            page_size,
            strategy,
        )

@pytest.mark.parametrize(
    "strategy",
    ["FIFO", "LRU", "OPT"],
)
def test_virtual_memory_page_boundaries(strategy):

    addresses = [
        0, 99,
        100, 199,
        200, 299,
        300, 399,
        0, 399,
    ]

    result = simulate_virtual_memory(
        addresses=addresses,
        page_count=4,
        frame_count=2,
        page_size=100,
        strategy=strategy,
    )

    assert_valid_virtual_memory(
        result,
        addresses,
        4,
        2,
        100,
        strategy,
    )

    expected_pages = [
        0, 0, 1, 1, 2,
        2, 3, 3, 0, 3,
    ]

    expected_offsets = [
        0, 99, 0, 99, 0,
        99, 0, 99, 0, 99,
    ]

    assert [
        access.translation.page_number
        for access in result.accesses
    ] == expected_pages

    assert [
        access.translation.offset
        for access in result.accesses
    ] == expected_offsets

@pytest.mark.parametrize(
    "strategy",
    ["FIFO", "LRU", "OPT"],
)
def test_virtual_memory_report_accuracy(strategy):

    result = simulate_virtual_memory(
        addresses=[0, 128, 256, 0, 384, 128],
        page_count=5,
        frame_count=2,
        page_size=128,
        strategy=strategy,
    )

    output = render_virtual_memory_report(
        result
    )

    timeline = output.split(
        "MEMORY ACCESS TIMELINE"
    )[1].split(
        "FINAL PAGE TABLE"
    )[0]

    lines = timeline.strip().splitlines()

    # Skip table header and separator
    rows = lines[2:]

    assert len(rows) == result.total_accesses

    for row, access in zip(
        rows,
        result.accesses,
        strict=True,
    ):

        cells = [
            cell.strip()
            for cell in row.split("|")
        ]

        translation = access.translation

        victim = (
            "-"
            if access.evicted_page is None
            else str(access.evicted_page)
        )

        frames = "[" + ", ".join(
            "-" if page is None else str(page)
            for page in access.frames
        ) + "]"

        expected = [
            str(access.access_number),
            str(translation.logical_address),
            str(translation.page_number),
            str(translation.offset),
            str(translation.frame_number),
            str(translation.physical_address),
            "HIT" if access.hit else "FAULT",
            victim,
            frames,
        ]

        assert cells == expected

    # Verify summary statistics
    assert (
        f"Total Accesses: {result.total_accesses}"
        in output
    )

    assert (
        f"Page Hits: {result.page_hits}"
        in output
    )

    assert (
        f"Page Faults: {result.page_faults}"
        in output
    )

    assert (
        f"Replacements: {result.replacements}"
        in output
    )

    assert (
        f"Hit Rate: {result.hit_rate:.2f}%"
        in output
    )

    assert (
        f"Fault Rate: {result.fault_rate:.2f}%"
        in output
    )

def test_invalid_virtual_memory_configurations():

    for strategy in SIMULATORS:

        for dimensions in (
            (0, 3, 128),
            (8, 0, 128),
            (8, 3, 0),
            (-1, 3, 128),
            (8, -1, 128),
            (8, 3, -128),
        ):

            with pytest.raises(ValueError):

                simulate_virtual_memory(
                    [0],
                    *dimensions,
                    strategy=strategy,
                )

        for dimensions in (
            (True, 3, 128),
            (8, "3", 128),
            (8, 3, 128.5),
        ):

            with pytest.raises(TypeError):

                simulate_virtual_memory(
                    [0],
                    *dimensions,
                    strategy=strategy,
                )

def test_offsets_do_not_change_replacement_decisions():

    first_addresses = [
        0, 128, 256, 0, 384
    ]

    second_addresses = [
        10, 140, 300, 15, 400
    ]

    for strategy in SIMULATORS:

        first = simulate_virtual_memory(
            first_addresses,
            4,
            2,
            128,
            strategy,
        )

        second = simulate_virtual_memory(
            second_addresses,
            4,
            2,
            128,
            strategy,
        )

        assert first.page_hits == second.page_hits

        assert first.page_faults == (
            second.page_faults
        )

        assert first.replacements == (
            second.replacements
        )

        assert first.frames == second.frames

        for a, b in zip(
            first.accesses,
            second.accesses,
            strict=True,
        ):

            assert a.hit == b.hit

            assert a.evicted_page == b.evicted_page

            assert a.frames == b.frames

            assert a.translation.frame_number == (
                b.translation.frame_number
            )

            assert a.translation.offset != (
                b.translation.offset
            )

            assert a.translation.physical_address != (
                b.translation.physical_address
            )

def test_virtual_memory_simulations_are_isolated():

    addresses = [
        915, 10, 130, 275,
        15, 400, 20,
    ]

    original = addresses.copy()

    for strategy in SIMULATORS:

        first = simulate_virtual_memory(
            addresses,
            8,
            3,
            128,
            strategy,
        )

        snapshot = first.accesses[0]

        # Run an unrelated simulation
        simulate_virtual_memory(
            [0, 128, 256, 384],
            8,
            1,
            128,
            strategy,
        )

        repeated = simulate_virtual_memory(
            addresses,
            8,
            3,
            128,
            strategy,
        )

        assert first == repeated

        assert addresses == original

        assert snapshot.frames == (
            7, None, None
        )

        empty = simulate_virtual_memory(
            [],
            8,
            3,
            128,
            strategy,
        )

        assert empty.frames == (
            None, None, None
        )

        assert empty.total_accesses == 0

        assert empty.page_hits == 0
        assert empty.page_faults == 0

        assert all(
            not entry.present
            for entry in empty.page_table_entries
        )
