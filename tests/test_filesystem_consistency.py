
import pytest

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.directory import DirectoryEntry
from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.analysis.consistency import ConsistencyReport
from esinos.filesystem.analysis.consistency import check_image
from esinos.filesystem.analysis.consistency import check_filesystem

from esinos.filesystem.storage.superblock import DISK_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_ENTRY_SIZE


# ==================================================
# TEST HELPERS
# ==================================================

def corrupt(fs, offset, data):
    """Inject a corruption directly into the disk image."""

    disk = VirtualDisk.open(fs.path)
    disk.write(offset, data)


# ==================================================
# CLEAN FILE SYSTEM
# ==================================================

def test_clean_filesystem(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    assert check_filesystem(fs.path).is_clean

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("empty.txt")
    fs.create_file("binary.bin", bytes(range(256)) * 2)

    fs.write_file("notes.txt", b"B" * 65)
    fs.delete_file("binary.bin")

    before = fs.path.read_bytes()

    report = check_filesystem(fs.path)

    assert isinstance(report, ConsistencyReport)
    assert report.is_clean
    assert report.status == "CLEAN"
    assert report.error_count == 0
    assert report.error_codes == ()
    assert report.issues == ()

    assert check_image(before) == report
    assert fs.path.read_bytes() == before


# ==================================================
# PHYSICAL DISK ERRORS
# ==================================================

def test_missing_and_invalid_disk_images(tmp_path):
    missing = tmp_path / "missing.disk"

    report = check_filesystem(missing)

    assert not report.is_clean
    assert report.status == "UNREADABLE"
    assert report.has_issue("DISK_IO_ERROR")
    assert not missing.exists()

    assert check_filesystem(tmp_path).has_issue(
        "DISK_IO_ERROR"
    )

    invalid = tmp_path / "small.disk"
    invalid.write_bytes(bytes(128))

    report = check_filesystem(invalid)

    assert report.status == "CORRUPTED"
    assert report.has_issue("INVALID_DISK_SIZE")
    assert invalid.read_bytes() == bytes(128)

    for size in (0, 64, DISK_SIZE - 1, DISK_SIZE + 1):
        assert check_image(bytes(size)).has_issue(
            "INVALID_DISK_SIZE"
        )

    for value in (None, "image", bytearray(DISK_SIZE)):
        with pytest.raises(TypeError):
            check_image(value)


# ==================================================
# SUPERBLOCK CORRUPTION
# ==================================================

def test_invalid_superblock(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"ESINOS")

    corrupt(fs, 0, b"INVALID!")

    before = fs.path.read_bytes()

    report = check_filesystem(fs.path)

    assert not report.is_clean

    assert report.error_codes == (
        "INVALID_SUPERBLOCK",
    )

    assert fs.path.read_bytes() == before

    with pytest.raises(ValueError):
        FileSystem.open(fs.path)


# ==================================================
# INODE CORRUPTION
# ==================================================

def test_invalid_inode_record(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 64)

    # Allocation status must be 0 or 1.
    corrupt(fs, INODE_TABLE_OFFSET, b"\x02")

    report = check_filesystem(fs.path)

    assert report.has_issue("INVALID_INODE")

    # Avoid misleading cascading errors.
    assert not report.has_issue("ORPHAN_BLOCK")

    assert not report.has_issue(
        "DANGLING_DIRECTORY_ENTRY"
    )

    assert report.error_count == 1


# ==================================================
# DIRECTORY CORRUPTION
# ==================================================

def test_invalid_directory_records(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"ESINOS")

    original = fs.path.read_bytes()

    corrupt(fs, DIRECTORY_OFFSET, b"\x02")

    report = check_filesystem(fs.path)

    assert report.has_issue("INVALID_DIRECTORY_ENTRY")
    assert not report.has_issue("ORPHAN_INODE")

    # Restore the valid image.
    corrupt(fs, 0, original)

    # Put an entry in the wrong inode slot.
    wrong_entry = DirectoryEntry("notes.txt", 1)

    corrupt(
        fs,
        DIRECTORY_OFFSET,
        wrong_entry.to_bytes(),
    )

    report = check_filesystem(fs.path)

    assert report.has_issue("DIRECTORY_SLOT_MISMATCH")
    assert not report.has_issue("ORPHAN_INODE")


# ==================================================
# SHARED BLOCK DETECTION
# ==================================================

def test_shared_blocks_are_detected(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.bin", b"A" * 64)
    fs.create_file("second.bin", b"B" * 64)

    # Force inode 1 to reference block 0,
    # which is already owned by inode 0.
    corrupted_inode = Inode(
        1, True, 64, (0,)
    )

    corrupt(
        fs,
        INODE_TABLE_OFFSET + INODE_SIZE,
        corrupted_inode.to_bytes(),
    )

    report = check_filesystem(fs.path)

    assert report.has_issue("SHARED_BLOCK")

    # Block 1 is now allocated without an owner.
    assert report.has_issue("ORPHAN_BLOCK")

    assert report.error_count == 2


# ==================================================
# DUPLICATE FILENAMES
# ==================================================

def test_duplicate_filenames_are_detected(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.txt")
    fs.create_file("second.txt")

    duplicate = DirectoryEntry("first.txt", 1)

    corrupt(
        fs,
        DIRECTORY_OFFSET + DIRECTORY_ENTRY_SIZE,
        duplicate.to_bytes(),
    )

    report = check_filesystem(fs.path)

    assert report.has_issue("DUPLICATE_FILENAME")
    assert report.error_count == 1


# ==================================================
# DIRECTORY / INODE RELATIONSHIPS
# ==================================================

def test_orphan_inode_and_dangling_entry(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt")

    # Remove the filename without freeing inode 0.
    corrupt(
        fs,
        DIRECTORY_OFFSET,
        bytes(DIRECTORY_ENTRY_SIZE),
    )

    # Add a filename referencing free inode 5.
    entry = DirectoryEntry("lost.txt", 5)

    corrupt(
        fs,
        DIRECTORY_OFFSET + 5 * DIRECTORY_ENTRY_SIZE,
        entry.to_bytes(),
    )

    report = check_filesystem(fs.path)

    assert report.has_issue("ORPHAN_INODE")

    assert report.has_issue(
        "DANGLING_DIRECTORY_ENTRY"
    )

    assert report.error_count == 2


# ==================================================
# BITMAP CORRUPTION
# ==================================================

def test_bitmap_inconsistencies(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 64)

    # Block 0 becomes free.
    # Block 1 becomes allocated without an owner.
    corrupt(fs, BITMAP_OFFSET, b"\x02")

    report = check_filesystem(fs.path)

    assert report.has_issue("REFERENCED_BLOCK_FREE")
    assert report.has_issue("ORPHAN_BLOCK")

    assert report.error_count == 2

    # Block 0 still belongs to an inode, so it must
    # not be classified as a dirty unowned block.
    assert not report.has_issue("DIRTY_FREE_BLOCK")


# ==================================================
# FREE BLOCK SANITIZATION
# ==================================================

def test_dirty_free_block_detection(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    block = 127

    offset = DATA_OFFSET + block * BLOCK_SIZE

    corrupt(fs, offset, b"Residual data")

    report = check_filesystem(fs.path)

    assert report.has_issue("DIRTY_FREE_BLOCK")
    assert report.error_count == 1

    assert "127" in report.issues[0].message


# ==================================================
# FILE PADDING
# ==================================================

def test_invalid_file_padding(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    inode = fs.create_file("notes.txt", b"Hello")

    assert inode.blocks == (0,)

    # The first unused byte must be zero.
    corrupt(fs, DATA_OFFSET + 5, b"\xff")

    report = check_filesystem(fs.path)

    assert report.has_issue("INVALID_FILE_PADDING")
    assert report.error_count == 1

    # Actual file content remains unchanged.
    assert fs.read_file("notes.txt") == b"Hello"


# ==================================================
# MULTIPLE ERRORS AND READ-ONLY GUARANTEE
# ==================================================

def test_multiple_errors_and_read_only_diagnostics(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("empty.txt")

    # Mark block 2 as free and block 7 as allocated.
    corrupt(fs, BITMAP_OFFSET, b"\x83")

    # Inject data into an unowned free block.
    corrupt(
        fs,
        DATA_OFFSET + 10 * BLOCK_SIZE,
        b"Residual data",
    )

    # Corrupt the padding of the final file block.
    corrupt(
        fs,
        DATA_OFFSET + 2 * BLOCK_SIZE + 22,
        b"\xff",
    )

    before = fs.path.read_bytes()

    first = check_filesystem(fs.path)
    second = check_filesystem(fs.path)

    assert first == second

    assert first.status == "CORRUPTED"

    assert first.error_count == 4

    assert set(first.error_codes) == {
        "REFERENCED_BLOCK_FREE",
        "ORPHAN_BLOCK",
        "DIRTY_FREE_BLOCK",
        "INVALID_FILE_PADDING",
    }

    # The diagnostic tool must never modify the image.
    assert fs.path.read_bytes() == before

    assert check_image(before) == first

    with pytest.raises(ValueError):
        FileSystem.open(fs.path)

    assert fs.path.read_bytes() == before
