
import random

from dataclasses import FrozenInstanceError

import pytest

from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_SIZE

from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.inode import INODE_STRUCT
from esinos.filesystem.metadata.inode import UNUSED_POINTER
from esinos.filesystem.metadata.inode import required_blocks


# ==================================================
# INITIAL STATE
# ==================================================

def test_free_inode():

    inode = Inode(0)

    assert inode.inode_number == 0

    assert inode.is_free
    assert not inode.allocated

    assert inode.size == 0
    assert inode.blocks == ()

    assert inode.block_count == 0
    assert inode.allocated_space == 0
    assert inode.internal_fragmentation == 0

    assert inode.to_bytes() == bytes(64)

    assert Inode.from_bytes(
        0, bytes(64)
    ) == inode


def test_allocated_empty_file():

    inode = Inode(
        inode_number=3,
        allocated=True,
    )

    assert inode.allocated
    assert not inode.is_free

    assert inode.size == 0
    assert inode.block_count == 0

    assert inode.allocated_space == 0

    binary = inode.to_bytes()

    assert binary[:4] == b"\x01\x00\x00\x00"

    assert binary[4:12] == bytes(8)

    assert binary[12:44] == b"\xff" * 32

    assert binary[44:] == bytes(20)

    assert binary != bytes(64)

    assert Inode.from_bytes(3, binary) == inode


# ==================================================
# FILE ALLOCATION
# ==================================================

def test_non_contiguous_block_pointers():

    inode = Inode(
        inode_number=0,
        allocated=True,
        size=150,
        blocks=(7, 2, 4),
    )

    assert inode.blocks == (7, 2, 4)

    assert inode.block_count == 3

    assert inode.allocated_space == 192

    assert inode.internal_fragmentation == 42

    restored = Inode.from_bytes(
        0,
        inode.to_bytes(),
    )

    # The logical order must not change.
    assert restored.blocks == (7, 2, 4)

    assert restored == inode


def test_block_requirements_and_maximum_file_size():

    expected = {
        0: 0,
        1: 1,
        63: 1,
        64: 1,
        65: 2,
        127: 2,
        128: 2,
        129: 3,
        150: 3,
        511: 8,
        512: 8,
    }

    for size, count in expected.items():

        assert required_blocks(size) == count

    inode = Inode(
        inode_number=15,
        allocated=True,
        size=512,
        blocks=(0, 1, 2, 3, 4, 5, 126, 127),
    )

    assert inode.block_count == 8

    assert inode.allocated_space == 512

    assert inode.internal_fragmentation == 0

    assert Inode.from_bytes(
        15,
        inode.to_bytes(),
    ) == inode


# ==================================================
# INPUT VALIDATION
# ==================================================

def test_invalid_inode_number_and_status():

    for number in (-1, 16, 100):

        with pytest.raises(ValueError):
            Inode(number)

    for number in (
        True, False, 1.5, "0", None
    ):

        with pytest.raises(TypeError):
            Inode(number)

    for status in (
        0, 1, "True", None
    ):

        with pytest.raises(TypeError):
            Inode(0, allocated=status)


def test_invalid_file_sizes():

    for size in (-1, 513, 10000):

        with pytest.raises(ValueError):
            required_blocks(size)

        with pytest.raises(ValueError):
            Inode(0, True, size)

    for size in (
        True, False, 1.5, "64", None
    ):

        with pytest.raises(TypeError):
            required_blocks(size)

        with pytest.raises(TypeError):
            Inode(0, True, size)


def test_invalid_block_pointers():

    for pointer in (-1, 128, 1000):

        with pytest.raises(ValueError):

            Inode(
                0, True, 64, (pointer,)
            )

    for pointer in (
        True, False, 1.5, "0", None
    ):

        with pytest.raises(TypeError):

            Inode(
                0, True, 64, (pointer,)
            )

    with pytest.raises(TypeError):

        Inode(0, True, 64, [0])

    with pytest.raises(
        ValueError,
        match="Duplicate",
    ):

        Inode(0, True, 128, (0, 0))

    with pytest.raises(
        ValueError,
        match="Too many",
    ):

        Inode(
            0, True, 512,
            tuple(range(9)),
        )


def test_inode_consistency_rules():

    # Free inodes cannot own data.
    with pytest.raises(ValueError):
        Inode(0, False, 64, (0,))

    with pytest.raises(ValueError):
        Inode(0, False, 1, ())

    with pytest.raises(ValueError):
        Inode(0, False, 0, (0,))

    # Empty files cannot own blocks.
    with pytest.raises(ValueError):
        Inode(0, True, 0, (0,))

    # Non-empty files must own enough blocks.
    with pytest.raises(ValueError):
        Inode(0, True, 65, (0,))

    # Extra block pointers are rejected.
    with pytest.raises(ValueError):
        Inode(0, True, 64, (0, 1))


# ==================================================
# BINARY SERIALIZATION
# ==================================================

def test_exact_binary_inode_format():

    inode = Inode(
        inode_number=5,
        allocated=True,
        size=150,
        blocks=(0, 4, 127),
    )

    values = [
        1,       # allocated
        150,     # file size
        3,       # block count
        0,
        4,
        127,
        *([0xFFFFFFFF] * 5),
    ]

    # Independent reference encoding.
    expected = b"".join(
        value.to_bytes(4, "little")
        for value in values
    ) + bytes(20)

    assert INODE_STRUCT.size == 64

    assert UNUSED_POINTER == 0xFFFFFFFF

    assert len(inode.to_bytes()) == 64

    assert inode.to_bytes() == expected

    # Inode number is determined by table position,
    # not stored in the binary record.
    same_record = Inode(
        9, True, 150, (0, 4, 127)
    )

    assert same_record.to_bytes() == expected

    assert inode != same_record

    assert Inode.from_bytes(
        5, expected
    ) == inode


def test_round_trip_and_immutability():

    rng = random.Random(2033)

    for _ in range(500):

        inode_number = rng.randrange(16)

        size = rng.randint(0, 512)

        # Independent block count calculation.
        count = (size + 63) // 64

        blocks = tuple(
            rng.sample(range(128), count)
        )

        inode = Inode(
            inode_number,
            True,
            size,
            blocks,
        )

        binary = inode.to_bytes()

        restored = Inode.from_bytes(
            inode_number,
            binary,
        )

        assert restored == inode

        assert restored is not inode

        assert restored.to_bytes() == binary

        assert restored.blocks == blocks

        assert restored.block_count == count

        assert (
            restored.internal_fragmentation
            == count * 64 - size
        )

    with pytest.raises(FrozenInstanceError):

        inode.size = 10

    with pytest.raises(FrozenInstanceError):

        inode.blocks = (0,)


# ==================================================
# CORRUPTION DETECTION
# ==================================================

def test_invalid_binary_records():

    for value in (
        None,
        "inode",
        64,
        bytearray(64),
        [0] * 64,
    ):

        with pytest.raises(TypeError):

            Inode.from_bytes(0, value)

    for length in (0, 1, 63, 65, 128):

        with pytest.raises(ValueError):

            Inode.from_bytes(
                0,
                bytes(length),
            )

    valid = Inode(
        0, True, 150, (0, 4, 7)
    ).to_bytes()

    corruptions = [
        (0, 0),          # non-zero free record
        (0, 2),          # invalid status
        (4, 513),        # file too large
        (8, 9),          # too many pointers
        (8, 2),          # inconsistent pointer count
        (12, 128),       # out-of-range block
        (12, 0xFFFFFFFF), # invalid active pointer
        (16, 0),         # duplicate pointer
        (24, 1),         # invalid unused pointer
        (44, 1),         # non-zero reserved bytes
    ]

    for offset, value in corruptions:

        corrupted = bytearray(valid)

        corrupted[offset:offset + 4] = (
            value.to_bytes(4, "little")
        )

        with pytest.raises(ValueError):

            Inode.from_bytes(
                0,
                bytes(corrupted),
            )

    with pytest.raises(ValueError):

        Inode.from_bytes(16, valid)


# ==================================================
# VIRTUAL DISK INTEGRATION
# ==================================================

def test_inode_binary_disk_persistence(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    Superblock().write_to(disk)

    original = path.read_bytes()

    inode = Inode(
        inode_number=5,
        allocated=True,
        size=150,
        blocks=(0, 4, 7),
    )

    offset = (
        INODE_TABLE_OFFSET
        + inode.inode_number * INODE_SIZE
    )

    assert offset == 400

    disk.write(
        offset,
        inode.to_bytes(),
    )

    reopened = VirtualDisk.open(path)

    binary = reopened.read(
        offset,
        INODE_SIZE,
    )

    restored = Inode.from_bytes(
        5,
        binary,
    )

    assert restored == inode

    after = path.read_bytes()

    # Verify that only this inode record changed.
    assert after[:offset] == original[:offset]

    end = offset + INODE_SIZE

    assert after[end:] == original[end:]

    # Adjacent inode records remain free.
    previous = reopened.read(
        offset - INODE_SIZE,
        INODE_SIZE,
    )

    following = reopened.read(
        offset + INODE_SIZE,
        INODE_SIZE,
    )

    assert Inode.from_bytes(
        4, previous
    ).is_free

    assert Inode.from_bytes(
        6, following
    ).is_free

    # Clearing an inode restores its canonical
    # all-zero binary representation.
    reopened.write(
        offset,
        Inode(5).to_bytes(),
    )

    assert path.read_bytes() == original
