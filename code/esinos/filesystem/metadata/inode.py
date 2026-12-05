
"""Inode model and binary representation for the ESINOS file system.

An inode stores the metadata of a file, including its allocation
status, content size, and direct data block pointers.

ESINOS uses fixed-size inode records and direct block addressing.
Filenames are stored separately in the root directory.

This module handles inode validation, storage calculations,
binary serialization, and deserialization.
"""

# ============================================================
# IMPORTS
# ============================================================

import struct
from dataclasses import dataclass

from esinos.filesystem.storage.superblock import (
    BLOCK_SIZE,
    DATA_BLOCK_COUNT,
    DIRECT_POINTERS,
    INODE_COUNT,
    INODE_SIZE,
    MAX_FILE_SIZE,
)


# ============================================================
# BINARY FORMAT CONSTANTS
# ============================================================

# Sentinel value used for unused direct block pointers.
# 0xFFFFFFFF represents the maximum unsigned 32-bit integer
# and cannot identify a valid ESINOS data block.
UNUSED_POINTER = 0xFFFFFFFF

RESERVED_SIZE = 20

# Inode binary layout (64 bytes, little-endian):
#
# Field                 Size        Description
# ------------------------------------------------------------
# Allocation status      4 bytes    1 = allocated
# File size              4 bytes    Useful data size in bytes
# Block count            4 bytes    Number of direct blocks
# Direct pointers       32 bytes    Eight unsigned integers
# Reserved space        20 bytes    Reserved for extensions
# ------------------------------------------------------------
# Total                 64 bytes
#
# A free inode is represented by an entirely zero-filled record.
# Unused pointers in allocated inodes contain UNUSED_POINTER.

INODE_STRUCT = struct.Struct("<11I20s")


# ============================================================
# BLOCK REQUIREMENT CALCULATION
# ============================================================


def required_blocks(file_size: int) -> int:
    """Calculate the number of data blocks required by a file.

    Storage is allocated in complete blocks. A partially occupied
    block therefore requires the allocation of an entire block.

    Args:
        file_size: Size of the file contents in bytes.

    Returns:
        Number of required data blocks, rounded up.

    Raises:
        TypeError: If the file size is not an integer.
        ValueError: If the file size exceeds supported boundaries.
    """
    # Reject non-integer values, including boolean values.
    if type(file_size) is not int:
        raise TypeError("File size must be an integer.")

    # Direct inode pointers define the maximum supported file size.
    if not 0 <= file_size <= MAX_FILE_SIZE:
        raise ValueError(
            f"File size must be between 0 and {MAX_FILE_SIZE} bytes."
        )

    # Integer ceiling division without floating-point arithmetic.
    # An empty file requires zero data blocks.
    return (file_size + BLOCK_SIZE - 1) // BLOCK_SIZE


# ============================================================
# INODE MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class Inode:
    """Represent an immutable inode with direct block pointers.

    Attributes:
        inode_number: Position of the inode in the inode table.
        allocated: Whether the inode describes an existing file.
        size: Actual file content size in bytes.
        blocks: Physical data block numbers in logical file order.

    An allocated inode may describe an empty file.
    A free inode must have zero size and no block pointers.
    """

    inode_number: int
    allocated: bool = False
    size: int = 0
    blocks: tuple[int, ...] = ()

    # ========================================================
    # 1. INODE VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate inode metadata and storage invariants.

        Validation is performed automatically when an inode
        is created or restored from a binary record.
        """

        # Ensure that the serialization format matches the
        # inode record size defined by the disk layout.
        if INODE_STRUCT.size != INODE_SIZE:
            raise RuntimeError("Invalid inode record size.")

        # ----------------------------------------------------
        # Inode identity and allocation status
        # ----------------------------------------------------

        if type(self.inode_number) is not int:
            raise TypeError("Inode number must be an integer.")

        if not 0 <= self.inode_number < INODE_COUNT:
            raise ValueError(
                "Inode number is outside table boundaries."
            )

        if type(self.allocated) is not bool:
            raise TypeError("Allocated status must be a boolean.")

        # Validate the file size and calculate the expected
        # number of data blocks.
        expected_count = required_blocks(self.size)

        # ----------------------------------------------------
        # Direct block pointer validation
        # ----------------------------------------------------

        # A tuple preserves the immutability and logical order
        # of the inode's direct block pointers.
        if not isinstance(self.blocks, tuple):
            raise TypeError("Block pointers must be a tuple.")

        if len(self.blocks) > DIRECT_POINTERS:
            raise ValueError("Too many direct block pointers.")

        # Every pointer must identify an existing data block.
        for block_number in self.blocks:
            if type(block_number) is not int:
                raise TypeError("Block pointer must be an integer.")

            if not 0 <= block_number < DATA_BLOCK_COUNT:
                raise ValueError(
                    "Block pointer is outside disk boundaries."
                )

        # An inode cannot reference the same data block twice.
        if len(self.blocks) != len(set(self.blocks)):
            raise ValueError(
                "Duplicate block pointers are not allowed."
            )

        # ----------------------------------------------------
        # Allocation state consistency
        # ----------------------------------------------------

        # Free inodes must not contain file metadata or own blocks.
        if not self.allocated and (self.size != 0 or self.blocks):
            raise ValueError(
                "A free inode cannot own data or blocks."
            )

        # The number of direct pointers must exactly match
        # the storage requirements of the file.
        if len(self.blocks) != expected_count:
            raise ValueError("Block count does not match file size.")

    # ========================================================
    # 2. COMPUTED PROPERTIES
    # ========================================================

    @property
    def is_free(self) -> bool:
        """Return whether the inode is available for allocation."""
        return not self.allocated

    @property
    def block_count(self) -> int:
        """Return the number of referenced data blocks."""
        return len(self.blocks)

    @property
    def allocated_space(self) -> int:
        """Return the total storage allocated to the file in bytes.

        Formula:
            allocated space = block count * block size
        """
        return self.block_count * BLOCK_SIZE

    @property
    def internal_fragmentation(self) -> int:
        """Return the unused space inside allocated data blocks.

        Formula:
            fragmentation = allocated space - file size
        """
        return self.allocated_space - self.size

    # ========================================================
    # 3. BINARY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Serialize the inode into a fixed-size binary record.

        Free inodes are entirely zero-filled.

        Allocated inodes contain their metadata, direct block
        pointers, unused pointer sentinels, and reserved bytes.
        """

        # Canonical binary representation of a free inode.
        if self.is_free:
            return bytes(INODE_SIZE)

        # Fill the remaining pointer slots with the unused
        # pointer sentinel to maintain the fixed record size.
        unused_count = DIRECT_POINTERS - self.block_count

        pointers = self.blocks + (UNUSED_POINTER,) * unused_count

        # The inode number is not stored in the binary record.
        # It is determined by the record's position in the table.
        return INODE_STRUCT.pack(
            1,
            self.size,
            self.block_count,
            *pointers,
            bytes(RESERVED_SIZE),
        )

    # ========================================================
    # 4. BINARY DESERIALIZATION
    # ========================================================

    @classmethod
    def from_bytes(cls, inode_number: int, data: bytes) -> "Inode":
        """Restore and validate an inode from a binary record.

        Args:
            inode_number: Position of the record in the inode table.
            data: Complete fixed-size binary inode record.

        Returns:
            A validated immutable inode.

        Raises:
            TypeError: If the binary record or metadata has an
                invalid type.
            ValueError: If the record contains invalid metadata.
        """

        # ----------------------------------------------------
        # Binary record validation
        # ----------------------------------------------------

        if not isinstance(data, bytes):
            raise TypeError("Inode data must be bytes.")

        if len(data) != INODE_SIZE:
            raise ValueError(
                f"Inode must contain exactly {INODE_SIZE} bytes."
            )

        # An entirely zero-filled record represents a free inode.
        if data == bytes(INODE_SIZE):
            return cls(inode_number)

        # ----------------------------------------------------
        # Binary field extraction
        # ----------------------------------------------------

        # Unpack the allocation status, file size, block count,
        # direct block pointers, and reserved bytes.
        status, size, count, *remaining = INODE_STRUCT.unpack(data)

        pointers = tuple(remaining[:-1])
        reserved = remaining[-1]

        # ----------------------------------------------------
        # Serialized metadata validation
        # ----------------------------------------------------

        # Every non-zero inode record must be allocated.
        if status != 1:
            raise ValueError("Invalid inode allocation status.")

        if count > DIRECT_POINTERS:
            raise ValueError("Invalid inode block count.")

        # Reserved bytes must remain zero in the current format.
        if reserved != bytes(RESERVED_SIZE):
            raise ValueError("Invalid reserved inode bytes.")

        # Pointer slots beyond the active block count must
        # contain the unused pointer sentinel.
        if any(
            pointer != UNUSED_POINTER
            for pointer in pointers[count:]
        ):
            raise ValueError("Invalid unused block pointers.")

        # ----------------------------------------------------
        # Inode reconstruction
        # ----------------------------------------------------

        # Keep only the active direct block pointers.
        # The constructor performs the remaining semantic checks,
        # including block boundaries, uniqueness, and file size.
        return cls(
            inode_number=inode_number,
            allocated=True,
            size=size,
            blocks=pointers[:count],
        )
