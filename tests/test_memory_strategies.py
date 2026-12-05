
import pytest

from esinos.memory.allocation.block import MemoryBlock
from esinos.memory.allocation.manager import MemoryManager


def make_fragmented_manager():
    """
    Create three free holes:

    0-40:    FREE (40)
    40-50:   SEP1 (10)
    50-70:   FREE (20)
    70-80:   SEP2 (10)
    80-140:  FREE (60)
    140-150: SEP3 (10)
    """

    manager = MemoryManager(150)

    manager.allocate("A", 40)
    manager.allocate("SEP1", 10)
    manager.allocate("B", 20)
    manager.allocate("SEP2", 10)
    manager.allocate("C", 60)
    manager.allocate("SEP3", 10)

    manager.release("A")
    manager.release("B")
    manager.release("C")

    return manager


def make_equal_holes_manager():
    """Create two free holes of 30 bytes each."""

    manager = MemoryManager(100)

    manager.allocate("A", 30)
    manager.allocate("SEP1", 10)
    manager.allocate("B", 30)
    manager.allocate("SEP2", 10)

    manager.release("A")
    manager.release("B")

    return manager


def test_default_strategy_is_first_fit():
    manager = make_fragmented_manager()

    block = manager.allocate("P4", 18)

    assert block == MemoryBlock(0, 18, "P4")
    assert manager.free_memory == 102


def test_explicit_first_fit():
    manager = make_fragmented_manager()

    block = manager.allocate(
        "P4", 18, strategy="first_fit"
    )

    assert block.start == 0
    assert manager.blocks[1] == MemoryBlock(18, 22)


def test_best_fit_selects_smallest_suitable_hole():
    manager = make_fragmented_manager()

    block = manager.allocate(
        "P4", 18, strategy="best_fit"
    )

    assert block == MemoryBlock(50, 18, "P4")
    assert MemoryBlock(68, 2) in manager.blocks


def test_worst_fit_selects_largest_hole():
    manager = make_fragmented_manager()

    block = manager.allocate(
        "P4", 18, strategy="worst_fit"
    )

    assert block == MemoryBlock(80, 18, "P4")
    assert MemoryBlock(98, 42) in manager.blocks


def test_best_fit_prefers_exact_fit():
    manager = make_fragmented_manager()

    block = manager.allocate(
        "P4", 20, strategy="best_fit"
    )

    assert block == MemoryBlock(50, 20, "P4")
    assert MemoryBlock(50, 20) not in manager.blocks


def test_best_fit_tie_uses_lowest_address():
    manager = make_equal_holes_manager()

    block = manager.allocate(
        "P4", 25, strategy="best_fit"
    )

    assert block.start == 0


def test_worst_fit_tie_uses_lowest_address():
    manager = make_equal_holes_manager()

    block = manager.allocate(
        "P4", 25, strategy="worst_fit"
    )

    assert block.start == 0


def test_all_strategies_preserve_failed_allocation():
    for strategy in (
        "first_fit",
        "best_fit",
        "worst_fit",
    ):
        manager = make_fragmented_manager()

        before = manager.blocks

        # Total free = 120, largest block = 60
        assert manager.allocate(
            "P4", 70, strategy=strategy
        ) is None

        assert manager.blocks == before
        assert manager.free_memory == 120
        assert manager.largest_free_block == 60
        assert manager.external_fragmentation == 60


def test_invalid_strategy_is_rejected():
    manager = make_fragmented_manager()

    before = manager.blocks

    for value in (None, True, 123):
        with pytest.raises(TypeError):
            manager.allocate(
                "P4", 18, strategy=value
            )

    for value in ("", "BEST", "first", "random"):
        with pytest.raises(ValueError):
            manager.allocate(
                "P4", 18, strategy=value
            )

    assert manager.blocks == before


def test_duplicate_pid_rejected_across_strategies():
    manager = make_fragmented_manager()

    manager.allocate(
        "P4", 18, strategy="best_fit"
    )

    before = manager.blocks

    with pytest.raises(ValueError):
        manager.allocate(
            "P4", 10, strategy="worst_fit"
        )

    assert manager.blocks == before
