
import random

import pytest

from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==================================================
# INITIAL STATE
# ==================================================

def test_empty_bitmap():

    bitmap = BlockBitmap()

    assert bitmap.block_count == 128

    assert bitmap.used_count == 0
    assert bitmap.free_count == 128

    assert bitmap.allocated_blocks == ()
    assert bitmap.free_blocks == tuple(range(128))

    assert bitmap.utilization == 0.0

    assert not bitmap.is_full

    assert bitmap.to_bytes() == bytes(16)


# ==================================================
# EXACT BINARY REPRESENTATION
# ==================================================

def test_exact_bit_encoding_and_boundaries():

    bitmap = BlockBitmap()

    selected = {0, 7, 8, 19, 127}

    bitmap.allocate(128)

    bitmap.release(
        block
        for block in range(128)
        if block not in selected
    )

    expected = bytearray(16)

    expected[0] = 0x81
    expected[1] = 0x01
    expected[2] = 0x08
    expected[15] = 0x80

    assert bitmap.to_bytes() == bytes(expected)

    restored = BlockBitmap.from_bytes(
        bytes(expected)
    )

    assert restored.allocated_blocks == (
        0, 7, 8, 19, 127
    )

    assert restored.used_count == 5

    for block in range(128):

        assert restored.is_allocated(block) == (
            block in selected
        )


# ==================================================
# ALLOCATION AND BLOCK REUSE
# ==================================================

def test_allocation_and_non_contiguous_reuse():

    bitmap = BlockBitmap()

    assert bitmap.allocate(6) == (
        0, 1, 2, 3, 4, 5
    )

    bitmap.release([1, 3])

    assert bitmap.allocated_blocks == (
        0, 2, 4, 5
    )

    assert bitmap.allocate(3) == (
        1, 3, 6
    )

    assert bitmap.allocated_blocks == tuple(range(7))

    assert bitmap.used_count == 7
    assert bitmap.free_count == 121

    assert bitmap.utilization == pytest.approx(
        7 / 128 * 100
    )


def test_zero_block_operations():

    bitmap = BlockBitmap()

    bitmap.allocate(4)

    original = bitmap.to_bytes()

    assert bitmap.allocate(0) == ()

    bitmap.release([])

    assert bitmap.to_bytes() == original


def test_full_disk_and_failed_allocation():

    bitmap = BlockBitmap()

    assert bitmap.allocate(126) == tuple(range(126))

    original = bitmap.to_bytes()

    with pytest.raises(
        ValueError,
        match="Not enough free blocks",
    ):

        bitmap.allocate(3)

    assert bitmap.to_bytes() == original

    assert bitmap.free_count == 2

    assert bitmap.allocate(2) == (126, 127)

    assert bitmap.is_full

    assert bitmap.free_count == 0

    assert bitmap.utilization == 100.0

    assert bitmap.to_bytes() == b"\xff" * 16

    with pytest.raises(ValueError):
        bitmap.allocate(1)

    assert bitmap.to_bytes() == b"\xff" * 16

    bitmap.release([0, 127])

    assert not bitmap.is_full

    assert bitmap.allocate(2) == (0, 127)

    bitmap.release(range(128))

    assert bitmap.to_bytes() == bytes(16)


# ==================================================
# INVALID OPERATIONS
# ==================================================

def test_failed_release_is_atomic():

    bitmap = BlockBitmap()

    bitmap.allocate(4)

    original = bitmap.to_bytes()

    invalid_requests = [
        [0, 0],
        [0, 4],
        [1, 128],
        [2, -1],
        [0, True],
        [1, "2"],
    ]

    for blocks in invalid_requests:

        with pytest.raises((TypeError, ValueError)):
            bitmap.release(blocks)

        assert bitmap.to_bytes() == original

        assert bitmap.allocated_blocks == (
            0, 1, 2, 3
        )

    bitmap.release([1])

    with pytest.raises(ValueError, match="already free"):
        bitmap.release([1])

    assert bitmap.allocated_blocks == (0, 2, 3)


def test_invalid_block_numbers_and_counts():

    bitmap = BlockBitmap()

    for value in (True, False, 1.5, "1", None):

        with pytest.raises(TypeError):
            bitmap.is_allocated(value)

        with pytest.raises(TypeError):
            bitmap.allocate(value)

    for value in (-1, 128, 200):

        with pytest.raises(ValueError):
            bitmap.is_allocated(value)

    for value in (-1, 129, 1000):

        with pytest.raises(ValueError):
            bitmap.allocate(value)

    assert bitmap.to_bytes() == bytes(16)


def test_invalid_binary_representation():

    for value in (
        None,
        "bitmap",
        16,
        bytearray(16),
        [0] * 16,
    ):

        with pytest.raises(TypeError):
            BlockBitmap.from_bytes(value)

    for length in (0, 1, 15, 17, 128):

        with pytest.raises(ValueError):
            BlockBitmap.from_bytes(bytes(length))


# ==================================================
# SERIALIZATION AND ISOLATION
# ==================================================

def test_serialization_and_instance_isolation():

    original = BlockBitmap()

    original.allocate(10)

    snapshot = original.to_bytes()

    restored = BlockBitmap.from_bytes(snapshot)

    assert restored.to_bytes() == snapshot

    assert restored.allocated_blocks == tuple(range(10))

    restored.release([0, 1])

    restored.allocate(3)

    assert original.to_bytes() == snapshot

    assert original.used_count == 10

    assert restored.used_count == 11

    original.release(range(10))

    assert original.used_count == 0

    assert restored.used_count == 11

    assert isinstance(snapshot, bytes)

    assert snapshot == b"\xff\x03" + bytes(14)


# ==================================================
# DISK PERSISTENCE
# ==================================================

def test_bitmap_disk_persistence(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    disk.write(DATA_OFFSET, b"ESINOS DATA")

    before = path.read_bytes()

    bitmap = BlockBitmap()

    bitmap.allocate(19)

    bitmap.release([0, 8, 16])

    bitmap.write_to(disk)

    after = path.read_bytes()

    assert after[:BITMAP_OFFSET] == before[:BITMAP_OFFSET]

    end = BITMAP_OFFSET + BITMAP_SIZE

    assert after[end:] == before[end:]

    assert after[BITMAP_OFFSET:end] == bitmap.to_bytes()

    reopened = VirtualDisk.open(path)

    restored = BlockBitmap.read_from(reopened)

    assert restored.to_bytes() == bitmap.to_bytes()

    assert restored.used_count == 16

    assert restored.free_count == 112

    assert not restored.is_allocated(0)
    assert not restored.is_allocated(8)
    assert not restored.is_allocated(16)

    assert reopened.read(
        DATA_OFFSET, 11
    ) == b"ESINOS DATA"

    assert path.stat().st_size == DISK_SIZE


def test_invalid_disk_is_not_modified(tmp_path):

    bitmap = BlockBitmap()

    bitmap.allocate(3)

    blank = VirtualDisk.create(
        tmp_path / "blank.disk"
    )

    incompatible = VirtualDisk.create(
        tmp_path / "small.disk",
        size=128,
    )

    corrupted = VirtualDisk.create(
        tmp_path / "corrupted.disk"
    )

    corrupted.write(0, b"INVALID!")

    for disk in (blank, incompatible, corrupted):

        original = disk.path.read_bytes()

        with pytest.raises(ValueError):
            BlockBitmap.read_from(disk)

        with pytest.raises(ValueError):
            bitmap.write_to(disk)

        assert disk.path.read_bytes() == original

    with pytest.raises(TypeError):
        BlockBitmap.read_from(None)

    with pytest.raises(TypeError):
        bitmap.write_to(None)


# ==================================================
# RANDOMIZED REFERENCE AUDIT
# ==================================================

def test_randomized_bitmap_reference_audit():

    rng = random.Random(2032)

    for _ in range(50):

        bitmap = BlockBitmap()

        # Independent reference model.
        allocated = set()

        for _ in range(100):

            if rng.random() < 0.6:

                count = rng.randint(0, 12)

                free = sorted(
                    set(range(128)) - allocated
                )

                original = bitmap.to_bytes()

                if count > len(free):

                    with pytest.raises(ValueError):
                        bitmap.allocate(count)

                    assert bitmap.to_bytes() == original

                else:

                    expected = tuple(free[:count])

                    assert bitmap.allocate(count) == expected

                    allocated.update(expected)

            else:

                count = rng.randint(
                    0,
                    min(12, len(allocated)),
                )

                selected = rng.sample(
                    sorted(allocated),
                    count,
                )

                bitmap.release(selected)

                allocated.difference_update(selected)

            # Check all allocation invariants.
            assert bitmap.allocated_blocks == tuple(
                sorted(allocated)
            )

            assert bitmap.free_blocks == tuple(
                sorted(set(range(128)) - allocated)
            )

            assert bitmap.used_count == len(allocated)

            assert bitmap.free_count == 128 - len(allocated)

            assert bitmap.is_full == (len(allocated) == 128)

            # Independent binary representation.
            expected_integer = sum(
                2 ** block
                for block in allocated
            )

            expected_bytes = expected_integer.to_bytes(
                16, "little"
            )

            assert bitmap.to_bytes() == expected_bytes

            restored = BlockBitmap.from_bytes(
                expected_bytes
            )

            assert restored.allocated_blocks == (
                bitmap.allocated_blocks
            )
