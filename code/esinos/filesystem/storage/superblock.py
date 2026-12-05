
"""Superblock and binary disk layout for the ESINOS file system.

The superblock is the file system header. It describes the format
version, storage capacity, metadata configuration, and physical
location of each disk region.

ESINOS version 1 uses a fixed-size binary layout composed of:

    1. Superblock
    2. Block allocation bitmap
    3. Inode table
    4. Root directory
    5. Data block area

This module defines the layout constants and validates the
superblock before other file system structures access the disk.
"""

# ============================================================
# IMPORTS
# ============================================================

import struct
from dataclasses import dataclass, fields

from esinos.filesystem.storage.disk import (
    DEFAULT_DISK_SIZE,
    VirtualDisk,
)


# ============================================================
# FILE SYSTEM FORMAT IDENTIFICATION
# ============================================================

# Identify an ESINOS-formatted disk image.
MAGIC = b"ESINOSFS"

# Version 1 uses a fixed binary layout.
FORMAT_VERSION = 1


# ============================================================
# SUPERBLOCK CONFIGURATION
# ============================================================

SUPERBLOCK_OFFSET = 0
SUPERBLOCK_SIZE = 64


# ============================================================
# DATA BLOCK CONFIGURATION
# ============================================================

BLOCK_SIZE = 64
DATA_BLOCK_COUNT = 128


# ============================================================
# INODE CONFIGURATION
# ============================================================

INODE_COUNT = 16
INODE_SIZE = 64

# Each inode contains eight direct data block pointers.
DIRECT_POINTERS = 8

# Maximum file size supported by direct block addressing.
MAX_FILE_SIZE = BLOCK_SIZE * DIRECT_POINTERS


# ============================================================
# ROOT DIRECTORY CONFIGURATION
# ============================================================

DIRECTORY_ENTRY_SIZE = 64

# Maximum encoded filename length, measured in UTF-8 bytes.
MAX_FILENAME_BYTES = 48


# ============================================================
# PHYSICAL DISK LAYOUT
# ============================================================

# Region 1: Superblock
# Offset: 0 bytes
# Size:   64 bytes

# Region 2: Block allocation bitmap
# One bit represents the allocation state of one data block.
BITMAP_OFFSET = SUPERBLOCK_SIZE
BITMAP_SIZE = (DATA_BLOCK_COUNT + 7) // 8

# Region 3: Inode table
# Contains all allocated and free inode records.
INODE_TABLE_OFFSET = BITMAP_OFFSET + BITMAP_SIZE
INODE_TABLE_SIZE = INODE_COUNT * INODE_SIZE

# Region 4: Root directory
# Contains one directory slot for each inode.
DIRECTORY_OFFSET = INODE_TABLE_OFFSET + INODE_TABLE_SIZE
DIRECTORY_SIZE = INODE_COUNT * DIRECTORY_ENTRY_SIZE

# Region 5: Data block area
# Contains the actual file contents.
DATA_OFFSET = DIRECTORY_OFFSET + DIRECTORY_SIZE
DATA_SIZE = DATA_BLOCK_COUNT * BLOCK_SIZE

# Total disk capacity, including metadata and file data.
DISK_SIZE = DATA_OFFSET + DATA_SIZE


# ============================================================
# BINARY SUPERBLOCK FORMAT
# ============================================================

# Binary layout:
#
#   <    : Little-endian byte order
#   8s   : Eight-byte file system magic identifier
#   14I  : Fourteen unsigned 32-bit integer fields
#
# Total size:
#   8 + (14 * 4) = 64 bytes
#
# The field order must remain consistent with to_bytes()
# and the Superblock constructor.

SUPERBLOCK_STRUCT = struct.Struct("<8s14I")


# ============================================================
# SUPERBLOCK MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class Superblock:
    """Represent the immutable version-1 ESINOS file system header.

    The superblock contains the information required to identify
    and interpret the binary disk layout.

    Every field must match the predefined ESINOS version-1
    configuration. Alternative layouts are not supported.
    """

    # File system identification
    magic: bytes = MAGIC
    version: int = FORMAT_VERSION

    # Data block configuration
    block_size: int = BLOCK_SIZE
    data_block_count: int = DATA_BLOCK_COUNT

    # Inode configuration
    inode_count: int = INODE_COUNT
    inode_size: int = INODE_SIZE
    direct_pointers: int = DIRECT_POINTERS

    # Root directory configuration
    directory_entry_size: int = DIRECTORY_ENTRY_SIZE
    max_filename_bytes: int = MAX_FILENAME_BYTES

    # Bitmap location and capacity
    bitmap_offset: int = BITMAP_OFFSET
    bitmap_size: int = BITMAP_SIZE

    # Physical metadata and data offsets
    inode_table_offset: int = INODE_TABLE_OFFSET
    directory_offset: int = DIRECTORY_OFFSET
    data_offset: int = DATA_OFFSET

    # Complete disk capacity
    disk_size: int = DISK_SIZE

    # ========================================================
    # 1. SUPERBLOCK VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate the binary format and every superblock field.

        Validation ensures that the serialized header matches
        the fixed ESINOS version-1 disk configuration.

        Raises:
            RuntimeError: If internal layout constants disagree.
            TypeError: If a field has an invalid type.
            ValueError: If a field contains an unexpected value.
        """

        # Ensure that the binary structure matches the reserved
        # superblock region.
        if SUPERBLOCK_STRUCT.size != SUPERBLOCK_SIZE:
            raise RuntimeError("Invalid superblock record size.")

        # Ensure that the computed file system layout agrees
        # with the default capacity of the low-level disk layer.
        if DISK_SIZE != DEFAULT_DISK_SIZE:
            raise RuntimeError("Inconsistent disk layout.")

        # Every version-1 field must match its declared default.
        # Using dataclass field metadata avoids duplicating
        # the validation logic for each individual attribute.
        for field in fields(self):
            actual = getattr(self, field.name)
            expected = field.default

            # Exact type comparison also prevents boolean values
            # from being accepted as integer configuration fields.
            if type(actual) is not type(expected):
                raise TypeError(
                    f"Invalid superblock field type: {field.name}."
                )

            # Reject unsupported versions, capacities, offsets,
            # identifiers, and other layout modifications.
            if actual != expected:
                raise ValueError(
                    f"Invalid superblock {field.name}: "
                    f"expected {expected!r}, "
                    f"got {actual!r}."
                )

    # ========================================================
    # 2. COMPUTED STORAGE PROPERTIES
    # ========================================================

    @property
    def data_capacity(self) -> int:
        """Return the total capacity of the data area in bytes.

        Formula:
            data capacity = block size * number of data blocks
        """
        return self.block_size * self.data_block_count

    @property
    def max_file_size(self) -> int:
        """Return the maximum supported file size in bytes.

        Formula:
            maximum file size = block size * direct pointers
        """
        return self.block_size * self.direct_pointers

    @property
    def metadata_size(self) -> int:
        """Return the total space reserved for file system metadata.

        The metadata region extends from the beginning of the
        disk to the beginning of the data block area.
        """
        return self.data_offset

    # ========================================================
    # 3. BINARY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Serialize the superblock into a fixed-size binary header.

        The field order is explicitly defined to preserve
        compatibility with the ESINOS version-1 disk format.
        """
        return SUPERBLOCK_STRUCT.pack(
            self.magic,
            self.version,
            self.block_size,
            self.data_block_count,
            self.inode_count,
            self.inode_size,
            self.direct_pointers,
            self.directory_entry_size,
            self.max_filename_bytes,
            self.bitmap_offset,
            self.bitmap_size,
            self.inode_table_offset,
            self.directory_offset,
            self.data_offset,
            self.disk_size,
        )

    # ========================================================
    # 4. BINARY DESERIALIZATION
    # ========================================================

    @classmethod
    def from_bytes(cls, data: bytes) -> "Superblock":
        """Restore and validate a serialized superblock.

        Args:
            data: Complete binary superblock record.

        Returns:
            A validated immutable Superblock instance.
        """
        if not isinstance(data, bytes):
            raise TypeError("Superblock data must be bytes.")

        if len(data) != SUPERBLOCK_SIZE:
            raise ValueError(
                f"Superblock must contain exactly "
                f"{SUPERBLOCK_SIZE} bytes."
            )

        # Decode the binary fields in their predefined order.
        values = SUPERBLOCK_STRUCT.unpack(data)

        # Constructing the object automatically validates
        # all decoded fields through __post_init__().
        return cls(*values)

    # ========================================================
    # 5. VIRTUAL DISK VALIDATION
    # ========================================================

    @staticmethod
    def _validate_disk(disk: VirtualDisk) -> None:
        """Ensure that the disk supports the ESINOS file system.

        VirtualDisk supports arbitrary positive image sizes,
        but ESINOS version 1 requires its exact configured capacity.
        """
        if not isinstance(disk, VirtualDisk):
            raise TypeError("disk must be a VirtualDisk.")

        if disk.size != DISK_SIZE:
            raise ValueError(
                f"Invalid disk size for ESINOS "
                f"file system: {disk.size} bytes."
            )

    # ========================================================
    # 6. SUPERBLOCK PERSISTENCE
    # ========================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Initialize a blank superblock or rewrite a valid one.

        A non-empty header that does not match the expected
        ESINOS format must never be silently overwritten.

        This method initializes the header only. It does not
        format or reset the remaining disk regions.
        """
        self._validate_disk(disk)

        # Read the current header before modifying the disk.
        existing = disk.read(SUPERBLOCK_OFFSET, SUPERBLOCK_SIZE)

        serialized = self.to_bytes()

        # Accept only a blank header or an identical valid header.
        # This prevents silent replacement of corrupted metadata.
        if existing not in (
            bytes(SUPERBLOCK_SIZE),
            serialized,
        ):
            raise ValueError(
                "Cannot overwrite an invalid superblock."
            )

        disk.write(SUPERBLOCK_OFFSET, serialized)

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "Superblock":
        """Read and validate the superblock of an ESINOS disk.

        Other metadata structures use this method to verify
        the disk format before accessing their storage regions.
        """
        cls._validate_disk(disk)

        data = disk.read(SUPERBLOCK_OFFSET, SUPERBLOCK_SIZE)

        return cls.from_bytes(data)
