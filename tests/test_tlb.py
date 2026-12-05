
import pytest

from esinos.memory.tlb.tlb import TLB
from esinos.memory.tlb.tlb import TLBEntry



def test_tlb_initialization():

    tlb = TLB(3)

    assert tlb.capacity == 3
    assert tlb.size == 0
    assert tlb.is_full is False

    assert tlb.entries == ()

    assert tlb.hits == 0
    assert tlb.misses == 0
    assert tlb.total_lookups == 0

    assert tlb.hit_rate == 0.0
    assert tlb.miss_rate == 0.0


def test_tlb_rejects_invalid_capacity():

    for value in (None, True, "3", 3.5):

        with pytest.raises(TypeError):
            TLB(value)

    for value in (0, -1):

        with pytest.raises(ValueError):
            TLB(value)


def test_tlb_insertion():

    tlb = TLB(3)

    evicted = tlb.insert(2, 5)

    assert evicted is None
    assert tlb.size == 1

    assert tlb.entries == (
        TLBEntry(2, 5),
    )

    assert tlb.is_full is False

    # Insertion is not a lookup
    assert tlb.total_lookups == 0


def test_tlb_lookup_hit():

    tlb = TLB(2)

    tlb.insert(2, 5)

    assert tlb.lookup(2) == 5

    assert tlb.hits == 1
    assert tlb.misses == 0
    assert tlb.total_lookups == 1

    assert tlb.hit_rate == 100.0
    assert tlb.miss_rate == 0.0


def test_tlb_lookup_miss():

    tlb = TLB(2)

    assert tlb.lookup(7) is None

    assert tlb.hits == 0
    assert tlb.misses == 1
    assert tlb.total_lookups == 1

    assert tlb.hit_rate == 0.0
    assert tlb.miss_rate == 100.0

    assert tlb.size == 0


def test_tlb_accepts_page_and_frame_zero():

    tlb = TLB(2)

    tlb.insert(0, 0)

    assert tlb.lookup(0) == 0

    assert tlb.hits == 1
    assert tlb.misses == 0


def test_tlb_statistics():

    tlb = TLB(3)

    tlb.insert(1, 2)
    tlb.insert(2, 4)

    assert tlb.lookup(1) == 2
    assert tlb.lookup(2) == 4
    assert tlb.lookup(3) is None
    assert tlb.lookup(1) == 2

    assert tlb.hits == 3
    assert tlb.misses == 1

    assert tlb.total_lookups == 4

    assert tlb.hit_rate == 75.0
    assert tlb.miss_rate == 25.0


def test_tlb_fifo_replacement():

    tlb = TLB(2)

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    assert tlb.is_full is True

    # A hit must not refresh FIFO order
    assert tlb.lookup(1) == 4

    evicted = tlb.insert(3, 6)

    assert evicted == TLBEntry(1, 4)

    assert tlb.entries == (
        TLBEntry(2, 5),
        TLBEntry(3, 6),
    )

    assert tlb.size == 2

    assert tlb.lookup(1) is None
    assert tlb.lookup(3) == 6


def test_tlb_updates_existing_mapping():

    tlb = TLB(2)

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    evicted = tlb.insert(1, 7)

    assert evicted is None

    assert tlb.size == 2

    assert tlb.entries == (
        TLBEntry(1, 7),
        TLBEntry(2, 5),
    )

    assert tlb.lookup(1) == 7

    # Updating an entry preserves FIFO position
    evicted = tlb.insert(3, 8)

    assert evicted == TLBEntry(1, 7)


def test_tlb_invalidation():

    tlb = TLB(2)

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    removed = tlb.invalidate(1)

    assert removed == TLBEntry(1, 4)
    assert tlb.size == 1

    assert tlb.is_full is False

    assert tlb.invalidate(1) is None

    # Invalidation does not change statistics
    assert tlb.total_lookups == 0

    assert tlb.lookup(1) is None
    assert tlb.lookup(2) == 5

    # A free slot is now available
    assert tlb.insert(3, 6) is None


def test_tlb_clear_and_reset_statistics():

    tlb = TLB(2)

    tlb.insert(1, 4)

    tlb.lookup(1)
    tlb.lookup(2)

    tlb.clear()

    assert tlb.size == 0
    assert tlb.entries == ()

    # Clearing the cache preserves counters
    assert tlb.hits == 1
    assert tlb.misses == 1

    tlb.insert(3, 6)

    tlb.reset_statistics()

    assert tlb.hits == 0
    assert tlb.misses == 0
    assert tlb.total_lookups == 0

    assert tlb.hit_rate == 0.0
    assert tlb.miss_rate == 0.0

    # Resetting statistics preserves mappings
    assert tlb.entries == (
        TLBEntry(3, 6),
    )


def test_tlb_invalid_operations_preserve_state():

    tlb = TLB(2)

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    snapshot = tlb.entries

    for value in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            tlb.lookup(value)

        with pytest.raises(TypeError):
            tlb.invalidate(value)

        with pytest.raises(TypeError):
            tlb.insert(value, 6)

        with pytest.raises(TypeError):
            tlb.insert(3, value)

    with pytest.raises(ValueError):
        tlb.lookup(-1)

    with pytest.raises(ValueError):
        tlb.invalidate(-1)

    with pytest.raises(ValueError):
        tlb.insert(-1, 6)

    with pytest.raises(ValueError):
        tlb.insert(3, -1)

    assert tlb.entries == snapshot
    assert tlb.total_lookups == 0

    evicted = tlb.insert(3, 6)

    assert evicted == TLBEntry(1, 4)

    # Previous snapshots must remain unchanged
    assert snapshot == (
        TLBEntry(1, 4),
        TLBEntry(2, 5),
    )
