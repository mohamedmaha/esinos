
import pytest

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.inode_table import InodeTable
from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.metadata.directory import DirectoryEntry
from esinos.filesystem.metadata.directory import RootDirectory

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==================================================
# TEST FIXTURE HELPER
# ==================================================

def seed_files(path, files):
    """Construct a disk using the validated low-level
    components, independently of FileSystem.read_file().
    """

    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    table = InodeTable()
    directory = RootDirectory()

    used_blocks = set()

    for name, content, blocks in files:

        inode = table.allocate(
            len(content),
            blocks,
        )

        directory.add(
            name,
            inode.inode_number,
        )

        used_blocks.update(blocks)

        for index, block in enumerate(blocks):

            start = index * BLOCK_SIZE

            chunk = content[
                start:start + BLOCK_SIZE
            ]

            offset = DATA_OFFSET + block * BLOCK_SIZE

            disk.write(
                offset,
                chunk.ljust(BLOCK_SIZE, b"\x00"),
            )

    # Independent bitmap encoding.
    bitmap_value = sum(
        2 ** block
        for block in used_blocks
    )

    bitmap = BlockBitmap.from_bytes(
        bitmap_value.to_bytes(16, "little")
    )

    bitmap.write_to(disk)
    table.write_to(disk)
    directory.write_to(disk)

    return disk


# ==================================================
# INITIALIZATION
# ==================================================

def test_create_empty_filesystem(tmp_path):

    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    assert fs.path == path
    assert fs.superblock == Superblock()

    assert fs.file_count == 0
    assert fs.list_files() == ()

    assert path.stat().st_size == 10320

    expected = (
        Superblock().to_bytes()
        + bytes(DISK_SIZE - 64)
    )

    assert path.read_bytes() == expected

    reopened = FileSystem.open(path)

    assert reopened.file_count == 0
    assert reopened.list_files() == ()


def test_existing_filesystem_is_not_overwritten(tmp_path):

    path = tmp_path / "esinos.disk"

    seed_files(
        path,
        [
            ("notes.txt", b"ESINOS", (7,))
        ],
    )

    original = path.read_bytes()

    with pytest.raises(FileExistsError):
        FileSystem.create(path)

    assert path.read_bytes() == original

    assert FileSystem.open(path).read_file(
        "notes.txt"
    ) == b"ESINOS"


def test_open_missing_and_invalid_size(tmp_path):

    missing = tmp_path / "missing.disk"

    with pytest.raises(FileNotFoundError):
        FileSystem.open(missing)

    assert not missing.exists()

    small = tmp_path / "small.disk"

    small.write_bytes(bytes(128))

    original = small.read_bytes()

    with pytest.raises(ValueError):
        FileSystem.open(small)

    assert small.read_bytes() == original

    with pytest.raises(TypeError):
        FileSystem(None)


def test_unformatted_and_invalid_headers(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "blank.disk"
    )

    original = disk.path.read_bytes()

    with pytest.raises(ValueError):
        FileSystem.open(disk.path)

    assert disk.path.read_bytes() == original

    disk.write(0, b"INVALID!")

    original = disk.path.read_bytes()

    with pytest.raises(ValueError):
        FileSystem.open(disk.path)

    assert disk.path.read_bytes() == original


# ==================================================
# FILE LOOKUP AND READING
# ==================================================

def test_empty_filesystem_lookup(tmp_path):

    fs = FileSystem.create(
        tmp_path / "empty.disk"
    )

    original = fs.path.read_bytes()

    assert not fs.exists("missing.txt")

    with pytest.raises(FileNotFoundError):
        fs.get_inode("missing.txt")

    with pytest.raises(FileNotFoundError):
        fs.read_file("missing.txt")

    assert fs.list_files() == ()
    assert fs.file_count == 0

    assert fs.path.read_bytes() == original


def test_read_non_contiguous_binary_file(tmp_path):

    path = tmp_path / "esinos.disk"

    content = (
        b"A" * 64
        + b"B" * 64
        + bytes(range(22))
    )

    assert len(content) == 150

    seed_files(
        path,
        [
            ("binary.dat", content, (7, 2, 4))
        ],
    )

    original = path.read_bytes()

    fs = FileSystem.open(path)

    inode = fs.get_inode("binary.dat")

    assert inode == Inode(
        0, True, 150, (7, 2, 4)
    )

    assert fs.read_file("binary.dat") == content

    assert len(fs.read_file("binary.dat")) == 150

    assert fs.exists("binary.dat")

    assert FileSystem.open(path).read_file(
        "binary.dat"
    ) == content

    # Reading must not modify the image.
    assert path.read_bytes() == original


def test_read_empty_file(tmp_path):

    path = tmp_path / "esinos.disk"

    seed_files(
        path,
        [
            ("empty.txt", b"", ())
        ],
    )

    fs = FileSystem.open(path)

    assert fs.file_count == 1

    assert fs.exists("empty.txt")

    assert fs.read_file("empty.txt") == b""

    inode = fs.get_inode("empty.txt")

    assert inode.allocated
    assert inode.size == 0
    assert inode.blocks == ()


def test_multiple_files_and_maximum_file_size(tmp_path):

    path = tmp_path / "esinos.disk"

    maximum_content = bytes(range(256)) * 2

    seed_files(
        path,
        [
            ("notes.txt", b"Hello ESINOS", (0,)),
            (
                "maximum.bin",
                maximum_content,
                (7, 4, 9, 3, 1, 127, 8, 2),
            ),
            ("résumé.txt", b"", ()),
        ],
    )

    fs = FileSystem.open(path)

    assert fs.file_count == 3

    assert fs.list_files() == (
        DirectoryEntry("notes.txt", 0),
        DirectoryEntry("maximum.bin", 1),
        DirectoryEntry("résumé.txt", 2),
    )

    assert fs.read_file("notes.txt") == b"Hello ESINOS"

    assert fs.read_file("maximum.bin") == maximum_content

    assert fs.read_file("résumé.txt") == b""

    assert fs.get_inode("maximum.bin").size == 512

    assert fs.get_inode("maximum.bin").block_count == 8

    assert not fs.exists("Notes.txt")


def test_invalid_filename_operations(tmp_path):

    fs = FileSystem.create(
        tmp_path / "esinos.disk"
    )

    original = fs.path.read_bytes()

    operations = (
        fs.exists,
        fs.get_inode,
        fs.read_file,
    )

    for operation in operations:

        for name in (
            "",
            "..",
            "../notes.txt",
            "folder/file.txt",
            "a" * 49,
            "\x00",
        ):

            with pytest.raises(ValueError):
                operation(name)

        for name in (None, True, 123, b"file.txt"):

            with pytest.raises(TypeError):
                operation(name)

    assert fs.path.read_bytes() == original


# ==================================================
# CROSS-METADATA CONSISTENCY
# ==================================================

def test_directory_inode_inconsistency(tmp_path):

    # Case 1: Directory points to a free inode.
    fs = FileSystem.create(
        tmp_path / "invalid_directory.disk"
    )

    disk = VirtualDisk.open(fs.path)

    directory = RootDirectory()
    directory.add("orphan.txt", 0)
    directory.write_to(disk)

    original = fs.path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Directory and inode table",
    ):
        FileSystem.open(fs.path)

    assert fs.path.read_bytes() == original

    # Case 2: Allocated inode has no filename.
    fs = FileSystem.create(
        tmp_path / "invalid_inode.disk"
    )

    disk = VirtualDisk.open(fs.path)

    table = InodeTable()
    table.allocate()
    table.write_to(disk)

    original = fs.path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Directory and inode table",
    ):
        FileSystem.open(fs.path)

    assert fs.path.read_bytes() == original


def test_bitmap_inode_inconsistency(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = seed_files(
        path,
        [
            ("notes.txt", b"ESINOS", (7,))
        ],
    )

    # Missing allocation for an owned block.
    bitmap = BlockBitmap()
    bitmap.write_to(disk)

    original = path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Bitmap and inode table",
    ):
        FileSystem.open(path)

    assert path.read_bytes() == original

    # Extra allocated block without an owner.
    bitmap = BlockBitmap()

    bitmap.allocate(8)
    bitmap.release(range(1, 7))

    # Blocks 0 and 7 are allocated,
    # but only block 7 has an owner.
    bitmap.write_to(disk)

    original = path.read_bytes()

    with pytest.raises(
        ValueError,
        match="Bitmap and inode table",
    ):
        FileSystem.open(path)

    assert path.read_bytes() == original


def test_corrupted_metadata_after_opening(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = seed_files(
        path,
        [
            ("notes.txt", b"ESINOS", (0,))
        ],
    )

    fs = FileSystem.open(path)

    assert fs.read_file("notes.txt") == b"ESINOS"

    valid_image = path.read_bytes()

    corruptions = [
        (INODE_TABLE_OFFSET, b"\x02"),
        (DIRECTORY_OFFSET, b"\x02"),
        (BITMAP_OFFSET, b"\x00"),
    ]

    for offset, value in corruptions:

        # Restore the original valid image.
        disk.write(0, valid_image)

        # Simulate external metadata corruption.
        disk.write(offset, value)

        corrupted = path.read_bytes()

        with pytest.raises(ValueError):
            fs.read_file("notes.txt")

        with pytest.raises(ValueError):
            fs.list_files()

        assert path.read_bytes() == corrupted

    disk.write(0, valid_image)

    assert fs.read_file("notes.txt") == b"ESINOS"
