
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru

from esinos.memory.virtual.virtual_memory import VirtualMemoryManager
from esinos.memory.virtual.virtual_memory import MemoryAccessResult


def make_manager(strategy="FIFO"):

    return VirtualMemoryManager(
        page_count=8,
        frame_count=3,
        page_size=128,
        strategy=strategy,
    )


def test_virtual_memory_initialization():

    manager = make_manager()

    assert manager.strategy == "FIFO"
    assert manager.page_size == 128

    assert manager.logical_memory_size == 1024
    assert manager.physical_memory_size == 384

    assert manager.frames == (None, None, None)

    assert len(manager.page_table_entries) == 8

    assert all(
        not entry.present
        for entry in manager.page_table_entries
    )

    assert manager.total_accesses == 0
    assert manager.page_hits == 0
    assert manager.page_faults == 0
    assert manager.replacements == 0
    assert manager.hit_rate == 0.0
    assert manager.fault_rate == 0.0


def test_first_access_loads_missing_page():

    manager = make_manager()

    result = manager.access(275)

    assert isinstance(result, MemoryAccessResult)

    assert result.access_number == 1
    assert result.page_fault is True
    assert result.hit is False
    assert result.evicted_page is None

    assert result.translation.page_number == 2
    assert result.translation.offset == 19
    assert result.translation.frame_number == 0
    assert result.translation.physical_address == 19

    assert result.frames == (2, None, None)

    assert manager.page_faults == 1
    assert manager.replacements == 0


def test_page_hit_with_different_offset():

    manager = make_manager()

    manager.access(275)

    result = manager.access(300)

    assert result.hit is True
    assert result.page_fault is False

    assert result.translation.page_number == 2
    assert result.translation.offset == 44
    assert result.translation.frame_number == 0
    assert result.translation.physical_address == 44

    assert manager.page_hits == 1
    assert manager.page_faults == 1
    assert manager.total_accesses == 2

    assert manager.hit_rate == 50.0
    assert manager.fault_rate == 50.0


def test_fifo_and_lru_select_different_victims():

    fifo = make_manager("FIFO")
    lru = make_manager("LRU")

    # Pages: 1, 2, 3, 1
    for address in (128, 256, 384, 130):

        fifo.access(address)
        lru.access(address)

    # Request page 4
    fifo_result = fifo.access(512)
    lru_result = lru.access(512)

    assert fifo_result.evicted_page == 1
    assert fifo_result.frames == (4, 2, 3)

    assert lru_result.evicted_page == 2
    assert lru_result.frames == (1, 4, 3)


def test_replacement_updates_page_table():

    manager = make_manager()

    for address in (0, 128, 256):
        manager.access(address)

    result = manager.access(389)

    # Page 3 replaces page 0
    assert result.evicted_page == 0

    assert result.translation.page_number == 3
    assert result.translation.frame_number == 0
    assert result.translation.offset == 5
    assert result.translation.physical_address == 5

    entries = manager.page_table_entries

    assert entries[0].present is False
    assert entries[3].present is True
    assert entries[3].frame_number == 0

    assert manager.frames == (3, 1, 2)
    assert manager.replacements == 1


def test_evicted_page_generates_new_fault():

    manager = VirtualMemoryManager(
        page_count=4,
        frame_count=1,
        page_size=64,
    )

    first = manager.access(10)
    second = manager.access(74)
    third = manager.access(10)

    assert first.page_fault
    assert second.page_fault
    assert third.page_fault

    assert second.evicted_page == 0
    assert third.evicted_page == 1

    assert manager.frames == (0,)
    assert manager.page_faults == 3
    assert manager.page_hits == 0
    assert manager.replacements == 2


def test_invalid_addresses_preserve_state():

    manager = make_manager("LRU")

    manager.access(128)
    manager.access(256)
    manager.access(384)
    manager.access(130)

    before_entries = manager.page_table_entries
    before_frames = manager.frames

    before_stats = (
        manager.page_hits,
        manager.page_faults,
        manager.replacements,
    )

    for address in (-1, 1024, 5000):

        with pytest.raises(ValueError):
            manager.access(address)

    for address in (None, True, "128", 1.5):

        with pytest.raises(TypeError):
            manager.access(address)

    assert manager.page_table_entries == before_entries
    assert manager.frames == before_frames

    assert (
        manager.page_hits,
        manager.page_faults,
        manager.replacements,
    ) == before_stats

    # Replacement order must also be preserved
    result = manager.access(512)

    assert result.evicted_page == 2


def test_invalid_strategy_is_rejected():

    for strategy in ("OPT", "UNKNOWN", ""):

        with pytest.raises(ValueError):
            make_manager(strategy)

    for strategy in (None, True, 1):

        with pytest.raises(TypeError):
            make_manager(strategy)


def test_invalid_memory_dimensions():

    for dimensions in (
        (0, 3, 128),
        (8, 0, 128),
        (8, 3, 0),
        (-1, 3, 128),
    ):
        with pytest.raises(ValueError):
            VirtualMemoryManager(*dimensions)

    for dimensions in (
        (True, 3, 128),
        (8, "3", 128),
        (8, 3, 128.5),
    ):
        with pytest.raises(TypeError):
            VirtualMemoryManager(*dimensions)


def test_access_results_are_immutable():

    manager = make_manager()

    first = manager.access(0)

    manager.access(128)
    manager.access(256)
    manager.access(384)

    assert first.frames == (0, None, None)

    assert manager.frames == (3, 1, 2)

    with pytest.raises(FrozenInstanceError):
        first.hit = True

    with pytest.raises(FrozenInstanceError):
        first.translation.physical_address = 99


@pytest.mark.parametrize(
    "strategy,simulator",
    [
        ("FIFO", simulate_fifo),
        ("LRU", simulate_lru),
    ],
)
def test_virtual_memory_matches_reference_simulator(
    strategy,
    simulator,
):

    references = [
        7, 0, 1, 2, 0, 3, 0,
        4, 2, 3, 0, 3, 2,
    ]

    manager = make_manager(strategy)

    reference = simulator(references, 3)

    for index, page in enumerate(references):

        offset = index % manager.page_size

        address = (
            page * manager.page_size
            + offset
        )

        actual = manager.access(address)

        expected = reference.steps[index]

        assert actual.access_number == index + 1
        assert actual.hit == expected.hit

        assert actual.evicted_page == (
            expected.evicted_page
        )

        assert actual.frames == expected.frames

        assert actual.translation.page_number == page

        assert actual.translation.offset == offset

        assert actual.translation.frame_number == (
            expected.frame_number
        )

        assert actual.translation.physical_address == (
            expected.frame_number * manager.page_size
            + offset
        )

    assert manager.page_hits == reference.page_hits
    assert manager.page_faults == reference.page_faults

    assert manager.replacements == (
        reference.replacements
    )

    assert manager.frames == reference.final_frames

    assert manager.hit_rate == pytest.approx(
        reference.hit_rate
    )

    assert manager.fault_rate == pytest.approx(
        reference.fault_rate
    )
