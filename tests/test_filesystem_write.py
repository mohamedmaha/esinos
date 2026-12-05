
import pytest

from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==================================================
# TEST HELPERS
# ==================================================

def read_block(fs, block):
    """Read a physical data block directly."""

    disk = VirtualDisk.open(fs.path)

    offset = DATA_OFFSET + block * BLOCK_SIZE

    return disk.read(offset, BLOCK_SIZE)


def read_bitmap(fs):
    return BlockBitmap.read_from(
        VirtualDisk.open(fs.path)
    )


# ==================================================
# SAME-SIZE UPDATE
# ==================================================

def test_write_same_size_preserves_inode_and_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("notes.txt", b"A" * 128)

    before = fs.path.read_bytes()

    updated = fs.write_file("notes.txt", b"B" * 128)

    assert updated == original

    assert updated.inode_number == 0
    assert updated.blocks == (0, 1)

    assert fs.read_file("notes.txt") == b"B" * 128
    assert fs.file_count == 1

    # Metadata must remain identical.
    after = fs.path.read_bytes()

    assert before[:DATA_OFFSET] == after[:DATA_OFFSET]

    assert read_block(fs, 0) == b"B" * 64
    assert read_block(fs, 1) == b"B" * 64

    assert read_bitmap(fs).used_count == 2


# ==================================================
# FILE EXPANSION
# ==================================================

def test_file_expansion_preserves_existing_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("notes.txt", b"A" * 64)

    other = fs.create_file("other.txt", b"X" * 64)

    content = b"B" * 64 + b"C" * 64 + b"D" * 22

    updated = fs.write_file("notes.txt", content)

    assert updated.inode_number == original.inode_number

    assert updated.size == 150
    assert updated.blocks == (0, 2, 3)

    assert updated.internal_fragmentation == 42

    assert fs.read_file("notes.txt") == content
    assert fs.read_file("other.txt") == b"X" * 64

    assert fs.get_inode("other.txt") == other

    assert read_bitmap(fs).allocated_blocks == (
        0, 1, 2, 3
    )

    assert read_block(fs, 3) == b"D" * 22 + bytes(42)


def test_expansion_preserves_non_sorted_pointer_order(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.txt", b"A" * 64)

    original = fs.create_file("target.txt", b"B" * 64)

    fs.create_file("other.txt", b"X" * 64)

    # Free physical block 0 without deleting its inode.
    fs.write_file("first.txt", b"")

    content = (
        b"C" * 64
        + b"D" * 64
        + b"E" * 22
    )

    updated = fs.write_file("target.txt", content)

    assert updated.inode_number == original.inode_number

    # Original block 1 must remain first.
    assert updated.blocks == (1, 0, 3)

    assert read_block(fs, 1) == b"C" * 64
    assert read_block(fs, 0) == b"D" * 64
    assert read_block(fs, 3) == b"E" * 22 + bytes(42)

    assert fs.read_file("target.txt") == content
    assert fs.read_file("first.txt") == b""
    assert fs.read_file("other.txt") == b"X" * 64


# ==================================================
# FILE SHRINKING
# ==================================================

def test_file_shrinking_releases_and_clears_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("large.bin", b"A" * 150)

    other = fs.create_file("other.bin", b"X" * 64)

    updated = fs.write_file("large.bin", b"B" * 20)

    assert updated.inode_number == original.inode_number

    assert updated.size == 20
    assert updated.blocks == (0,)
    assert updated.internal_fragmentation == 44

    assert fs.read_file("large.bin") == b"B" * 20

    assert read_block(fs, 0) == b"B" * 20 + bytes(44)

    # Released blocks must contain only zeros.
    assert read_block(fs, 1) == bytes(64)
    assert read_block(fs, 2) == bytes(64)

    bitmap = read_bitmap(fs)

    assert bitmap.allocated_blocks == (0, 3)

    assert not bitmap.is_allocated(1)
    assert not bitmap.is_allocated(2)

    assert fs.get_inode("other.bin") == other
    assert fs.read_file("other.bin") == b"X" * 64

    # Released blocks must be reusable.
    new_inode = fs.create_file("new.bin", b"C" * 128)

    assert new_inode.blocks == (1, 2)


def test_shrinking_within_same_block_clears_padding(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("notes.txt", b"A" * 60)

    updated = fs.write_file("notes.txt", b"Hello")

    assert updated.inode_number == original.inode_number
    assert updated.blocks == original.blocks

    assert updated.size == 5

    assert read_bitmap(fs).used_count == 1

    assert fs.read_file("notes.txt") == b"Hello"

    assert read_block(fs, 0) == (
        b"Hello" + bytes(59)
    )


# ==================================================
# EMPTY FILE TRANSITIONS
# ==================================================

def test_write_to_empty_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("empty.txt")

    assert original.blocks == ()

    updated = fs.write_file("empty.txt", b"A" * 65)

    assert updated.inode_number == original.inode_number

    assert updated.size == 65
    assert updated.blocks == (0, 1)

    assert fs.read_file("empty.txt") == b"A" * 65

    assert read_bitmap(fs).used_count == 2

    assert fs.file_count == 1


def test_truncate_file_to_empty_and_reuse_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("notes.txt", b"A" * 512)

    updated = fs.write_file("notes.txt", b"")

    assert updated == Inode(
        original.inode_number,
        True,
        0,
        (),
    )

    assert fs.exists("notes.txt")
    assert fs.file_count == 1
    assert fs.read_file("notes.txt") == b""

    assert read_bitmap(fs).used_count == 0

    for block in original.blocks:
        assert read_block(fs, block) == bytes(64)

    snapshot = fs.path.read_bytes()

    # Repeated empty writes must be deterministic.
    assert fs.write_file("notes.txt", b"") == updated

    assert fs.path.read_bytes() == snapshot

    replacement = fs.create_file("new.bin", b"B" * 512)

    assert replacement.blocks == original.blocks

    assert replacement.inode_number != original.inode_number


# ==================================================
# BOUNDARY CONDITIONS
# ==================================================

def test_repeated_resize_across_block_boundaries(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.create_file("resize.bin")

    sizes = [
        1, 63, 64, 65,
        127, 128, 129,
        511, 512, 255,
        64, 1, 0, 512,
    ]

    for size in sizes:
        content = bytes(
            (index * 13) % 256
            for index in range(size)
        )

        updated = fs.write_file("resize.bin", content)

        expected_count = (size + 63) // 64

        assert updated.inode_number == original.inode_number

        assert updated.size == size
        assert updated.block_count == expected_count

        assert fs.read_file("resize.bin") == content

        assert read_bitmap(fs).used_count == expected_count

        assert updated.internal_fragmentation == (
            expected_count * 64 - size
        )

        assert fs.file_count == 1

        assert fs.path.stat().st_size == DISK_SIZE

        reopened = FileSystem.open(fs.path)

        assert reopened.read_file("resize.bin") == content


def test_write_on_full_disk(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    for number in range(16):
        fs.create_file(
            f"file{number}.bin",
            bytes([number]) * 512,
        )

    assert read_bitmap(fs).is_full

    original = fs.get_inode("file0.bin")

    # Same-size replacement requires no free blocks.
    updated = fs.write_file("file0.bin", b"Z" * 512)

    assert updated == original
    assert read_bitmap(fs).is_full

    assert fs.read_file("file0.bin") == b"Z" * 512

    # Shrink and expand again.
    fs.write_file("file0.bin", b"Z" * 64)

    assert read_bitmap(fs).free_count == 7

    updated = fs.write_file("file0.bin", b"Y" * 512)

    assert updated.blocks == original.blocks

    assert read_bitmap(fs).is_full

    assert fs.file_count == 16

    assert fs.read_file("file0.bin") == b"Y" * 512

    for number in range(1, 16):
        assert fs.read_file(
            f"file{number}.bin"
        ) == bytes([number]) * 512


# ==================================================
# ERROR HANDLING
# ==================================================

def test_invalid_write_requests_preserve_disk(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"Original")

    original = fs.path.read_bytes()

    with pytest.raises(FileNotFoundError):
        fs.write_file("missing.txt", b"Content")

    for name in ("", "..", "../notes.txt", "a" * 49):
        with pytest.raises(ValueError):
            fs.write_file(name, b"Content")

        assert fs.path.read_bytes() == original

    for name in (None, True, 123, b"notes.txt"):
        with pytest.raises(TypeError):
            fs.write_file(name, b"Content")

        assert fs.path.read_bytes() == original

    for content in (None, True, "text", 123, bytearray(b"A")):
        with pytest.raises(TypeError):
            fs.write_file("notes.txt", content)

        assert fs.path.read_bytes() == original

    for size in (513, 1024, 8192):
        with pytest.raises(ValueError):
            fs.write_file("notes.txt", bytes(size))

        assert fs.path.read_bytes() == original

    assert fs.read_file("notes.txt") == b"Original"
    assert fs.file_count == 1


# ==================================================
# PERSISTENCE AND ISOLATION
# ==================================================

def test_write_persistence_and_directory_stability(tmp_path):
    path = tmp_path / "esinos.disk"

    first = FileSystem.create(path)

    original = first.create_file("notes.txt", b"A" * 64)

    second = FileSystem.open(path)

    directory_before = path.read_bytes()[
        DIRECTORY_OFFSET:
        DIRECTORY_OFFSET + DIRECTORY_SIZE
    ]

    snapshot = first.get_inode("notes.txt")

    content = bytes(range(256)) * 2

    updated = second.write_file("notes.txt", content)

    assert first.read_file("notes.txt") == content
    assert second.read_file("notes.txt") == content

    assert updated.inode_number == original.inode_number

    assert snapshot == original
    assert snapshot.size == 64
    assert snapshot.blocks == (0,)

    directory_after = path.read_bytes()[
        DIRECTORY_OFFSET:
        DIRECTORY_OFFSET + DIRECTORY_SIZE
    ]

    assert directory_before == directory_after

    reopened = FileSystem.open(path)

    assert reopened.get_inode("notes.txt") == updated
    assert reopened.read_file("notes.txt") == content


def test_corrupted_disk_rejects_write_without_modification(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"Original")

    disk = VirtualDisk.open(fs.path)

    # Simulate inconsistent allocation metadata.
    disk.write(
        BITMAP_OFFSET,
        bytes(BITMAP_SIZE),
    )

    corrupted = fs.path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Bitmap and inode table",
    ):
        fs.write_file("notes.txt", b"Replacement")

    assert fs.path.read_bytes() == corrupted
