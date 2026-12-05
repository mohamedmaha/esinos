
import pytest

from esinos.memory.tlb.tlb import TLB
from esinos.memory.tlb.tlb import TLBEntry


def test_default_strategy_is_fifo():

    tlb = TLB(3)

    assert tlb.strategy == "FIFO"
    assert tlb.capacity == 3


def test_supported_strategies():

    fifo = TLB(3, strategy="FIFO")
    lru = TLB(3, strategy="LRU")

    assert fifo.strategy == "FIFO"
    assert lru.strategy == "LRU"

    assert fifo.entries == ()
    assert lru.entries == ()


def test_rejects_invalid_strategy_types():

    for strategy in (None, True, 1, 2.5):

        with pytest.raises(TypeError):
            TLB(3, strategy=strategy)


def test_rejects_unsupported_strategies():

    for strategy in ("OPT", "RANDOM", "", "lru"):

        with pytest.raises(ValueError):
            TLB(3, strategy=strategy)


def test_fifo_hit_preserves_insertion_order():

    tlb = TLB(2, strategy="FIFO")

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    assert tlb.lookup(1) == 4

    assert tlb.entries == (
        TLBEntry(1, 4),
        TLBEntry(2, 5),
    )

    evicted = tlb.insert(3, 6)

    assert evicted == TLBEntry(1, 4)

    assert tlb.entries == (
        TLBEntry(2, 5),
        TLBEntry(3, 6),
    )


def test_lru_hit_refreshes_recency():

    tlb = TLB(2, strategy="LRU")

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    assert tlb.lookup(1) == 4

    assert tlb.entries == (
        TLBEntry(2, 5),
        TLBEntry(1, 4),
    )

    evicted = tlb.insert(3, 6)

    assert evicted == TLBEntry(2, 5)

    assert tlb.entries == (
        TLBEntry(1, 4),
        TLBEntry(3, 6),
    )


def test_lru_multiple_hits():

    tlb = TLB(3, strategy="LRU")

    tlb.insert(1, 4)
    tlb.insert(2, 5)
    tlb.insert(3, 6)

    tlb.lookup(1)
    tlb.lookup(2)
    tlb.lookup(1)

    assert tlb.entries == (
        TLBEntry(3, 6),
        TLBEntry(2, 5),
        TLBEntry(1, 4),
    )

    evicted = tlb.insert(4, 7)

    assert evicted == TLBEntry(3, 6)

    assert tlb.hits == 3
    assert tlb.misses == 0


def test_cache_miss_preserves_order():

    for strategy in ("FIFO", "LRU"):

        tlb = TLB(2, strategy=strategy)

        tlb.insert(1, 4)
        tlb.insert(2, 5)

        before = tlb.entries

        assert tlb.lookup(99) is None

        assert tlb.entries == before

        assert tlb.hits == 0
        assert tlb.misses == 1


def test_fifo_update_preserves_order():

    tlb = TLB(2, strategy="FIFO")

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    assert tlb.insert(1, 7) is None

    assert tlb.entries == (
        TLBEntry(1, 7),
        TLBEntry(2, 5),
    )

    assert tlb.total_lookups == 0

    assert tlb.insert(3, 6) == TLBEntry(1, 7)


def test_lru_update_refreshes_recency():

    tlb = TLB(2, strategy="LRU")

    tlb.insert(1, 4)
    tlb.insert(2, 5)

    assert tlb.insert(1, 7) is None

    assert tlb.entries == (
        TLBEntry(2, 5),
        TLBEntry(1, 7),
    )

    assert tlb.total_lookups == 0

    assert tlb.insert(3, 6) == TLBEntry(2, 5)

    assert tlb.lookup(1) == 7


def test_invalidation_and_reinsertion():

    for strategy in ("FIFO", "LRU"):

        tlb = TLB(2, strategy=strategy)

        tlb.insert(1, 4)
        tlb.insert(2, 5)

        assert tlb.invalidate(1) == TLBEntry(1, 4)

        assert tlb.insert(1, 7) is None

        assert tlb.entries == (
            TLBEntry(2, 5),
            TLBEntry(1, 7),
        )

        assert tlb.insert(3, 6) == TLBEntry(2, 5)

        assert tlb.total_lookups == 0


def test_single_entry_cache_under_both_policies():

    for strategy in ("FIFO", "LRU"):

        tlb = TLB(1, strategy=strategy)

        tlb.insert(0, 0)

        assert tlb.lookup(0) == 0

        assert tlb.insert(1, 2) == TLBEntry(0, 0)

        assert tlb.lookup(0) is None
        assert tlb.lookup(1) == 2

        assert tlb.entries == (
            TLBEntry(1, 2),
        )

        assert tlb.hits == 2
        assert tlb.misses == 1
        assert tlb.total_lookups == 3

        assert tlb.hit_rate == pytest.approx(
            66.6666667
        )

        assert tlb.miss_rate == pytest.approx(
            33.3333333
        )
