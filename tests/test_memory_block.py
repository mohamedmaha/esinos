
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.allocation.block import MemoryBlock


def test_free_memory_block():
    block = MemoryBlock(start=0, size=128)

    assert block.start == 0
    assert block.size == 128
    assert block.pid is None
    assert block.is_free is True
    assert block.end == 128


def test_allocated_memory_block():
    block = MemoryBlock(
        start=100,
        size=50,
        pid="P1",
    )

    assert block.pid == "P1"
    assert block.is_free is False
    assert block.end == 150
    assert block.contains(149)


def test_end_is_exclusive_and_blocks_can_be_adjacent():
    first = MemoryBlock(0, 100, "P1")
    second = MemoryBlock(100, 50, "P2")

    assert first.end == second.start

    assert first.contains(0)
    assert first.contains(99)
    assert not first.contains(100)

    assert second.contains(100)
    assert second.contains(149)
    assert not second.contains(150)
    assert not first.contains(-1)


def test_rejects_invalid_start():
    for value in (True, 1.5, "0", None):
        with pytest.raises(TypeError):
            MemoryBlock(value, 10)

    with pytest.raises(ValueError):
        MemoryBlock(-1, 10)


def test_rejects_invalid_size():
    for value in (True, 2.5, "10", None):
        with pytest.raises(TypeError):
            MemoryBlock(0, value)

    for value in (0, -5):
        with pytest.raises(ValueError):
            MemoryBlock(0, value)


def test_rejects_invalid_pid():
    with pytest.raises(TypeError):
        MemoryBlock(0, 10, 123)

    for value in ("", "   "):
        with pytest.raises(ValueError):
            MemoryBlock(0, 10, value)


def test_contains_requires_integer_address():
    block = MemoryBlock(10, 20)

    for address in (True, 12.5, "15", None):
        with pytest.raises(TypeError):
            block.contains(address)


def test_memory_block_is_immutable():
    block = MemoryBlock(0, 100, "P1")

    with pytest.raises(FrozenInstanceError):
        block.size = 200

    assert block.size == 100
    assert block.end == 100
