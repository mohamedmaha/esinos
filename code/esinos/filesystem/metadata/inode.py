
import struct

from dataclasses import dataclass

from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import DIRECT_POINTERS
from esinos.filesystem.storage.superblock import MAX_FILE_SIZE


# ==================================================
# BINARY FORMAT
# ==================================================

UNUSED_POINTER = 0xFFFFFFFF

# 3 integers: status, file size, block count
# 8 integers: direct block pointers
# 20 bytes: reserved space
INODE_STRUCT = struct.Struct("<11I20s")

RESERVED_SIZE = 20


# ==================================================
# BLOCK REQUIREMENTS
# ==================================================

def required_blocks(file_size: int) -> int:
    """Calculate the number of blocks required."""

    if type(file_size) is not int:
        raise TypeError(
            "File size must be an integer."
        )

    if not 0 <= file_size <= MAX_FILE_SIZE:
        raise ValueError(
            f"File size must be between "
            f"0 and {MAX_FILE_SIZE} bytes."
        )

    return (
        file_size + BLOCK_SIZE - 1
    ) // BLOCK_SIZE


# ==================================================
# INODE MODEL
# ==================================================

@dataclass(frozen=True, slots=True)
class Inode:
    """Immutable inode with direct block pointers."""

    inode_number: int
    allocated: bool = False
    size: int = 0
    blocks: tuple[int, ...] = ()

    # ==============================================
    # VALIDATION
    # ==============================================

    def __post_init__(self) -> None:

        if INODE_STRUCT.size != INODE_SIZE:
            raise RuntimeError(
                "Invalid inode record size."
            )

        if type(self.inode_number) is not int:
            raise TypeError(
                "Inode number must be an integer."
            )

        if not 0 <= self.inode_number < INODE_COUNT:
            raise ValueError(
                "Inode number is outside table boundaries."
            )

        if type(self.allocated) is not bool:
            raise TypeError(
                "Allocated status must be a boolean."
            )

        expected_count = required_blocks(self.size)

        if not isinstance(self.blocks, tuple):
            raise TypeError(
                "Block pointers must be a tuple."
            )

        if len(self.blocks) > DIRECT_POINTERS:
            raise ValueError(
                "Too many direct block pointers."
            )

        for block in self.blocks:

            if type(block) is not int:
                raise TypeError(
                    "Block pointer must be an integer."
                )

            if not 0 <= block < DATA_BLOCK_COUNT:
                raise ValueError(
                    "Block pointer is outside disk boundaries."
                )

        if len(self.blocks) != len(set(self.blocks)):
            raise ValueError(
                "Duplicate block pointers are not allowed."
            )

        if not self.allocated:

            if self.size != 0 or self.blocks:
                raise ValueError(
                    "A free inode cannot own data or blocks."
                )

        if len(self.blocks) != expected_count:
            raise ValueError(
                "Block count does not match file size."
            )

    # ==============================================
    # COMPUTED PROPERTIES
    # ==============================================

    @property
    def is_free(self) -> bool:

        return not self.allocated

    @property
    def block_count(self) -> int:

        return len(self.blocks)

    @property
    def allocated_space(self) -> int:

        return self.block_count * BLOCK_SIZE

    @property
    def internal_fragmentation(self) -> int:

        return self.allocated_space - self.size

    # ==============================================
    # SERIALIZATION
    # ==============================================

    def to_bytes(self) -> bytes:
        """Serialize the inode into a 64-byte record."""

        # Free inode records are entirely zeroed.
        if self.is_free:

            return bytes(INODE_SIZE)

        pointers = self.blocks + (
            (UNUSED_POINTER,)
            * (DIRECT_POINTERS - self.block_count)
        )

        return INODE_STRUCT.pack(
            1,
            self.size,
            self.block_count,
            *pointers,
            bytes(RESERVED_SIZE),
        )

    # ==============================================
    # DESERIALIZATION
    # ==============================================

    @classmethod
    def from_bytes(
        cls,
        inode_number: int,
        data: bytes,
    ) -> "Inode":
        """Restore and validate an inode record."""

        if not isinstance(data, bytes):
            raise TypeError(
                "Inode data must be bytes."
            )

        if len(data) != INODE_SIZE:
            raise ValueError(
                f"Inode must contain exactly "
                f"{INODE_SIZE} bytes."
            )

        # Canonical representation of a free inode.
        if data == bytes(INODE_SIZE):

            return cls(inode_number)

        status, size, count, *remaining = (
            INODE_STRUCT.unpack(data)
        )

        pointers = tuple(remaining[:-1])
        reserved = remaining[-1]

        if status != 1:
            raise ValueError(
                "Invalid inode allocation status."
            )

        if count > DIRECT_POINTERS:
            raise ValueError(
                "Invalid inode block count."
            )

        if reserved != bytes(RESERVED_SIZE):
            raise ValueError(
                "Invalid reserved inode bytes."
            )

        if any(
            pointer != UNUSED_POINTER
            for pointer in pointers[count:]
        ):
            raise ValueError(
                "Invalid unused block pointers."
            )

        return cls(
            inode_number=inode_number,
            allocated=True,
            size=size,
            blocks=pointers[:count],
        )
