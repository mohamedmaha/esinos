
from dataclasses import FrozenInstanceError

import pytest

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.analysis.statistics import FileSystemStatistics

from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE


# ==============================================
# EMPTY FILE SYSTEM
# ==============================================

def test_empty_filesystem_statistics(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    stats = fs.get_statistics()

    assert isinstance(stats, FileSystemStatistics)

    assert stats.disk_size == 10320
    assert stats.metadata_size == 2128
    assert stats.data_capacity == 8192

    assert stats.block_size == 64
    assert stats.total_blocks == 128
    assert stats.total_inodes == 16

    assert stats.file_count == 0
    assert stats.used_inodes == 0
    assert stats.free_inodes == 16

    assert stats.used_blocks == 0
    assert stats.free_blocks == 128

    assert stats.useful_data == 0
    assert stats.allocated_space == 0
    assert stats.free_space == 8192
    assert stats.internal_fragmentation == 0

    assert stats.block_utilization == 0.0
    assert stats.inode_utilization == 0.0
    assert stats.storage_efficiency == 0.0
    assert stats.fragmentation_rate == 0.0
    assert stats.data_utilization == 0.0

    assert not stats.inode_table_full
    assert not stats.data_area_full


# ==============================================
# MIXED FILE SIZES
# ==============================================

def test_mixed_file_statistics(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("program.py", b"B" * 90)
    fs.create_file("empty.txt")

    stats = fs.get_statistics()

    assert stats.file_count == 3
    assert stats.used_inodes == 3
    assert stats.free_inodes == 13

    assert stats.used_blocks == 5
    assert stats.free_blocks == 123

    assert stats.useful_data == 240
    assert stats.allocated_space == 320
    assert stats.free_space == 7872

    assert stats.internal_fragmentation == 80

    assert stats.storage_efficiency == 75.0
    assert stats.fragmentation_rate == 25.0

    assert stats.inode_utilization == 18.75

    assert stats.block_utilization == pytest.approx(
        5 / 128 * 100
    )

    assert stats.data_utilization == pytest.approx(
        240 / 8192 * 100
    )


# ==============================================
# INODE EXHAUSTION
# ==============================================

def test_full_inode_table_with_empty_files(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    for index in range(16):
        fs.create_file(f"empty{index}.txt")

    stats = fs.get_statistics()

    assert stats.file_count == 16

    assert stats.inode_table_full
    assert not stats.data_area_full

    assert stats.free_inodes == 0
    assert stats.inode_utilization == 100.0

    assert stats.used_blocks == 0
    assert stats.free_blocks == 128
    assert stats.free_space == 8192

    assert stats.storage_efficiency == 0.0

    assert fs.get_block_bitmap() == (False,) * 128
    assert fs.get_block_owners() == (None,) * 128


# ==============================================
# FULL DATA AREA
# ==============================================

def test_full_disk_statistics(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    for index in range(16):
        fs.create_file(
            f"file{index}.bin",
            bytes([index]) * 512,
        )

    stats = fs.get_statistics()

    assert stats.file_count == 16

    assert stats.inode_table_full
    assert stats.data_area_full

    assert stats.used_blocks == 128
    assert stats.free_blocks == 0
    assert stats.free_inodes == 0

    assert stats.useful_data == 8192
    assert stats.allocated_space == 8192
    assert stats.free_space == 0

    assert stats.internal_fragmentation == 0

    assert stats.storage_efficiency == 100.0
    assert stats.fragmentation_rate == 0.0
    assert stats.block_utilization == 100.0
    assert stats.inode_utilization == 100.0
    assert stats.data_utilization == 100.0

    assert fs.get_block_bitmap() == (True,) * 128

    expected_owners = tuple(
        block // 8
        for block in range(128)
    )

    assert fs.get_block_owners() == expected_owners


# ==============================================
# CRUD STATISTICS TRANSITIONS
# ==============================================

def test_statistics_follow_crud_operations(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    initial = fs.get_statistics()

    fs.create_file("notes.txt", b"A" * 150)

    created = fs.get_statistics()

    assert created.file_count == 1
    assert created.useful_data == 150
    assert created.used_blocks == 3
    assert created.internal_fragmentation == 42

    fs.write_file("notes.txt", b"B" * 250)

    expanded = fs.get_statistics()

    assert expanded.file_count == 1
    assert expanded.useful_data == 250
    assert expanded.used_blocks == 4
    assert expanded.internal_fragmentation == 6

    fs.write_file("notes.txt", b"C" * 20)

    shrunk = fs.get_statistics()

    assert shrunk.file_count == 1
    assert shrunk.used_blocks == 1
    assert shrunk.internal_fragmentation == 44

    fs.write_file("notes.txt", b"")

    empty = fs.get_statistics()

    assert empty.file_count == 1
    assert empty.used_blocks == 0
    assert empty.free_inodes == 15

    fs.delete_file("notes.txt")

    assert fs.get_statistics() == initial


# ==============================================
# IMMUTABLE SNAPSHOTS
# ==============================================

def test_statistics_snapshot_immutability(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 150)

    snapshot = fs.get_statistics()

    with pytest.raises(FrozenInstanceError):
        snapshot.file_count = 10

    with pytest.raises(FrozenInstanceError):
        snapshot.used_blocks = 100

    fs.write_file("notes.txt", b"B" * 64)

    updated = fs.get_statistics()

    assert snapshot.useful_data == 150
    assert snapshot.used_blocks == 3

    assert updated.useful_data == 64
    assert updated.used_blocks == 1

    assert updated is not snapshot


# ==============================================
# INODE TABLE INSPECTION
# ==============================================

def test_inode_table_snapshot(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    first = fs.create_file("notes.txt", b"A" * 150)
    second = fs.create_file("program.py", b"B" * 90)

    entries = fs.get_inode_table()

    assert isinstance(entries, tuple)
    assert len(entries) == 16

    assert entries[0] == first
    assert entries[1] == second

    for number in range(2, 16):
        assert entries[number] == Inode(number)

    with pytest.raises(TypeError):
        entries[0] = Inode(0)

    fs.delete_file("notes.txt")

    assert entries[0] == first
    assert fs.get_inode_table()[0].is_free

    assert fs.get_inode_table()[1] == second


# ==============================================
# BLOCK OWNERSHIP
# ==============================================

def test_non_contiguous_block_ownership(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.txt", b"A" * 64)
    fs.create_file("target.txt", b"B" * 64)
    fs.create_file("other.txt", b"X" * 64)

    fs.write_file("first.txt", b"")

    target = fs.write_file(
        "target.txt",
        b"T" * 150,
    )

    assert target.blocks == (1, 0, 3)

    owners = fs.get_block_owners()

    assert len(owners) == 128

    assert owners[:4] == (1, 1, 2, 1)
    assert owners[4:] == (None,) * 124

    fs.delete_file("target.txt")

    new_owners = fs.get_block_owners()

    assert new_owners[:4] == (
        None, None, 2, None
    )

    # Previous snapshot remains unchanged.
    assert owners[:4] == (1, 1, 2, 1)

    assert fs.read_file("other.txt") == b"X" * 64


# ==============================================
# BITMAP CONSISTENCY
# ==============================================

def test_bitmap_matches_block_owners(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.txt", b"A" * 150)
    fs.create_file("second.txt", b"B" * 90)
    fs.create_file("third.txt")

    fs.write_file("first.txt", b"C" * 64)

    bitmap = fs.get_block_bitmap()
    owners = fs.get_block_owners()

    assert len(bitmap) == 128
    assert isinstance(bitmap, tuple)

    assert all(type(value) is bool for value in bitmap)

    assert bitmap[:5] == (
        True, False, False, True, True
    )

    assert owners[:5] == (
        0, None, None, 1, 1
    )

    for block in range(128):
        assert bitmap[block] == (
            owners[block] is not None
        )

    assert sum(bitmap) == fs.get_statistics().used_blocks


# ==============================================
# STATISTICS VALIDATION
# ==============================================

def test_invalid_statistics_are_rejected():
    invalid_values = (
        (-1, 0, 0),
        (17, 0, 0),
        (1, -1, 0),
        (16, 129, 0),
        (0, 1, 1),
        (1, 9, 512),
        (1, 1, -1),
        (1, 1, 65),
        (1, 1, 0),
        (1, 2, 64),
        (0, 0, 1),
    )

    for file_count, used_blocks, useful_data in invalid_values:
        with pytest.raises(ValueError):
            FileSystemStatistics(
                file_count,
                used_blocks,
                useful_data,
            )

    invalid_types = (
        (True, 0, 0),
        (1, False, 0),
        (1, 1, True),
        (1.5, 0, 0),
        (1, "1", 10),
        (1, 1, None),
    )

    for values in invalid_types:
        with pytest.raises(TypeError):
            FileSystemStatistics(*values)

    # Valid boundary cases.
    assert FileSystemStatistics(1, 1, 1).internal_fragmentation == 63
    assert FileSystemStatistics(1, 2, 65).internal_fragmentation == 63


# ==============================================
# PERSISTENCE AND READ-ONLY INSPECTION
# ==============================================

def test_statistics_persistence_and_read_only_access(tmp_path):
    path = tmp_path / "esinos.disk"

    first = FileSystem.create(path)

    first.create_file("notes.txt", b"A" * 150)

    second = FileSystem.open(path)

    second.create_file("program.py", b"B" * 90)

    before = path.read_bytes()

    expected = FileSystemStatistics(
        file_count=2,
        used_blocks=5,
        useful_data=240,
    )

    assert first.get_statistics() == expected
    assert second.get_statistics() == expected

    reopened = FileSystem.open(path)

    assert reopened.get_statistics() == expected

    assert reopened.get_inode_table() == first.get_inode_table()

    assert reopened.get_block_bitmap() == first.get_block_bitmap()

    assert reopened.get_block_owners() == first.get_block_owners()

    # Inspection methods must never modify the disk.
    assert path.read_bytes() == before


# ==============================================
# CORRUPTION PROTECTION
# ==============================================

def test_corruption_rejects_all_inspection_operations(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 150)

    disk = VirtualDisk.open(fs.path)

    disk.write(
        BITMAP_OFFSET,
        bytes(BITMAP_SIZE),
    )

    corrupted = fs.path.read_bytes()

    operations = (
        fs.get_statistics,
        fs.get_inode_table,
        fs.get_block_bitmap,
        fs.get_block_owners,
    )

    for operation in operations:
        with pytest.raises(
            ValueError,
            match="Bitmap and inode table",
        ):
            operation()

        assert fs.path.read_bytes() == corrupted
