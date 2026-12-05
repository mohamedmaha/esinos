
from dataclasses import FrozenInstanceError

import pytest

from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.metadata.directory import DirectoryEntry
from esinos.filesystem.metadata.directory import RootDirectory
from esinos.filesystem.metadata.directory import DIRECTORY_ENTRY_STRUCT
from esinos.filesystem.metadata.directory import validate_filename

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_ENTRY_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET


# ==================================================
# INITIAL STATE
# ==================================================

def test_empty_root_directory():
    directory = RootDirectory()

    assert directory.capacity == 16
    assert directory.file_count == 0
    assert directory.free_count == 16
    assert not directory.is_full

    assert directory.entries == ()
    assert directory.filenames == ()

    for number in range(16):
        assert directory.get_entry(number) is None

    assert directory.to_bytes() == bytes(1024)


# ==================================================
# ADDITION AND LOOKUP
# ==================================================

def test_add_entries_and_lookup():
    directory = RootDirectory()

    second = directory.add("program.py", 4)
    first = directory.add("notes.txt", 0)

    assert first == DirectoryEntry("notes.txt", 0)
    assert second == DirectoryEntry("program.py", 4)

    assert directory.lookup("notes.txt") == 0
    assert directory.lookup("program.py") == 4

    assert directory.get_entry(0) == first
    assert directory.get_entry(4) == second

    assert directory.contains("notes.txt")
    assert not directory.contains("missing.txt")

    assert directory.entries == (first, second)

    assert directory.filenames == (
        "notes.txt",
        "program.py",
    )

    assert directory.file_count == 2
    assert directory.free_count == 14

    with pytest.raises(FileNotFoundError):
        directory.lookup("missing.txt")


def test_duplicate_names_and_inodes_are_rejected():
    directory = RootDirectory()

    directory.add("notes.txt", 0)

    original = directory.to_bytes()

    with pytest.raises(FileExistsError):
        directory.add("notes.txt", 1)

    assert directory.to_bytes() == original

    with pytest.raises(ValueError, match="already has"):
        directory.add("hello.txt", 0)

    assert directory.to_bytes() == original

    # Filenames are case-sensitive.
    directory.add("Notes.txt", 1)

    assert directory.lookup("notes.txt") == 0
    assert directory.lookup("Notes.txt") == 1


# ==================================================
# VALIDATION
# ==================================================

def test_filename_validation():
    valid_names = [
        "notes.txt",
        "program.py",
        "cours résumé.pdf",
        ".hidden",
        "a" * 48,
        "é" * 24,
    ]

    for name in valid_names:
        assert validate_filename(name) == name.encode("utf-8")

        entry = DirectoryEntry(name, 0)

        assert DirectoryEntry.from_bytes(
            entry.to_bytes()
        ) == entry

    invalid_names = [
        "",
        " ",
        " notes.txt",
        "notes.txt ",
        ".",
        "..",
        "../notes.txt",
        "folder/file.txt",
        "folder\\file.txt",
        "file\x00.txt",
        "file\n.txt",
        "file\t.txt",
        "file\x7f.txt",
        "a" * 49,
        "é" * 25,
        "\ud800",
    ]

    directory = RootDirectory()
    original = directory.to_bytes()

    for name in invalid_names:
        with pytest.raises(ValueError):
            directory.add(name, 0)

        assert directory.to_bytes() == original

    for name in (None, 123, b"file.txt", True):
        with pytest.raises(TypeError):
            validate_filename(name)


def test_invalid_inode_numbers():
    directory = RootDirectory()

    for number in (-1, 16, 100):
        with pytest.raises(ValueError):
            directory.add("file.txt", number)

        with pytest.raises(ValueError):
            directory.get_entry(number)

    for number in (True, False, 1.5, "0", None):
        with pytest.raises(TypeError):
            directory.add("file.txt", number)

        with pytest.raises(TypeError):
            directory.get_entry(number)

    assert directory.file_count == 0
    assert directory.to_bytes() == bytes(1024)


# ==================================================
# REMOVAL AND CAPACITY
# ==================================================

def test_remove_entry_and_reuse_slot():
    directory = RootDirectory()

    first = directory.add("notes.txt", 0)
    second = directory.add("program.py", 1)

    snapshot = directory.entries

    removed = directory.remove("notes.txt")

    assert removed == first
    assert directory.get_entry(0) is None
    assert not directory.contains("notes.txt")

    assert directory.get_entry(1) == second

    with pytest.raises(FileNotFoundError):
        directory.remove("notes.txt")

    replacement = directory.add("hello.txt", 0)

    assert replacement.inode_number == 0

    assert directory.lookup("hello.txt") == 0

    assert directory.file_count == 2

    # Previously returned snapshots remain unchanged.
    assert snapshot == (first, second)

    with pytest.raises(FrozenInstanceError):
        first.name = "changed.txt"


def test_full_directory():
    directory = RootDirectory()

    for number in range(16):
        directory.add(
            f"file{number}.txt",
            number,
        )

    assert directory.is_full
    assert directory.file_count == 16
    assert directory.free_count == 0

    original = directory.to_bytes()

    with pytest.raises(ValueError, match="full"):
        directory.add("extra.txt", 0)

    assert directory.to_bytes() == original

    directory.remove("file7.txt")

    assert not directory.is_full

    directory.add("replacement.txt", 7)

    assert directory.is_full
    assert directory.lookup("replacement.txt") == 7


# ==================================================
# BINARY SERIALIZATION
# ==================================================

def test_exact_entry_and_directory_serialization():
    entry = DirectoryEntry("é.txt", 3)

    encoded = "é.txt".encode("utf-8")

    # Independent binary reference.
    expected = (
        (1).to_bytes(4, "little")
        + (3).to_bytes(4, "little")
        + len(encoded).to_bytes(4, "little")
        + encoded
        + bytes(48 - len(encoded))
        + bytes(4)
    )

    assert DIRECTORY_ENTRY_STRUCT.size == 64
    assert len(expected) == 64

    assert entry.to_bytes() == expected

    assert DirectoryEntry.from_bytes(expected) == entry

    assert DirectoryEntry.from_bytes(bytes(64)) is None

    directory = RootDirectory()

    directory.add("é.txt", 3)

    binary = directory.to_bytes()

    assert binary == (
        bytes(3 * 64)
        + expected
        + bytes(12 * 64)
    )

    restored = RootDirectory.from_bytes(binary)

    assert restored.entries == directory.entries
    assert restored.to_bytes() == binary

    restored.remove("é.txt")

    assert restored.file_count == 0
    assert directory.file_count == 1
    assert directory.to_bytes() == binary


# ==================================================
# CORRUPTION DETECTION
# ==================================================

def test_invalid_binary_directory_entries():
    for value in (
        None,
        "entry",
        bytearray(64),
        64,
    ):
        with pytest.raises(TypeError):
            DirectoryEntry.from_bytes(value)

    for length in (0, 1, 63, 65, 128):
        with pytest.raises(ValueError):
            DirectoryEntry.from_bytes(bytes(length))

    valid = DirectoryEntry(
        "notes.txt",
        0,
    ).to_bytes()

    corruptions = [
        (0, b"\x00"),   # invalid free record
        (0, b"\x02"),   # invalid status
        (4, b"\x10"),   # invalid inode number
        (8, b"\x00"),   # zero filename length
        (8, b"\x31"),   # length exceeds 48
        (12, b"\xff"),  # invalid UTF-8
        (12, b"\x00"),  # null in filename
        (12, b"/"),     # invalid separator
        (40, b"\x01"),  # invalid name padding
        (60, b"\x01"),  # non-zero reserved byte
    ]

    for offset, value in corruptions:
        corrupted = bytearray(valid)

        corrupted[offset:offset + len(value)] = value

        with pytest.raises(ValueError):
            DirectoryEntry.from_bytes(bytes(corrupted))


def test_corrupted_directory_tables():
    for value in (
        None,
        "directory",
        bytearray(1024),
        1024,
    ):
        with pytest.raises(TypeError):
            RootDirectory.from_bytes(value)

    for length in (0, 64, 1023, 1025):
        with pytest.raises(ValueError):
            RootDirectory.from_bytes(bytes(length))

    # Duplicate filenames with different valid inodes.
    first = DirectoryEntry("notes.txt", 0)
    second = DirectoryEntry("notes.txt", 1)

    corrupted = (
        first.to_bytes()
        + second.to_bytes()
        + bytes(14 * 64)
    )

    with pytest.raises(ValueError, match="Duplicate"):
        RootDirectory.from_bytes(corrupted)

    # Inode 4 stored incorrectly at slot 0.
    wrong_slot = (
        DirectoryEntry("file.txt", 4).to_bytes()
        + bytes(15 * 64)
    )

    with pytest.raises(ValueError, match="inode slot"):
        RootDirectory.from_bytes(wrong_slot)


# ==================================================
# DISK PERSISTENCE
# ==================================================

def test_directory_disk_persistence(tmp_path):
    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    disk.write(DATA_OFFSET, b"ESINOS DATA")

    original = path.read_bytes()

    directory = RootDirectory()

    directory.add("notes.txt", 0)
    directory.add("résumé.txt", 5)

    directory.write_to(disk)

    after = path.read_bytes()

    start = DIRECTORY_OFFSET
    end = start + DIRECTORY_SIZE

    assert after[:start] == original[:start]
    assert after[end:] == original[end:]

    assert after[start:end] == directory.to_bytes()

    assert len(after) == 10320

    reopened = VirtualDisk.open(path)

    restored = RootDirectory.read_from(reopened)

    assert restored.entries == directory.entries

    assert restored.lookup("notes.txt") == 0
    assert restored.lookup("résumé.txt") == 5

    assert reopened.read(
        DATA_OFFSET, 11
    ) == b"ESINOS DATA"

    restored.remove("résumé.txt")

    restored.write_to(reopened)

    final = RootDirectory.read_from(
        VirtualDisk.open(path)
    )

    assert final.file_count == 1
    assert not final.contains("résumé.txt")

    assert reopened.read(
        DIRECTORY_OFFSET + 5 * DIRECTORY_ENTRY_SIZE,
        DIRECTORY_ENTRY_SIZE,
    ) == bytes(64)


def test_invalid_disk_is_not_modified(tmp_path):
    directory = RootDirectory()

    directory.add("notes.txt", 0)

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
            RootDirectory.read_from(disk)

        with pytest.raises(ValueError):
            directory.write_to(disk)

        assert disk.path.read_bytes() == original

    with pytest.raises(TypeError):
        RootDirectory.read_from(None)

    with pytest.raises(TypeError):
        directory.write_to(None)
