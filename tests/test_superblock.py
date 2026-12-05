
from dataclasses import FrozenInstanceError, replace

import pytest

from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.storage.superblock import MAGIC
from esinos.filesystem.storage.superblock import SUPERBLOCK_SIZE
from esinos.filesystem.storage.superblock import SUPERBLOCK_STRUCT
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import DIRECT_POINTERS
from esinos.filesystem.storage.superblock import DIRECTORY_ENTRY_SIZE
from esinos.filesystem.storage.superblock import MAX_FILENAME_BYTES
from esinos.filesystem.storage.superblock import MAX_FILE_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import DATA_SIZE
from esinos.filesystem.storage.superblock import DISK_SIZE
from esinos.filesystem.storage.superblock import Superblock


# ==================================================
# CONFIGURATION AND LAYOUT
# ==================================================

def test_default_superblock_configuration():

    sb = Superblock()

    assert sb.magic == b"ESINOSFS"
    assert sb.version == 1

    assert sb.block_size == 64
    assert sb.data_block_count == 128

    assert sb.inode_count == 16
    assert sb.inode_size == 64
    assert sb.direct_pointers == 8

    assert sb.directory_entry_size == 64
    assert sb.max_filename_bytes == 48

    assert sb.data_capacity == 8192
    assert sb.max_file_size == 512
    assert sb.metadata_size == 2128

    assert sb.disk_size == 10320


def test_disk_layout_is_contiguous():

    assert SUPERBLOCK_SIZE == 64

    assert BITMAP_OFFSET == 64
    assert BITMAP_SIZE == 16

    assert INODE_TABLE_OFFSET == 80
    assert INODE_TABLE_SIZE == 1024

    assert DIRECTORY_OFFSET == 1104
    assert DIRECTORY_SIZE == 1024

    assert DATA_OFFSET == 2128
    assert DATA_SIZE == 8192

    assert DISK_SIZE == 10320
    assert MAX_FILE_SIZE == 512

    regions = [
        (0, SUPERBLOCK_SIZE),
        (BITMAP_OFFSET, BITMAP_SIZE),
        (INODE_TABLE_OFFSET, INODE_TABLE_SIZE),
        (DIRECTORY_OFFSET, DIRECTORY_SIZE),
        (DATA_OFFSET, DATA_SIZE),
    ]

    cursor = 0

    for offset, size in regions:

        assert offset == cursor
        assert size > 0

        cursor += size

    assert cursor == DISK_SIZE


# ==================================================
# BINARY SERIALIZATION
# ==================================================

def test_binary_serialization_exact_format():

    sb = Superblock()

    binary = sb.to_bytes()

    expected_values = [
        1,
        64,
        128,
        16,
        64,
        8,
        64,
        48,
        64,
        16,
        80,
        1104,
        2128,
        10320,
    ]

    # Independent reference encoding.
    expected = b"ESINOSFS" + b"".join(
        value.to_bytes(4, "little")
        for value in expected_values
    )

    assert SUPERBLOCK_STRUCT.size == 64

    assert len(binary) == 64

    assert binary == expected

    assert binary[:8] == MAGIC

    assert binary[60:64] == b"\x50\x28\x00\x00"


def test_serialization_round_trip():

    original = Superblock()

    binary = original.to_bytes()

    restored = Superblock.from_bytes(binary)

    assert restored == original

    assert restored is not original

    assert restored.to_bytes() == binary

    with pytest.raises(FrozenInstanceError):

        restored.version = 2


def test_invalid_binary_types():

    for value in (
        None,
        "ESINOSFS",
        64,
        bytearray(64),
        [0] * 64,
    ):

        with pytest.raises(TypeError):

            Superblock.from_bytes(value)


def test_invalid_binary_lengths():

    for length in (0, 1, 8, 63, 65, 128):

        with pytest.raises(ValueError):

            Superblock.from_bytes(
                bytes(length)
            )


# ==================================================
# INVALID METADATA
# ==================================================

def test_invalid_magic_number():

    original = Superblock().to_bytes()

    corrupted = b"INVALID!" + original[8:]

    with pytest.raises(ValueError, match="magic"):

        Superblock.from_bytes(corrupted)

    with pytest.raises(ValueError, match="magic"):

        Superblock(magic=b"INVALID!")


def test_unsupported_format_version():

    binary = bytearray(
        Superblock().to_bytes()
    )

    binary[8:12] = (2).to_bytes(
        4, "little"
    )

    with pytest.raises(ValueError, match="version"):

        Superblock.from_bytes(
            bytes(binary)
        )

    with pytest.raises(ValueError):

        Superblock(version=0)

    with pytest.raises(TypeError):

        Superblock(version=True)


def test_all_layout_fields_are_validated():

    sb = Superblock()

    field_names = [
        "block_size",
        "data_block_count",
        "inode_count",
        "inode_size",
        "direct_pointers",
        "directory_entry_size",
        "max_filename_bytes",
        "bitmap_offset",
        "bitmap_size",
        "inode_table_offset",
        "directory_offset",
        "data_offset",
        "disk_size",
    ]

    for index, name in enumerate(field_names):

        value = getattr(sb, name)

        # Validate Python object construction.
        with pytest.raises(ValueError, match=name):

            replace(
                sb,
                **{name: value + 1},
            )

        with pytest.raises(TypeError, match=name):

            replace(
                sb,
                **{name: True},
            )

        # Independently corrupt the binary record.
        binary = bytearray(sb.to_bytes())

        offset = 12 + index * 4

        binary[offset:offset + 4] = (
            value + 1
        ).to_bytes(4, "little")

        with pytest.raises(ValueError, match=name):

            Superblock.from_bytes(
                bytes(binary)
            )


# ==================================================
# VIRTUAL DISK INTEGRATION
# ==================================================

def test_superblock_disk_persistence(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    # Place data outside the superblock.
    disk.write(DATA_OFFSET, b"ESINOS DATA")

    original = path.read_bytes()

    sb = Superblock()

    sb.write_to(disk)

    assert disk.read(0, 64) == sb.to_bytes()

    # Writing a header must not modify other regions.
    assert path.read_bytes()[64:] == original[64:]

    # Writing the same valid header is safe.
    sb.write_to(disk)

    reopened = VirtualDisk.open(path)

    restored = Superblock.read_from(reopened)

    assert restored == sb

    assert reopened.read(
        DATA_OFFSET, 11
    ) == b"ESINOS DATA"

    assert path.stat().st_size == DISK_SIZE


def test_incompatible_virtual_disk_is_rejected(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "small.disk",
        size=128,
    )

    sb = Superblock()

    original = disk.path.read_bytes()

    with pytest.raises(ValueError):

        sb.write_to(disk)

    with pytest.raises(ValueError):

        Superblock.read_from(disk)

    with pytest.raises(TypeError):

        sb.write_to(None)

    with pytest.raises(TypeError):

        Superblock.read_from(None)

    assert disk.path.read_bytes() == original


def test_invalid_header_is_not_overwritten(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "corrupted.disk"
    )

    # A blank disk is not a formatted file system.
    with pytest.raises(ValueError):

        Superblock.read_from(disk)

    # Introduce an invalid non-empty header.
    disk.write(0, b"INVALID!")

    original = disk.path.read_bytes()

    with pytest.raises(ValueError):

        Superblock.read_from(disk)

    with pytest.raises(ValueError):

        Superblock().write_to(disk)

    assert disk.path.read_bytes() == original

    assert disk.size == DISK_SIZE
