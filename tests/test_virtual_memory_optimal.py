
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.virtual.virtual_memory_optimal import OptimalMemoryResult
from esinos.memory.virtual.virtual_memory_optimal import simulate_virtual_memory_optimal


def simulate(addresses, frames=3, size=128):

    return simulate_virtual_memory_optimal(
        addresses=addresses,
        page_count=8,
        frame_count=frames,
        page_size=size,
    )


def test_optimal_virtual_memory_empty():

    result = simulate([])

    assert isinstance(result, OptimalMemoryResult)

    assert result.strategy == "OPT"
    assert result.total_accesses == 0
    assert result.page_hits == 0
    assert result.page_faults == 0
    assert result.replacements == 0

    assert result.hit_rate == 0.0
    assert result.fault_rate == 0.0

    assert result.frames == (None, None, None)
    assert result.accesses == ()

    assert result.logical_memory_size == 1024
    assert result.physical_memory_size == 384

    assert all(
        not entry.present
        for entry in result.page_table_entries
    )


def test_optimal_virtual_memory_reference_scenario():

    addresses = [
        915, 10, 130, 275, 15, 400, 20
    ]

    result = simulate(addresses)

    assert result.total_accesses == 7
    assert result.page_faults == 5
    assert result.page_hits == 2
    assert result.replacements == 2

    assert result.frames == (3, 0, 1)

    assert result.fault_rate == pytest.approx(
        71.4285714
    )

    assert result.hit_rate == pytest.approx(
        28.5714286
    )

    assert [
        access.translation.physical_address
        for access in result.accesses
    ] == [
        19, 138, 258, 19, 143, 16, 148
    ]


def test_optimal_virtual_memory_matches_reference():

    references = [
        7, 0, 1, 2, 0, 3, 0,
        4, 2, 3, 0, 3, 2,
    ]

    addresses = [
        page * 128 + index
        for index, page in enumerate(references)
    ]

    result = simulate(addresses)

    expected = simulate_optimal(
        references, 3
    )

    assert result.replacement == expected

    for index, access in enumerate(result.accesses):

        step = expected.steps[index]
        translation = access.translation

        assert access.access_number == index + 1
        assert access.hit == step.hit

        assert access.evicted_page == (
            step.evicted_page
        )

        assert access.frames == step.frames

        assert translation.logical_address == (
            addresses[index]
        )

        assert translation.page_number == step.page
        assert translation.frame_number == step.frame_number
        assert translation.offset == index

        assert translation.physical_address == (
            step.frame_number * 128 + index
        )

    assert result.page_faults == 7
    assert result.page_hits == 6
    assert result.replacements == 4


def test_optimal_hits_with_different_offsets():

    result = simulate(
        [275, 300, 383]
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


def test_optimal_updates_final_page_table():

    result = simulate(
        [0, 128, 256, 128],
        frames=2,
    )

    assert result.frames == (2, 1)

    entries = result.page_table_entries

    assert entries[0].present is False

    assert entries[1].present is True
    assert entries[1].frame_number == 1

    assert entries[2].present is True
    assert entries[2].frame_number == 0

    assert result.accesses[2].evicted_page == 0


def test_optimal_tie_breaking():

    result = simulate(
        [128, 256, 384],
        frames=2,
    )

    last = result.accesses[-1]

    assert last.evicted_page == 1
    assert last.translation.frame_number == 0

    assert last.frames == (3, 2)


def test_optimal_single_physical_frame():

    result = simulate(
        [0, 1, 64, 65, 0],
        frames=1,
        size=64,
    )

    assert result.total_accesses == 5
    assert result.page_faults == 3
    assert result.page_hits == 2
    assert result.replacements == 2

    assert result.frames == (0,)


def test_optimal_rejects_invalid_addresses():

    for invalid in (-1, 1024, 5000):

        with pytest.raises(ValueError):
            simulate([0, 128, invalid])

    for invalid in (None, True, "128", 1.5):

        with pytest.raises(TypeError):
            simulate([0, invalid])


def test_optimal_rejects_invalid_dimensions():

    for dimensions in (
        (0, 3, 128),
        (8, 0, 128),
        (8, 3, 0),
        (-1, 3, 128),
    ):
        with pytest.raises(ValueError):

            simulate_virtual_memory_optimal(
                [0],
                *dimensions,
            )

    for dimensions in (
        (True, 3, 128),
        (8, "3", 128),
        (8, 3, 128.5),
    ):
        with pytest.raises(TypeError):

            simulate_virtual_memory_optimal(
                [0],
                *dimensions,
            )


def test_optimal_rejects_invalid_sequences():

    for invalid in (
        None,
        True,
        "128",
        "",
        b"128",
    ):
        with pytest.raises(TypeError):
            simulate(invalid)


def test_optimal_supports_generators():

    addresses = [0, 128, 256, 10]

    before = addresses.copy()

    first = simulate(addresses)

    second = simulate(
        address for address in addresses
    )

    assert first == second
    assert addresses == before


def test_optimal_results_are_immutable():

    result = simulate(
        [0, 128, 256, 384]
    )

    first = result.accesses[0]

    assert first.frames == (0, None, None)
    assert result.frames == (3, 1, 2)

    with pytest.raises(FrozenInstanceError):
        first.hit = True

    with pytest.raises(FrozenInstanceError):
        first.translation.physical_address = 99

    with pytest.raises(FrozenInstanceError):
        result.page_size = 256

    with pytest.raises(FrozenInstanceError):
        result.page_table_entries[0].frame_number = 1
