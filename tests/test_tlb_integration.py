
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.tlb.tlb import TLBEntry

from esinos.memory.virtual.virtual_memory import VirtualMemoryManager


def make_manager(
    strategy="FIFO",
    tlb_strategy="FIFO",
    frames=3,
    capacity=2,
):

    return VirtualMemoryManager(
        page_count=8,
        frame_count=frames,
        page_size=128,
        strategy=strategy,
        tlb_capacity=capacity,
        tlb_strategy=tlb_strategy,
    )


def test_tlb_disabled_by_default():

    manager = VirtualMemoryManager(
        8, 3, 128
    )

    result = manager.access(0)

    assert manager.tlb_enabled is False
    assert manager.tlb_capacity is None
    assert manager.tlb_strategy is None

    assert manager.tlb_entries == ()
    assert manager.tlb_hits == 0
    assert manager.tlb_misses == 0

    assert manager.tlb_hit_rate == 0.0
    assert manager.tlb_miss_rate == 0.0

    assert result.tlb_hit is None
    assert result.tlb_miss is False
    assert result.tlb_entries == ()


def test_tlb_configuration_validation():

    manager = make_manager(
        strategy="FIFO",
        tlb_strategy="LRU",
    )

    assert manager.tlb_enabled is True
    assert manager.tlb_capacity == 2
    assert manager.tlb_strategy == "LRU"
    assert manager.strategy == "FIFO"

    for capacity in (0, -1):

        with pytest.raises(ValueError):
            make_manager(capacity=capacity)

    for capacity in (True, "2", 2.5):

        with pytest.raises(TypeError):
            make_manager(capacity=capacity)

    with pytest.raises(ValueError):
        make_manager(tlb_strategy="OPT")

    with pytest.raises(TypeError):
        make_manager(tlb_strategy=True)


def test_first_access_causes_tlb_miss_and_fault():

    manager = make_manager()

    result = manager.access(275)

    assert result.tlb_hit is False
    assert result.tlb_miss is True

    assert result.page_fault is True

    assert result.translation.page_number == 2
    assert result.translation.frame_number == 0
    assert result.translation.physical_address == 19

    assert result.tlb_entries == (
        TLBEntry(2, 0),
    )

    assert manager.tlb_hits == 0
    assert manager.tlb_misses == 1

    assert manager.page_faults == 1


def test_tlb_hit_bypasses_address_translator(
    monkeypatch,
):

    manager = make_manager()

    first = manager.access(275)

    assert first.tlb_miss

    def unexpected_translation(address):

        pytest.fail(
            "TLB hit must bypass page table translation"
        )

    monkeypatch.setattr(
        manager._translator,
        "translate",
        unexpected_translation,
    )

    result = manager.access(300)

    assert result.tlb_hit is True
    assert result.page_fault is False
    assert result.hit is True

    # Frame zero is a valid cached frame
    assert result.translation.frame_number == 0
    assert result.translation.offset == 44
    assert result.translation.physical_address == 44

    assert manager.tlb_hits == 1
    assert manager.tlb_misses == 1

    assert manager.tlb_hit_rate == 50.0
    assert manager.tlb_miss_rate == 50.0


def test_tlb_miss_without_page_fault():

    manager = make_manager(
        frames=3,
        capacity=1,
    )

    manager.access(0)

    second = manager.access(128)

    assert second.tlb_evicted_entry == (
        TLBEntry(0, 0)
    )

    # Page zero remains resident in RAM
    result = manager.access(10)

    assert result.tlb_miss is True
    assert result.hit is True
    assert result.page_fault is False

    assert result.translation.physical_address == 10

    assert result.evicted_page is None

    assert result.tlb_evicted_entry == (
        TLBEntry(1, 1)
    )

    assert result.frames == (0, 1, None)

    assert manager.tlb_hits == 0
    assert manager.tlb_misses == 3

    assert manager.page_hits == 1
    assert manager.page_faults == 2

    assert manager.replacements == 0


def test_ram_eviction_invalidates_tlb_mapping():

    manager = make_manager(
        frames=2,
        capacity=3,
    )

    first = manager.access(0)

    manager.access(128)

    result = manager.access(256)

    assert result.evicted_page == 0

    assert result.tlb_invalidated_entry == (
        TLBEntry(0, 0)
    )

    # Invalidation is not a capacity eviction
    assert result.tlb_evicted_entry is None

    assert result.frames == (2, 1)

    assert result.tlb_entries == (
        TLBEntry(1, 1),
        TLBEntry(2, 0),
    )

    # Previously evicted page must fault again
    repeated = manager.access(10)

    assert repeated.tlb_miss is True
    assert repeated.page_fault is True

    assert repeated.evicted_page == 1

    # Original snapshot remains unchanged
    assert first.tlb_entries == (
        TLBEntry(0, 0),
    )

    with pytest.raises(FrozenInstanceError):
        first.tlb_hit = True


def test_tlb_hit_updates_ram_lru_order():

    manager = make_manager(
        strategy="LRU",
        tlb_strategy="FIFO",
        frames=2,
        capacity=2,
    )

    manager.access(0)
    manager.access(128)

    hit = manager.access(10)

    assert hit.tlb_hit is True

    result = manager.access(256)

    # Page zero was recently accessed
    # Page one must be selected by RAM LRU
    assert result.evicted_page == 1

    assert result.frames == (0, 2)

    assert result.tlb_invalidated_entry == (
        TLBEntry(1, 1)
    )


def test_invalid_addresses_preserve_tlb_state():

    manager = make_manager(
        strategy="LRU",
        tlb_strategy="LRU",
    )

    manager.access(0)
    manager.access(128)
    manager.access(10)

    before_cache = manager.tlb_entries
    before_frames = manager.frames
    before_table = manager.page_table_entries

    before_statistics = (
        manager.total_accesses,
        manager.page_hits,
        manager.page_faults,
        manager.replacements,
        manager.tlb_hits,
        manager.tlb_misses,
    )

    for address in (-1, 1024, 5000):

        with pytest.raises(ValueError):
            manager.access(address)

    for address in (None, True, "128", 1.5):

        with pytest.raises(TypeError):
            manager.access(address)

    assert manager.tlb_entries == before_cache
    assert manager.frames == before_frames
    assert manager.page_table_entries == before_table

    assert (
        manager.total_accesses,
        manager.page_hits,
        manager.page_faults,
        manager.replacements,
        manager.tlb_hits,
        manager.tlb_misses,
    ) == before_statistics


@pytest.mark.parametrize(
    "ram_strategy,tlb_strategy",
    [
        ("FIFO", "FIFO"),
        ("FIFO", "LRU"),
        ("LRU", "FIFO"),
        ("LRU", "LRU"),
    ],
)
def test_all_tlb_and_ram_policy_combinations(
    ram_strategy,
    tlb_strategy,
):

    addresses = [
        915, 10, 130, 275, 15,
        400, 20, 530, 275, 400,
        30, 400, 275,
    ]

    cached = make_manager(
        strategy=ram_strategy,
        tlb_strategy=tlb_strategy,
    )

    # Reference manager without TLB
    baseline = VirtualMemoryManager(
        8, 3, 128,
        strategy=ram_strategy,
    )

    # Independent reference cache
    expected_cache = []

    expected_hits = 0
    expected_misses = 0

    for address in addresses:

        expected = baseline.access(address)

        page = address // 128

        cached_pages = [
            entry.page_number
            for entry in expected_cache
        ]

        expected_hit = page in cached_pages

        if expected_hit:

            expected_hits += 1

            if tlb_strategy == "LRU":

                index = cached_pages.index(page)

                entry = expected_cache.pop(index)

                expected_cache.append(entry)

        else:

            expected_misses += 1

        actual = cached.access(address)

        # TLB must not affect RAM decisions
        assert actual.translation == (
            expected.translation
        )

        assert actual.hit == expected.hit
        assert actual.evicted_page == expected.evicted_page
        assert actual.frames == expected.frames

        assert actual.tlb_hit == expected_hit

        # Invalidate any evicted physical page
        if expected.evicted_page is not None:

            expected_cache = [
                entry
                for entry in expected_cache
                if entry.page_number
                != expected.evicted_page
            ]

        # Simulate TLB capacity replacement
        if not expected_hit:

            if len(expected_cache) == 2:
                expected_cache.pop(0)

            expected_cache.append(
                TLBEntry(
                    page,
                    expected.translation.frame_number,
                )
            )

        assert actual.tlb_entries == tuple(
            expected_cache
        )

        assert len(cached.tlb_entries) <= 2

        # Every TLB mapping must be valid
        for entry in cached.tlb_entries:

            assert cached.frames[
                entry.frame_number
            ] == entry.page_number

        # A TLB hit cannot cause a page fault
        if actual.tlb_hit:

            assert actual.page_fault is False

    assert cached.page_hits == baseline.page_hits
    assert cached.page_faults == baseline.page_faults
    assert cached.replacements == baseline.replacements

    assert cached.tlb_hits == expected_hits
    assert cached.tlb_misses == expected_misses

    assert cached.tlb_total_lookups == len(addresses)

    assert cached.tlb_hits <= cached.page_hits

    assert cached.page_faults <= cached.tlb_misses

    assert cached.tlb_hit_rate == pytest.approx(
        expected_hits / len(addresses) * 100
    )

    assert cached.tlb_miss_rate == pytest.approx(
        expected_misses / len(addresses) * 100
    )
