
import pytest

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.bitmap import BlockBitmap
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


# ==================================================
# BASIC FILE CREATION
# ==================================================

def test_create_empty_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    inode = fs.create_file("empty.txt")

    assert inode == Inode(0, True, 0, ())

    assert fs.file_count == 1
    assert fs.exists("empty.txt")
    assert fs.read_file("empty.txt") == b""

    disk = VirtualDisk.open(fs.path)

    bitmap = BlockBitmap.read_from(disk)

    assert bitmap.used_count == 0
    assert bitmap.free_count == 128

    assert FileSystem.open(fs.path).get_inode(
        "empty.txt"
    ) == inode


def test_create_single_block_binary_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    content = b"\x00\xffHello ESINOS\x00"

    inode = fs.create_file(
        "binary.dat",
        content,
    )

    assert inode.inode_number == 0
    assert inode.size == len(content)
    assert inode.blocks == (0,)

    assert fs.read_file("binary.dat") == content

    image = fs.path.read_bytes()

    expected_block = content.ljust(64, b"\x00")

    assert image[
        DATA_OFFSET:DATA_OFFSET + 64
    ] == expected_block

    assert len(image) == DISK_SIZE


def test_create_multiple_block_file(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    content = (
        b"A" * 64
        + b"B" * 64
        + b"C" * 22
    )

    inode = fs.create_file(
        "notes.txt",
        content,
    )

    assert inode.size == 150
    assert inode.blocks == (0, 1, 2)

    assert inode.block_count == 3
    assert inode.allocated_space == 192
    assert inode.internal_fragmentation == 42

    assert fs.read_file("notes.txt") == content

    disk = VirtualDisk.open(fs.path)

    assert disk.read(
        DATA_OFFSET, 64
    ) == b"A" * 64

    assert disk.read(
        DATA_OFFSET + 64, 64
    ) == b"B" * 64

    assert disk.read(
        DATA_OFFSET + 128, 64
    ) == b"C" * 22 + bytes(42)


# ==================================================
# FILE SIZE BOUNDARIES
# ==================================================

def test_file_size_boundaries(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    sizes = [
        0, 1, 63, 64, 65,
        127, 128, 129, 511, 512,
    ]

    for number, size in enumerate(sizes):
        name = f"file{number}.bin"

        content = bytes(
            index % 256
            for index in range(size)
        )

        inode = fs.create_file(name, content)

        expected_count = (size + 63) // 64

        assert inode.inode_number == number
        assert inode.size == size
        assert inode.block_count == expected_count

        assert inode.internal_fragmentation == (
            expected_count * 64 - size
        )

        assert fs.read_file(name) == content

    assert fs.file_count == len(sizes)


# ==================================================
# ISOLATION AND PERSISTENCE
# ==================================================

def test_multiple_files_remain_independent(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    first = fs.create_file(
        "first.txt",
        b"A" * 150,
    )

    second = fs.create_file(
        "second.txt",
        b"B" * 90,
    )

    third = fs.create_file(
        "résumé.txt",
        "Bonjour ESINOS".encode("utf-8"),
    )

    assert first.blocks == (0, 1, 2)
    assert second.blocks == (3, 4)
    assert third.blocks == (5,)

    assert fs.file_count == 3

    assert fs.read_file("first.txt") == b"A" * 150
    assert fs.read_file("second.txt") == b"B" * 90

    reopened = FileSystem.open(fs.path)

    assert reopened.read_file("résumé.txt") == (
        b"Bonjour ESINOS"
    )

    assert reopened.get_inode("first.txt") == first
    assert reopened.get_inode("second.txt") == second

    assert tuple(
        entry.name for entry in reopened.list_files()
    ) == (
        "first.txt",
        "second.txt",
        "résumé.txt",
    )


# ==================================================
# INVALID OPERATIONS
# ==================================================

def test_duplicate_file_does_not_modify_disk(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("notes.txt", b"Original")

    original = fs.path.read_bytes()

    with pytest.raises(FileExistsError):
        fs.create_file("notes.txt", b"Replacement")

    assert fs.path.read_bytes() == original

    assert fs.read_file("notes.txt") == b"Original"
    assert fs.file_count == 1

    # Filenames are case-sensitive.
    fs.create_file("Notes.txt", b"Another file")

    assert fs.file_count == 2


def test_invalid_filenames_preserve_disk(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    original = fs.path.read_bytes()

    invalid_names = [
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
    ]

    for name in invalid_names:
        with pytest.raises(ValueError):
            fs.create_file(name, b"ESINOS")

        assert fs.path.read_bytes() == original

    for name in (None, True, 123, b"file.txt"):
        with pytest.raises(TypeError):
            fs.create_file(name, b"ESINOS")

        assert fs.path.read_bytes() == original

    assert fs.file_count == 0


def test_invalid_content_preserves_existing_files(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("original.txt", b"Original content")

    original = fs.path.read_bytes()

    for content in (
        None,
        "text",
        True,
        123,
        bytearray(b"ABC"),
        [65, 66, 67],
    ):
        with pytest.raises(TypeError):
            fs.create_file("invalid.txt", content)

        assert fs.path.read_bytes() == original

    for size in (513, 1024, 8192):
        with pytest.raises(ValueError):
            fs.create_file(
                "oversized.bin",
                bytes(size),
            )

        assert fs.path.read_bytes() == original

    assert fs.file_count == 1

    assert fs.read_file("original.txt") == (
        b"Original content"
    )


# ==================================================
# RESOURCE EXHAUSTION
# ==================================================

def test_inode_exhaustion_with_free_data_blocks(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    # Empty files consume inodes but no data blocks.
    for number in range(16):
        inode = fs.create_file(
            f"empty{number}.txt"
        )

        assert inode.inode_number == number
        assert inode.blocks == ()

    disk = VirtualDisk.open(fs.path)

    bitmap = BlockBitmap.read_from(disk)

    assert bitmap.free_count == 128
    assert fs.file_count == 16

    original = fs.path.read_bytes()

    with pytest.raises(
        ValueError,
        match="No free inode",
    ):
        fs.create_file("extra.txt", b"ESINOS")

    assert fs.path.read_bytes() == original


def test_full_data_capacity(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    for number in range(16):
        content = bytes([number]) * 512

        inode = fs.create_file(
            f"file{number}.bin",
            content,
        )

        assert inode.blocks == tuple(
            range(number * 8, number * 8 + 8)
        )

    disk = VirtualDisk.open(fs.path)

    bitmap = BlockBitmap.read_from(disk)

    assert bitmap.is_full
    assert bitmap.used_count == 128
    assert bitmap.free_count == 0

    assert fs.file_count == 16

    assert bitmap.to_bytes() == b"\xff" * 16

    assert len(fs.path.read_bytes()) == 10320

    for number in range(16):
        assert fs.read_file(
            f"file{number}.bin"
        ) == bytes([number]) * 512

    original = fs.path.read_bytes()

    with pytest.raises(ValueError):
        fs.create_file("extra.bin", b"A")

    assert fs.path.read_bytes() == original


# ==================================================
# NON-CONTIGUOUS ALLOCATION
# ==================================================

def test_create_file_on_fragmented_disk(tmp_path):
    path = tmp_path / "fragmented.disk"

    # Prepare an existing non-contiguous file
    # independently of FileSystem.create_file().
    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    table = InodeTable()
    directory = RootDirectory()

    existing_content = b"X" * 192

    inode = table.allocate(
        192,
        (1, 3, 5),
    )

    directory.add(
        "existing.bin",
        inode.inode_number,
    )

    bitmap_value = (
        (1 << 1)
        | (1 << 3)
        | (1 << 5)
    )

    bitmap = BlockBitmap.from_bytes(
        bitmap_value.to_bytes(16, "little")
    )

    for block in (1, 3, 5):
        disk.write(
            DATA_OFFSET + block * BLOCK_SIZE,
            b"X" * 64,
        )

    bitmap.write_to(disk)
    table.write_to(disk)
    directory.write_to(disk)

    fs = FileSystem.open(path)

    content = (
        b"A" * 64
        + b"B" * 64
        + b"C" * 22
    )

    new_inode = fs.create_file(
        "new.bin",
        content,
    )

    # The first available blocks are non-contiguous.
    assert new_inode.inode_number == 1
    assert new_inode.blocks == (0, 2, 4)

    assert fs.read_file("new.bin") == content

    assert fs.read_file("existing.bin") == (
        existing_content
    )

    restored_bitmap = BlockBitmap.read_from(disk)

    assert restored_bitmap.allocated_blocks == (
        0, 1, 2, 3, 4, 5
    )

    assert fs.file_count == 2


# ==================================================
# FRESH STATE AND CORRUPTION PROTECTION
# ==================================================

def test_fresh_state_and_corruption_protection(tmp_path):
    path = tmp_path / "esinos.disk"

    first = FileSystem.create(path)
    second = FileSystem.open(path)

    first.create_file("first.txt", b"A" * 64)

    # Sequential operations through another instance
    # must use the latest disk state.
    second.create_file("second.txt", b"B" * 64)

    assert first.file_count == 2
    assert second.file_count == 2

    assert first.read_file("second.txt") == b"B" * 64

    assert first.get_inode("first.txt").blocks == (0,)
    assert second.get_inode("second.txt").blocks == (1,)

    disk = VirtualDisk.open(path)

    # Corrupt allocation metadata.
    disk.write(
        BITMAP_OFFSET,
        bytes(BITMAP_SIZE),
    )

    corrupted = path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Bitmap and inode table",
    ):
        first.create_file("third.txt", b"C")

    assert path.read_bytes() == corrupted
