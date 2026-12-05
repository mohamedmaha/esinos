
import struct

from dataclasses import dataclass, fields

from esinos.filesystem.storage.disk import DEFAULT_DISK_SIZE
from esinos.filesystem.storage.disk import VirtualDisk


# ==================================================
# FILE SYSTEM FORMAT CONSTANTS
# ==================================================

MAGIC = b"ESINOSFS"
FORMAT_VERSION = 1

SUPERBLOCK_OFFSET = 0
SUPERBLOCK_SIZE = 64

BLOCK_SIZE = 64
DATA_BLOCK_COUNT = 128

INODE_COUNT = 16
INODE_SIZE = 64
DIRECT_POINTERS = 8

DIRECTORY_ENTRY_SIZE = 64
MAX_FILENAME_BYTES = 48

MAX_FILE_SIZE = BLOCK_SIZE * DIRECT_POINTERS


# ==================================================
# DISK LAYOUT
# ==================================================

BITMAP_OFFSET = SUPERBLOCK_SIZE
BITMAP_SIZE = (DATA_BLOCK_COUNT + 7) // 8

INODE_TABLE_OFFSET = BITMAP_OFFSET + BITMAP_SIZE
INODE_TABLE_SIZE = INODE_COUNT * INODE_SIZE

DIRECTORY_OFFSET = INODE_TABLE_OFFSET + INODE_TABLE_SIZE
DIRECTORY_SIZE = INODE_COUNT * DIRECTORY_ENTRY_SIZE

DATA_OFFSET = DIRECTORY_OFFSET + DIRECTORY_SIZE
DATA_SIZE = DATA_BLOCK_COUNT * BLOCK_SIZE

DISK_SIZE = DATA_OFFSET + DATA_SIZE


# Little-endian:
# 8 bytes for magic + 14 unsigned 32-bit integers.
SUPERBLOCK_STRUCT = struct.Struct("<8s14I")


# ==================================================
# SUPERBLOCK MODEL
# ==================================================

@dataclass(frozen=True, slots=True)
class Superblock:
    """Immutable version-1 ESINOS file system header."""

    magic: bytes = MAGIC
    version: int = FORMAT_VERSION

    block_size: int = BLOCK_SIZE
    data_block_count: int = DATA_BLOCK_COUNT

    inode_count: int = INODE_COUNT
    inode_size: int = INODE_SIZE
    direct_pointers: int = DIRECT_POINTERS

    directory_entry_size: int = DIRECTORY_ENTRY_SIZE
    max_filename_bytes: int = MAX_FILENAME_BYTES

    bitmap_offset: int = BITMAP_OFFSET
    bitmap_size: int = BITMAP_SIZE

    inode_table_offset: int = INODE_TABLE_OFFSET
    directory_offset: int = DIRECTORY_OFFSET
    data_offset: int = DATA_OFFSET

    disk_size: int = DISK_SIZE

    # ==============================================
    # VALIDATION
    # ==============================================

    def __post_init__(self) -> None:

        if SUPERBLOCK_STRUCT.size != SUPERBLOCK_SIZE:
            raise RuntimeError(
                "Invalid superblock record size."
            )

        if DISK_SIZE != DEFAULT_DISK_SIZE:
            raise RuntimeError(
                "Inconsistent disk layout."
            )

        # Version 1 uses a fixed binary disk layout.
        for field in fields(self):

            actual = getattr(self, field.name)
            expected = field.default

            if type(actual) is not type(expected):

                raise TypeError(
                    f"Invalid superblock field type: "
                    f"{field.name}."
                )

            if actual != expected:

                raise ValueError(
                    f"Invalid superblock {field.name}: "
                    f"expected {expected!r}, "
                    f"got {actual!r}."
                )

    # ==============================================
    # COMPUTED PROPERTIES
    # ==============================================

    @property
    def data_capacity(self) -> int:

        return self.block_size * self.data_block_count

    @property
    def max_file_size(self) -> int:

        return self.block_size * self.direct_pointers

    @property
    def metadata_size(self) -> int:

        return self.data_offset

    # ==============================================
    # SERIALIZATION
    # ==============================================

    def to_bytes(self) -> bytes:
        """Serialize the superblock into 64 bytes."""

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

    @classmethod
    def from_bytes(cls, data: bytes) -> "Superblock":
        """Deserialize and validate a binary header."""

        if not isinstance(data, bytes):

            raise TypeError(
                "Superblock data must be bytes."
            )

        if len(data) != SUPERBLOCK_SIZE:

            raise ValueError(
                f"Superblock must contain exactly "
                f"{SUPERBLOCK_SIZE} bytes."
            )

        values = SUPERBLOCK_STRUCT.unpack(data)

        return cls(*values)

    # ==============================================
    # DISK INTEGRATION
    # ==============================================

    @staticmethod
    def _validate_disk(disk: VirtualDisk) -> None:

        if not isinstance(disk, VirtualDisk):

            raise TypeError(
                "disk must be a VirtualDisk."
            )

        if disk.size != DISK_SIZE:

            raise ValueError(
                f"Invalid disk size for ESINOS "
                f"file system: {disk.size} bytes."
            )

    def write_to(self, disk: VirtualDisk) -> None:
        """Initialize a blank header or retain a valid one."""

        self._validate_disk(disk)

        existing = disk.read(
            SUPERBLOCK_OFFSET,
            SUPERBLOCK_SIZE,
        )

        serialized = self.to_bytes()

        # Refuse to overwrite an invalid non-empty
        # superblock.
        if existing not in (
            bytes(SUPERBLOCK_SIZE),
            serialized,
        ):

            raise ValueError(
                "Cannot overwrite an invalid superblock."
            )

        disk.write(
            SUPERBLOCK_OFFSET,
            serialized,
        )

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "Superblock":
        """Read and validate the superblock from disk."""

        cls._validate_disk(disk)

        data = disk.read(
            SUPERBLOCK_OFFSET,
            SUPERBLOCK_SIZE,
        )

        return cls.from_bytes(data)
