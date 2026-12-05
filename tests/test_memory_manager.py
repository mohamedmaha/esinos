
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.allocation.block import MemoryBlock
from esinos.memory.allocation.manager import MemoryManager


def test_memory_manager_initialization():
    manager = MemoryManager(1024)

    assert manager.total_size == 1024
    assert manager.free_memory == 1024
    assert manager.used_memory == 0

    assert manager.blocks == (
        MemoryBlock(0, 1024),
    )


def test_rejects_invalid_memory_capacity():
    for value in (None, True, 100.5, "100"):
        with pytest.raises(TypeError):
            MemoryManager(value)

    for value in (0, -100):
        with pytest.raises(ValueError):
            MemoryManager(value)


def test_allocate_splits_free_block():
    manager = MemoryManager(1024)

    p1 = manager.allocate("P1", 256)
    p2 = manager.allocate("P2", 128)

    assert p1 == MemoryBlock(0, 256, "P1")
    assert p2 == MemoryBlock(256, 128, "P2")

    assert manager.blocks == (
        MemoryBlock(0, 256, "P1"),
        MemoryBlock(256, 128, "P2"),
        MemoryBlock(384, 640),
    )

    assert manager.used_memory == 384
    assert manager.free_memory == 640


def test_allocate_exact_fit():
    manager = MemoryManager(100)

    block = manager.allocate("P1", 100)

    assert block == MemoryBlock(0, 100, "P1")
    assert manager.free_memory == 0
    assert manager.largest_free_block == 0
    assert len(manager.blocks) == 1


def test_first_fit_reuses_first_suitable_hole():
    manager = MemoryManager(100)

    manager.allocate("P1", 20)
    manager.allocate("P2", 30)
    manager.allocate("P3", 10)

    manager.release("P2")

    allocated = manager.allocate("P4", 25)

    assert allocated == MemoryBlock(20, 25, "P4")

    assert manager.blocks == (
        MemoryBlock(0, 20, "P1"),
        MemoryBlock(20, 25, "P4"),
        MemoryBlock(45, 5),
        MemoryBlock(50, 10, "P3"),
        MemoryBlock(60, 40),
    )


def test_rejects_invalid_allocation_inputs():
    manager = MemoryManager(100)

    for pid in (None, True, 42):
        with pytest.raises(TypeError):
            manager.allocate(pid, 10)

    for pid in ("", "   "):
        with pytest.raises(ValueError):
            manager.allocate(pid, 10)

    for size in (None, True, 2.5, "10"):
        with pytest.raises(TypeError):
            manager.allocate("P1", size)

    for size in (0, -1):
        with pytest.raises(ValueError):
            manager.allocate("P1", size)


def test_rejects_duplicate_pid():
    manager = MemoryManager(100)

    manager.allocate("P1", 20)

    with pytest.raises(ValueError):
        manager.allocate("P1", 10)

    assert manager.used_memory == 20


def test_failed_allocation_preserves_state():
    manager = MemoryManager(10)

    manager.allocate("P1", 8)

    before = manager.blocks

    assert manager.allocate("P2", 3) is None
    assert manager.blocks == before

    assert manager.used_memory == 8
    assert manager.free_memory == 2


def test_unknown_release_is_rejected():
    manager = MemoryManager(100)

    with pytest.raises(KeyError):
        manager.release("UNKNOWN")

    with pytest.raises(TypeError):
        manager.release(None)

    with pytest.raises(ValueError):
        manager.release("   ")

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )


def test_release_merges_adjacent_free_blocks():
    manager = MemoryManager(100)

    manager.allocate("P1", 20)
    manager.allocate("P2", 30)
    manager.allocate("P3", 20)

    manager.release("P2")

    assert manager.blocks == (
        MemoryBlock(0, 20, "P1"),
        MemoryBlock(20, 30),
        MemoryBlock(50, 20, "P3"),
        MemoryBlock(70, 30),
    )

    manager.release("P1")

    assert manager.blocks[0] == MemoryBlock(0, 50)

    manager.release("P3")

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )

    assert manager.free_memory == 100


def test_external_fragmentation():
    manager = MemoryManager(100)

    manager.allocate("P1", 30)
    manager.allocate("P2", 30)
    manager.allocate("P3", 30)

    manager.release("P1")
    manager.release("P3")

    assert manager.free_memory == 70
    assert manager.largest_free_block == 40
    assert manager.external_fragmentation == 30

    # Enough free bytes exist in total,
    # but no single block is large enough.
    before = manager.blocks

    assert manager.allocate("P4", 50) is None
    assert manager.blocks == before


def test_block_snapshot_is_immutable():
    manager = MemoryManager(100)

    snapshot = manager.blocks

    assert isinstance(snapshot, tuple)

    with pytest.raises(TypeError):
        snapshot[0] = MemoryBlock(0, 50)

    with pytest.raises(FrozenInstanceError):
        snapshot[0].size = 50

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )
