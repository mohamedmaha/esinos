
import random

from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.tlb.tlb import TLBEntry

from esinos.memory.virtual.virtual_memory import VirtualMemoryManager


RAM_SIMULATORS = {
    "FIFO": simulate_fifo,
    "LRU": simulate_lru,
}


POLICY_COMBINATIONS = [
    ("FIFO", "FIFO"),
    ("FIFO", "LRU"),
    ("LRU", "FIFO"),
    ("LRU", "LRU"),
]


def assert_valid_tlb_simulation(
    addresses,
    page_count,
    frame_count,
    page_size,
    tlb_capacity,
    ram_strategy,
    tlb_strategy,
):

    manager = VirtualMemoryManager(
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        strategy=ram_strategy,
        tlb_capacity=tlb_capacity,
        tlb_strategy=tlb_strategy,
    )

    references = [
        address // page_size
        for address in addresses
    ]

    reference = RAM_SIMULATORS[ram_strategy](
        references,
        frame_count,
    )

    # Independent TLB reference model
    cache = []

    expected_hits = 0
    expected_misses = 0

    for index, address in enumerate(addresses):

        expected = reference.steps[index]

        page, offset = divmod(
            address,
            page_size,
        )

        cached_pages = [
            entry.page_number
            for entry in cache
        ]

        expected_hit = page in cached_pages

        expected_invalidated = None
        expected_evicted = None

        # STEP 1: Reference TLB lookup
        if expected_hit:

            expected_hits += 1

            if tlb_strategy == "LRU":

                position = cached_pages.index(page)

                entry = cache.pop(position)

                cache.append(entry)

        else:

            expected_misses += 1

        # STEP 2: Invalidate evicted RAM page
        if expected.evicted_page is not None:

            for entry in cache:

                if (
                    entry.page_number
                    == expected.evicted_page
                ):

                    expected_invalidated = entry

                    break

            if expected_invalidated is not None:

                cache.remove(
                    expected_invalidated
                )

        # STEP 3: Update reference TLB
        if not expected_hit:

            if len(cache) == tlb_capacity:

                expected_evicted = cache.pop(0)

            cache.append(
                TLBEntry(
                    page,
                    expected.frame_number,
                )
            )

        # STEP 4: Execute actual memory access
        actual = manager.access(address)

        translation = actual.translation

        # Verify address translation
        assert actual.access_number == index + 1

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

        # Verify RAM behavior
        assert actual.hit == expected.hit

        assert actual.page_fault == (
            expected.page_fault
        )

        assert actual.evicted_page == (
            expected.evicted_page
        )

        assert actual.frames == expected.frames

        # Verify TLB behavior
        assert actual.tlb_hit == expected_hit

        assert actual.tlb_miss == (
            not expected_hit
        )

        assert actual.tlb_entries == tuple(cache)

        assert actual.tlb_invalidated_entry == (
            expected_invalidated
        )

        assert actual.tlb_evicted_entry == (
            expected_evicted
        )

        # Verify cache capacity
        assert len(actual.tlb_entries) <= tlb_capacity

        pages = [
            entry.page_number
            for entry in actual.tlb_entries
        ]

        assert len(pages) == len(set(pages))

        # Verify every cached mapping
        table = manager.page_table_entries

        for entry in actual.tlb_entries:

            assert actual.frames[
                entry.frame_number
            ] == entry.page_number

            assert table[
                entry.page_number
            ].present is True

            assert table[
                entry.page_number
            ].frame_number == entry.frame_number

        # A TLB hit cannot cause a page fault
        if actual.tlb_hit:

            assert actual.hit is True

            assert actual.page_fault is False

        # Verify cumulative statistics
        assert manager.tlb_hits == expected_hits

        assert manager.tlb_misses == expected_misses

        assert manager.tlb_total_lookups == index + 1

        assert manager.total_accesses == index + 1

        assert manager.tlb_hits <= manager.page_hits

        assert manager.page_faults <= manager.tlb_misses

    # Verify final RAM statistics
    assert manager.frames == reference.final_frames

    assert manager.page_hits == reference.page_hits

    assert manager.page_faults == reference.page_faults

    assert manager.replacements == reference.replacements

    # Verify final TLB statistics
    assert manager.tlb_entries == tuple(cache)

    if addresses:

        assert manager.tlb_hit_rate == pytest.approx(
            expected_hits / len(addresses) * 100
        )

        assert manager.tlb_miss_rate == pytest.approx(
            expected_misses / len(addresses) * 100
        )

    else:

        assert manager.tlb_hit_rate == 0.0
        assert manager.tlb_miss_rate == 0.0

    return manager

@pytest.mark.parametrize(
    "ram_strategy,tlb_strategy",
    POLICY_COMBINATIONS,
)
def test_randomized_tlb_coherence(
    ram_strategy,
    tlb_strategy,
):

    rng = random.Random(2029)

    for _ in range(50):

        page_count = rng.randint(1, 16)

        frame_count = rng.randint(1, 8)

        tlb_capacity = rng.randint(1, 12)

        page_size = rng.choice([
            1, 16, 64, 100,
            128, 256, 4096,
        ])

        addresses = [
            rng.randrange(
                page_count * page_size
            )
            for _ in range(50)
        ]

        assert_valid_tlb_simulation(
            addresses=addresses,
            page_count=page_count,
            frame_count=frame_count,
            page_size=page_size,
            tlb_capacity=tlb_capacity,
            ram_strategy=ram_strategy,
            tlb_strategy=tlb_strategy,
        )

def test_tlb_single_entry_capacity():

    manager = assert_valid_tlb_simulation(
        addresses=[0, 128, 10, 256, 257],
        page_count=8,
        frame_count=3,
        page_size=128,
        tlb_capacity=1,
        ram_strategy="FIFO",
        tlb_strategy="LRU",
    )

    assert manager.page_faults == 3
    assert manager.page_hits == 2

    assert manager.tlb_hits == 1
    assert manager.tlb_misses == 4

    assert manager.tlb_entries == (
        TLBEntry(2, 2),
    )


def test_tlb_larger_than_physical_memory():

    for ram_strategy, tlb_strategy in (
        POLICY_COMBINATIONS
    ):

        manager = VirtualMemoryManager(
            page_count=8,
            frame_count=2,
            page_size=128,
            strategy=ram_strategy,
            tlb_capacity=5,
            tlb_strategy=tlb_strategy,
        )

        invalidations = 0

        for address in (
            0, 128, 256, 0, 384, 128
        ):

            result = manager.access(address)

            assert len(result.tlb_entries) <= 2

            assert result.tlb_evicted_entry is None

            if result.tlb_invalidated_entry is not None:

                invalidations += 1

            for entry in result.tlb_entries:

                assert result.frames[
                    entry.frame_number
                ] == entry.page_number

        assert invalidations == 4

        assert manager.page_faults == 6

        assert manager.tlb_misses == 6

def test_ram_eviction_of_uncached_page():

    manager = VirtualMemoryManager(
        page_count=8,
        frame_count=3,
        page_size=128,
        strategy="FIFO",
        tlb_capacity=1,
        tlb_strategy="FIFO",
    )

    manager.access(0)
    manager.access(128)
    manager.access(256)

    result = manager.access(384)

    # Page zero leaves RAM
    assert result.evicted_page == 0

    # Its translation was already absent
    assert result.tlb_invalidated_entry is None

    # TLB capacity replacement is independent
    assert result.tlb_evicted_entry == (
        TLBEntry(2, 2)
    )

    assert result.frames == (3, 1, 2)

    assert result.tlb_entries == (
        TLBEntry(3, 0),
    )


def test_invalidation_prevents_unnecessary_eviction():

    manager = VirtualMemoryManager(
        page_count=8,
        frame_count=2,
        page_size=128,
        strategy="FIFO",
        tlb_capacity=2,
        tlb_strategy="LRU",
    )

    manager.access(0)
    manager.access(128)

    result = manager.access(256)

    assert result.evicted_page == 0

    assert result.tlb_invalidated_entry == (
        TLBEntry(0, 0)
    )

    # Invalidation freed a TLB slot
    assert result.tlb_evicted_entry is None

    assert result.tlb_entries == (
        TLBEntry(1, 1),
        TLBEntry(2, 0),
    )

    assert manager.tlb_misses == 3

    assert manager.replacements == 1

def test_tlb_offset_independence():

    first_addresses = [
        0, 128, 0, 256, 0, 384
    ]

    second_addresses = [
        10, 140, 50, 300, 70, 400
    ]

    for ram_strategy, tlb_strategy in (
        POLICY_COMBINATIONS
    ):

        first = VirtualMemoryManager(
            8, 3, 128,
            strategy=ram_strategy,
            tlb_capacity=2,
            tlb_strategy=tlb_strategy,
        )

        second = VirtualMemoryManager(
            8, 3, 128,
            strategy=ram_strategy,
            tlb_capacity=2,
            tlb_strategy=tlb_strategy,
        )

        for a, b in zip(
            first_addresses,
            second_addresses,
            strict=True,
        ):

            left = first.access(a)
            right = second.access(b)

            assert left.hit == right.hit

            assert left.tlb_hit == right.tlb_hit

            assert left.frames == right.frames

            assert left.tlb_entries == right.tlb_entries

            assert left.evicted_page == right.evicted_page

            assert left.tlb_evicted_entry == (
                right.tlb_evicted_entry
            )

            assert left.tlb_invalidated_entry == (
                right.tlb_invalidated_entry
            )

            assert left.translation.frame_number == (
                right.translation.frame_number
            )

            assert left.translation.offset != (
                right.translation.offset
            )

        assert first.tlb_hits == second.tlb_hits

        assert first.tlb_misses == second.tlb_misses

def test_invalid_access_preserves_replacement_order():

    for ram_strategy, tlb_strategy in (
        POLICY_COMBINATIONS
    ):

        actual = VirtualMemoryManager(
            8, 3, 128,
            strategy=ram_strategy,
            tlb_capacity=2,
            tlb_strategy=tlb_strategy,
        )

        reference = VirtualMemoryManager(
            8, 3, 128,
            strategy=ram_strategy,
            tlb_capacity=2,
            tlb_strategy=tlb_strategy,
        )

        for address in (0, 128, 10, 256):

            assert actual.access(address) == (
                reference.access(address)
            )

        for invalid in (
            -1, 1024, 5000
        ):

            with pytest.raises(ValueError):

                actual.access(invalid)

        for invalid in (
            None, True, "128", 1.5
        ):

            with pytest.raises(TypeError):

                actual.access(invalid)

        # Subsequent accesses must remain identical
        for address in (
            384, 128, 0, 256, 10
        ):

            assert actual.access(address) == (
                reference.access(address)
            )

        assert actual.tlb_hits == reference.tlb_hits

        assert actual.tlb_misses == reference.tlb_misses

        assert actual.page_faults == reference.page_faults

        assert actual.replacements == reference.replacements

def test_tlb_snapshots_remain_immutable():

    manager = VirtualMemoryManager(
        8, 2, 128,
        strategy="LRU",
        tlb_capacity=2,
        tlb_strategy="LRU",
    )

    first = manager.access(0)

    second = manager.access(128)

    manager.access(10)
    manager.access(256)
    manager.access(384)

    assert first.frames == (0, None)

    assert first.tlb_entries == (
        TLBEntry(0, 0),
    )

    assert second.frames == (0, 1)

    assert second.tlb_entries == (
        TLBEntry(0, 0),
        TLBEntry(1, 1),
    )

    with pytest.raises(FrozenInstanceError):

        first.tlb_hit = True

    with pytest.raises(FrozenInstanceError):

        first.tlb_entries[0].frame_number = 99

def test_tlb_managers_are_isolated():

    first = VirtualMemoryManager(
        8, 2, 128,
        strategy="FIFO",
        tlb_capacity=2,
        tlb_strategy="FIFO",
    )

    second = VirtualMemoryManager(
        8, 2, 128,
        strategy="LRU",
        tlb_capacity=2,
        tlb_strategy="LRU",
    )

    first.access(0)
    first.access(128)
    first.access(10)

    assert second.frames == (None, None)

    assert second.tlb_entries == ()

    assert second.tlb_hits == 0
    assert second.tlb_misses == 0

    first_cache = first.tlb_entries
    first_frames = first.frames

    second.access(256)
    second.access(384)
    second.access(512)

    assert first.tlb_entries == first_cache

    assert first.frames == first_frames

    assert first.tlb_hits == 1
    assert first.tlb_misses == 2

    assert second.tlb_hits == 0
    assert second.tlb_misses == 3

    assert first.page_faults == 2
    assert second.page_faults == 3
