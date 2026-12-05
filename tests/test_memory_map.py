
import pytest

from esinos.memory.allocation.block import MemoryBlock
from esinos.memory.allocation.manager import MemoryManager
from esinos.ui.memory.reports.memory_map import render_memory_map


def test_empty_memory_map():
    manager = MemoryManager(100)

    output = render_memory_map(manager)

    assert "ESINOS | PHYSICAL MEMORY MAP" in output
    assert "Total Memory: 100 B" in output
    assert "[0, 100)" in output
    assert "[FREE:100B]" in output
    assert "Used Memory: 0 B" in output
    assert "Free Memory: 100 B" in output
    assert "Memory Utilization: 0.00%" in output


def test_memory_map_with_allocations():
    manager = MemoryManager(1024)

    manager.allocate("P1", 256)
    manager.allocate("P2", 128)

    output = render_memory_map(manager)

    assert "[0, 256)" in output
    assert "[256, 384)" in output
    assert "[384, 1024)" in output

    assert "[P1:256B]" in output
    assert "[P2:128B]" in output
    assert "[FREE:640B]" in output

    assert "Used Memory: 384 B" in output
    assert "Free Memory: 640 B" in output
    assert "Memory Utilization: 37.50%" in output


def test_memory_map_shows_fragmentation():
    manager = MemoryManager(100)

    manager.allocate("P1", 30)
    manager.allocate("P2", 30)
    manager.allocate("P3", 30)

    manager.release("P1")
    manager.release("P3")

    output = render_memory_map(manager)

    assert "[FREE:30B]" in output
    assert "[P2:30B]" in output
    assert "[FREE:40B]" in output

    assert "Free Memory: 70 B" in output
    assert "Largest Free Block: 40 B" in output
    assert "External Fragmentation: 30 B" in output
    assert "Memory Utilization: 30.00%" in output


def test_memory_map_after_coalescing():
    manager = MemoryManager(100)

    manager.allocate("P1", 20)
    manager.allocate("P2", 30)

    manager.release("P1")
    manager.release("P2")

    output = render_memory_map(manager)

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )

    assert "[FREE:100B]" in output
    assert "External Fragmentation: 0 B" in output
    assert "Memory Utilization: 0.00%" in output


def test_memory_map_full_capacity():
    manager = MemoryManager(64)

    manager.allocate("P1", 64)

    output = render_memory_map(manager)

    assert "[P1:64B]" in output
    assert "Used Memory: 64 B" in output
    assert "Free Memory: 0 B" in output
    assert "Largest Free Block: 0 B" in output
    assert "Memory Utilization: 100.00%" in output


def test_memory_map_rejects_invalid_input():
    for invalid in (None, "memory", 100, []):
        with pytest.raises(TypeError):
            render_memory_map(invalid)


def test_memory_map_does_not_modify_manager():
    manager = MemoryManager(100)

    manager.allocate("P1", 20)
    manager.allocate("P2", 30)

    before = manager.blocks

    first = render_memory_map(manager)
    second = render_memory_map(manager)

    assert first == second
    assert manager.blocks == before
    assert manager.used_memory == 50


def test_memory_map_handles_large_addresses_and_pid():
    manager = MemoryManager(1_000_100)

    manager.allocate(
        "PROCESS_LONG_NAME",
        1_000_000,
    )

    output = render_memory_map(manager)

    assert "[0, 1000000)" in output
    assert "[1000000, 1000100)" in output

    assert "PROCESS_LONG_NAME" in output
    assert "Free Memory: 100 B" in output
    assert "Memory Utilization: 99.99%" in output

    assert "Address ranges: [start, end)" in output
