
import pytest

from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.inode_table import InodeTable
from esinos.filesystem.metadata.directory import RootDirectory
from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==============================================
# TEST HELPERS
# ==============================================

def read_bitmap(fs):
    return BlockBitmap.read_from(
        VirtualDisk.open(fs.path)
    )


def read_block(fs, block):
    disk = VirtualDisk.open(fs.path)

    offset = DATA_OFFSET + block * BLOCK_SIZE

    return disk.read(offset, BLOCK_SIZE)


# ==============================================
# BASIC DELETION
# ==============================================

def test_delete_single_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    empty_image = fs.path.read_bytes()

    original = fs.create_file(
        "notes.txt",
        b"Hello ESINOS",
    )

    removed = fs.delete_file("notes.txt")

    assert removed == original
    assert not fs.exists("notes.txt")
    assert fs.file_count == 0
    assert fs.list_files() == ()

    assert read_bitmap(fs).used_count == 0
    assert read_block(fs, 0) == bytes(64)

    # The complete disk must return to its initial state.
    assert fs.path.read_bytes() == empty_image

    with pytest.raises(FileNotFoundError):
        fs.read_file("notes.txt")


def test_delete_empty_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("empty.txt")

    assert original.blocks == ()

    removed = fs.delete_file("empty.txt")

    assert removed == original
    assert removed.size == 0

    assert fs.file_count == 0
    assert read_bitmap(fs).free_count == 128

    disk = VirtualDisk.open(fs.path)

    table = InodeTable.read_from(disk)
    directory = RootDirectory.read_from(disk)

    assert table.get_inode(0) == Inode(0)
    assert directory.get_entry(0) is None

    assert table.free_count == 16
    assert directory.file_count == 0


# ==============================================
# MULTIPLE FILES AND BLOCK ISOLATION
# ==============================================

def test_delete_preserves_other_files(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    first = fs.create_file("first.bin", b"A" * 150)
    second = fs.create_file("second.bin", b"B" * 90)
    third = fs.create_file("third.bin", b"C" * 64)

    removed = fs.delete_file("first.bin")

    assert removed == first

    assert fs.file_count == 2
    assert not fs.exists("first.bin")

    assert fs.get_inode("second.bin") == second
    assert fs.get_inode("third.bin") == third

    assert fs.read_file("second.bin") == b"B" * 90
    assert fs.read_file("third.bin") == b"C" * 64

    assert read_bitmap(fs).allocated_blocks == (
        3, 4, 5
    )

    for block in first.blocks:
        assert read_block(fs, block) == bytes(64)

    assert read_block(fs, 3) == b"B" * 64
    assert read_block(fs, 4) == b"B" * 26 + bytes(38)
    assert read_block(fs, 5) == b"C" * 64


def test_delete_non_contiguous_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.bin", b"A" * 64)
    fs.create_file("target.bin", b"B" * 64)
    other = fs.create_file("other.bin", b"X" * 64)

    # Free block 0, then expand target.bin.
    fs.write_file("first.bin", b"")

    target = fs.write_file(
        "target.bin",
        b"T" * 150,
    )

    assert target.blocks == (1, 0, 3)

    removed = fs.delete_file("target.bin")

    assert removed == target

    for block in (0, 1, 3):
        assert read_block(fs, block) == bytes(64)

    assert read_bitmap(fs).allocated_blocks == (2,)

    assert fs.read_file("first.bin") == b""
    assert fs.read_file("other.bin") == b"X" * 64
    assert fs.get_inode("other.bin") == other


# ==============================================
# RESOURCE REUSE
# ==============================================

def test_reuse_deleted_inode_and_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file(
        "original.bin",
        b"A" * 150,
    )

    other = fs.create_file(
        "other.bin",
        b"B" * 64,
    )

    fs.delete_file("original.bin")

    replacement = fs.create_file(
        "replacement.bin",
        b"C" * 129,
    )

    assert replacement.inode_number == original.inode_number
    assert replacement.blocks == original.blocks

    assert fs.read_file("replacement.bin") == b"C" * 129
    assert fs.read_file("other.bin") == b"B" * 64
    assert fs.get_inode("other.bin") == other

    # Padding must not contain old data.
    assert read_block(fs, 2) == b"C" + bytes(63)

    assert not fs.exists("original.bin")
    assert fs.file_count == 2


# ==============================================
# INVALID DELETION REQUESTS
# ==============================================

def test_delete_missing_file_preserves_disk(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("original.txt", b"Original")

    before = fs.path.read_bytes()

    with pytest.raises(FileNotFoundError):
        fs.delete_file("missing.txt")

    assert fs.path.read_bytes() == before
    assert fs.read_file("original.txt") == b"Original"
    assert fs.file_count == 1


def test_invalid_deletion_names(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"ESINOS")

    before = fs.path.read_bytes()

    invalid_names = (
        "",
        " ",
        ".",
        "..",
        "../notes.txt",
        "folder/file.txt",
        "folder\\file.txt",
        "notes\x00.txt",
        "a" * 49,
        "é" * 25,
    )

    for name in invalid_names:
        with pytest.raises(ValueError):
            fs.delete_file(name)

        assert fs.path.read_bytes() == before

    for name in (None, True, 123, b"notes.txt"):
        with pytest.raises(TypeError):
            fs.delete_file(name)

        assert fs.path.read_bytes() == before

    assert fs.exists("notes.txt")


def test_double_deletion_is_rejected(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"ESINOS")

    fs.delete_file("notes.txt")

    # Reuse the released resources with another file.
    replacement = fs.create_file(
        "replacement.txt",
        b"New content",
    )

    before = fs.path.read_bytes()

    with pytest.raises(FileNotFoundError):
        fs.delete_file("notes.txt")

    assert fs.path.read_bytes() == before

    assert fs.get_inode("replacement.txt") == replacement
    assert fs.read_file("replacement.txt") == b"New content"


# ==============================================
# FULL DISK AND COMPLETE CLEANUP
# ==============================================

def test_delete_from_full_disk_and_recover_capacity(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    initial_image = fs.path.read_bytes()

    for number in range(16):
        fs.create_file(
            f"file{number}.bin",
            bytes([number + 1]) * 512,
        )

    assert read_bitmap(fs).is_full
    assert fs.file_count == 16

    removed = fs.delete_file("file7.bin")

    assert removed.inode_number == 7
    assert removed.blocks == tuple(range(56, 64))

    assert read_bitmap(fs).free_count == 8
    assert fs.file_count == 15

    replacement = fs.create_file(
        "replacement.bin",
        b"Z" * 512,
    )

    assert replacement.inode_number == 7
    assert replacement.blocks == removed.blocks

    assert read_bitmap(fs).is_full
    assert fs.file_count == 16

    # Delete every remaining file.
    for entry in fs.list_files():
        fs.delete_file(entry.name)

    assert fs.file_count == 0
    assert read_bitmap(fs).free_count == 128

    assert fs.path.read_bytes() == initial_image
    assert fs.path.stat().st_size == DISK_SIZE


# ==============================================
# PERSISTENCE AND INSTANCE ISOLATION
# ==============================================

def test_deletion_persistence_and_fresh_state(tmp_path):
    path = tmp_path / "esinos.disk"

    first = FileSystem.create(path)

    original = first.create_file(
        "notes.txt",
        b"A" * 150,
    )

    first.create_file("other.txt", b"Preserved")

    second = FileSystem.open(path)

    snapshot = first.get_inode("notes.txt")

    removed = second.delete_file("notes.txt")

    assert removed == original
    assert snapshot == original

    assert not first.exists("notes.txt")
    assert not second.exists("notes.txt")

    assert first.file_count == 1
    assert second.file_count == 1

    reopened = FileSystem.open(path)

    assert not reopened.exists("notes.txt")
    assert reopened.read_file("other.txt") == b"Preserved"

    disk = VirtualDisk.open(path)

    table = InodeTable.read_from(disk)
    directory = RootDirectory.read_from(disk)

    assert table.get_inode(original.inode_number).is_free
    assert directory.get_entry(original.inode_number) is None

    assert Superblock.read_from(disk) == Superblock()


# ==============================================
# CORRUPTION PROTECTION
# ==============================================

def test_corrupted_disk_rejects_deletion(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"Original")

    disk = VirtualDisk.open(fs.path)

    # Remove a bitmap allocation without freeing its inode.
    disk.write(
        BITMAP_OFFSET,
        bytes(BITMAP_SIZE),
    )

    corrupted = fs.path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Bitmap and inode table",
    ):
        fs.delete_file("notes.txt")

    assert fs.path.read_bytes() == corrupted


# ==============================================
# FAILURE BEFORE COMMIT
# ==============================================

def test_failure_before_commit_preserves_original(
    tmp_path,
    monkeypatch,
):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file(
        "notes.txt",
        b"A" * 150,
    )

    before = fs.path.read_bytes()

    def fail_commit(state, image):
        raise OSError("Simulated failure before disk write.")

    # Inject a failure after preparing all changes
    # in memory, but before writing to disk.
    with monkeypatch.context() as patch:
        patch.setattr(
            fs,
            "_commit_state",
            fail_commit,
        )

        with pytest.raises(
            OSError,
            match="Simulated failure",
        ):
            fs.delete_file("notes.txt")

        assert fs.path.read_bytes() == before

    # The original file must remain readable.
    assert fs.exists("notes.txt")
    assert fs.get_inode("notes.txt") == original
    assert fs.read_file("notes.txt") == b"A" * 150

    # Retry after removing the simulated failure.
    assert fs.delete_file("notes.txt") == original

    assert fs.file_count == 0
    assert read_bitmap(fs).used_count == 0
