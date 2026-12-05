
import pytest

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.inode_table import InodeTable

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_SIZE
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET


# ==================================================
# INITIAL STATE
# ==================================================

def test_empty_inode_table():
    table = InodeTable()

    assert table.inode_count == 16
    assert table.used_count == 0
    assert table.free_count == 16
    assert not table.is_full
    assert table.utilization == 0.0

    assert table.allocated_inodes == ()
    assert table.free_inode_numbers == tuple(range(16))

    assert len(table.entries) == 16

    for number, inode in enumerate(table.entries):
        assert inode == Inode(number)
        assert inode.is_free

    assert table.total_file_size == 0
    assert table.total_allocated_space == 0
    assert table.total_internal_fragmentation == 0

    assert table.to_bytes() == bytes(1024)


# ==================================================
# ALLOCATION
# ==================================================

def test_allocate_inodes_and_statistics():
    table = InodeTable()

    first = table.allocate(
        size=150,
        blocks=(0, 4, 7),
    )

    second = table.allocate(
        size=90,
        blocks=(1, 2),
    )

    empty = table.allocate()

    assert first == Inode(0, True, 150, (0, 4, 7))
    assert second == Inode(1, True, 90, (1, 2))
    assert empty == Inode(2, True)

    assert table.get_inode(0) == first

    assert table.allocated_inodes == (
        first, second, empty
    )

    assert table.used_count == 3
    assert table.free_count == 13

    assert table.total_file_size == 240
    assert table.total_allocated_space == 320
    assert table.total_internal_fragmentation == 80

    assert table.utilization == 18.75


def test_update_existing_inode():
    table = InodeTable()

    original = table.allocate(
        64,
        (0,),
    )

    replacement = Inode(
        0, True, 150, (0, 4, 7)
    )

    table.update(replacement)

    assert table.get_inode(0) == replacement

    assert table.used_count == 1
    assert table.total_file_size == 150
    assert table.total_allocated_space == 192
    assert table.total_internal_fragmentation == 42

    # Existing immutable snapshots remain unchanged.
    assert original.size == 64
    assert original.blocks == (0,)


def test_release_and_reuse_inode():
    table = InodeTable()

    first = table.allocate(64, (0,))
    second = table.allocate(128, (1, 2))
    third = table.allocate(64, (3,))

    released = table.release(1)

    assert released == second
    assert table.get_inode(1).is_free

    assert table.used_count == 2

    replacement = table.allocate(
        150, (1, 2, 4)
    )

    assert replacement.inode_number == 1

    assert table.get_inode(0) == first
    assert table.get_inode(2) == third

    assert table.used_count == 3


def test_full_inode_table():
    table = InodeTable()

    for number in range(16):
        inode = table.allocate()
        assert inode.inode_number == number

    assert table.is_full
    assert table.free_count == 0
    assert table.used_count == 16
    assert table.utilization == 100.0

    original = table.to_bytes()

    with pytest.raises(
        ValueError,
        match="No free inode",
    ):
        table.allocate()

    assert table.to_bytes() == original

    table.release(8)

    assert not table.is_full

    replacement = table.allocate()

    assert replacement.inode_number == 8
    assert table.is_full


# ==================================================
# VALIDATION
# ==================================================

def test_invalid_inode_numbers_and_allocation():
    table = InodeTable()

    original = table.to_bytes()

    for number in (-1, 16, 100):
        with pytest.raises(ValueError):
            table.get_inode(number)

        with pytest.raises(ValueError):
            table.release(number)

    for number in (True, False, 1.5, "0", None):
        with pytest.raises(TypeError):
            table.get_inode(number)

        with pytest.raises(TypeError):
            table.release(number)

    invalid_requests = [
        (-1, ()),
        (513, ()),
        (64, ()),
        (128, (0, 0)),
        (64, (128,)),
        (64, [0]),
    ]

    for size, blocks in invalid_requests:
        with pytest.raises((TypeError, ValueError)):
            table.allocate(size, blocks)

        assert table.to_bytes() == original

    assert table.used_count == 0


def test_invalid_updates_and_releases():
    table = InodeTable()

    table.allocate(64, (0,))

    original = table.to_bytes()

    with pytest.raises(
        ValueError,
        match="free inode",
    ):
        table.update(Inode(1, True))

    with pytest.raises(
        ValueError,
        match="release",
    ):
        table.update(Inode(0))

    with pytest.raises(TypeError):
        table.update(None)

    with pytest.raises(
        ValueError,
        match="already free",
    ):
        table.release(1)

    assert table.to_bytes() == original

    table.release(0)

    with pytest.raises(ValueError):
        table.release(0)

    assert table.to_bytes() == bytes(1024)


def test_block_ownership_conflicts_are_rejected():
    table = InodeTable()

    first = table.allocate(
        128, (0, 4)
    )

    second = table.allocate(
        64, (7,)
    )

    original = table.to_bytes()

    # A new inode cannot own an existing block.
    with pytest.raises(
        ValueError,
        match="already owned",
    ):
        table.allocate(
            128, (4, 8)
        )

    assert table.to_bytes() == original

    # Updating an inode cannot steal another block.
    with pytest.raises(
        ValueError,
        match="already owned",
    ):
        table.update(
            Inode(1, True, 128, (7, 0))
        )

    assert table.to_bytes() == original

    assert table.get_inode(0) == first
    assert table.get_inode(1) == second

    # An inode may retain its own blocks.
    table.update(
        Inode(0, True, 150, (0, 4, 8))
    )

    assert table.get_inode(0).blocks == (0, 4, 8)

    # Released ownership can be reused.
    table.release(1)

    replacement = table.allocate(64, (7,))

    assert replacement.inode_number == 1


# ==================================================
# SERIALIZATION
# ==================================================

def test_exact_serialization_and_snapshot_isolation():
    table = InodeTable()

    first = table.allocate(
        150, (7, 2, 4)
    )

    second = table.allocate()

    snapshot = table.entries
    binary = table.to_bytes()

    expected = (
        first.to_bytes()
        + second.to_bytes()
        + bytes(14 * 64)
    )

    assert len(binary) == 1024
    assert binary == expected

    restored = InodeTable.from_bytes(binary)

    assert restored.entries == table.entries
    assert restored.to_bytes() == binary

    restored.release(0)

    assert table.get_inode(0) == first
    assert restored.get_inode(0).is_free

    table.release(0)

    # The old snapshot must not change.
    assert snapshot[0] == first
    assert snapshot[0].allocated

    assert snapshot[1] == second


def test_corrupted_binary_tables_are_rejected():
    for value in (
        None,
        "table",
        bytearray(1024),
        1024,
    ):
        with pytest.raises(TypeError):
            InodeTable.from_bytes(value)

    for length in (0, 64, 1023, 1025):
        with pytest.raises(ValueError):
            InodeTable.from_bytes(bytes(length))

    # Two valid individual inodes sharing one block.
    first = Inode(0, True, 64, (7,))
    second = Inode(1, True, 64, (7,))

    corrupted = (
        first.to_bytes()
        + second.to_bytes()
        + bytes(14 * 64)
    )

    with pytest.raises(
        ValueError,
        match="already owned",
    ):
        InodeTable.from_bytes(corrupted)

    # Invalid inode status inside the table.
    corrupted = bytearray(1024)
    corrupted[2 * 64] = 2

    with pytest.raises(ValueError):
        InodeTable.from_bytes(bytes(corrupted))


# ==================================================
# DISK PERSISTENCE
# ==================================================

def test_inode_table_disk_persistence(tmp_path):
    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    disk.write(DATA_OFFSET, b"ESINOS DATA")

    original = path.read_bytes()

    table = InodeTable()

    table.allocate(150, (0, 4, 7))
    table.allocate(90, (1, 2))
    table.allocate()

    table.write_to(disk)

    after = path.read_bytes()

    start = INODE_TABLE_OFFSET
    end = start + INODE_TABLE_SIZE

    assert after[:start] == original[:start]
    assert after[end:] == original[end:]

    assert after[start:end] == table.to_bytes()

    assert len(after) == 10320

    reopened = VirtualDisk.open(path)

    restored = InodeTable.read_from(reopened)

    assert restored.entries == table.entries

    assert restored.total_file_size == 240
    assert restored.total_allocated_space == 320

    assert reopened.read(
        DATA_OFFSET, 11
    ) == b"ESINOS DATA"

    # Persist an inode release.
    restored.release(1)
    restored.write_to(reopened)

    final = InodeTable.read_from(
        VirtualDisk.open(path)
    )

    assert final.get_inode(1).is_free
    assert final.used_count == 2

    assert reopened.read(
        INODE_TABLE_OFFSET + INODE_SIZE,
        INODE_SIZE,
    ) == bytes(64)


def test_invalid_disk_is_not_modified(tmp_path):
    table = InodeTable()

    table.allocate(64, (0,))

    blank = VirtualDisk.create(
        tmp_path / "blank.disk"
    )

    small = VirtualDisk.create(
        tmp_path / "small.disk",
        size=128,
    )

    corrupted = VirtualDisk.create(
        tmp_path / "corrupted.disk"
    )

    corrupted.write(0, b"INVALID!")

    for disk in (blank, small, corrupted):
        original = disk.path.read_bytes()

        with pytest.raises(ValueError):
            InodeTable.read_from(disk)

        with pytest.raises(ValueError):
            table.write_to(disk)

        assert disk.path.read_bytes() == original

    with pytest.raises(TypeError):
        InodeTable.read_from(None)

    with pytest.raises(TypeError):
        table.write_to(None)
