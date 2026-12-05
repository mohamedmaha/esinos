
from collections.abc import Iterable

from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import Superblock


class BlockBitmap:
    """Compact allocation bitmap for ESINOS data blocks.

    Bit value:
        0 = free block
        1 = allocated block

    Bit numbering is LSB-first.
    """

    def __init__(self) -> None:
        self._data = bytearray(BITMAP_SIZE)

    # ==================================================
    # VALIDATION
    # ==================================================

    @staticmethod
    def _validate_block(block_number: int) -> None:

        if type(block_number) is not int:
            raise TypeError(
                "Block number must be an integer."
            )

        if not 0 <= block_number < DATA_BLOCK_COUNT:
            raise ValueError(
                "Block number is outside disk boundaries."
            )

    @staticmethod
    def _bit_position(block_number: int) -> tuple[int, int]:
        """Return the byte index and bit mask."""

        byte_index = block_number // 8
        bit_index = block_number % 8

        return byte_index, 1 << bit_index

    # ==================================================
    # BLOCK STATUS
    # ==================================================

    def is_allocated(self, block_number: int) -> bool:
        """Check whether a data block is allocated."""

        self._validate_block(block_number)

        byte_index, mask = self._bit_position(
            block_number
        )

        return bool(self._data[byte_index] & mask)

    def _set_allocated(self, block_number: int) -> None:

        byte_index, mask = self._bit_position(
            block_number
        )

        self._data[byte_index] |= mask

    def _set_free(self, block_number: int) -> None:

        byte_index, mask = self._bit_position(
            block_number
        )

        self._data[byte_index] &= ~mask

    # ==================================================
    # PROPERTIES AND STATISTICS
    # ==================================================

    @property
    def block_count(self) -> int:
        return DATA_BLOCK_COUNT

    @property
    def allocated_blocks(self) -> tuple[int, ...]:

        return tuple(
            block
            for block in range(self.block_count)
            if self.is_allocated(block)
        )

    @property
    def free_blocks(self) -> tuple[int, ...]:

        return tuple(
            block
            for block in range(self.block_count)
            if not self.is_allocated(block)
        )

    @property
    def used_count(self) -> int:

        return sum(
            byte.bit_count()
            for byte in self._data
        )

    @property
    def free_count(self) -> int:

        return self.block_count - self.used_count

    @property
    def is_full(self) -> bool:

        return self.free_count == 0

    @property
    def utilization(self) -> float:

        return self.used_count / self.block_count * 100

    # ==================================================
    # BLOCK ALLOCATION
    # ==================================================

    def allocate(self, count: int) -> tuple[int, ...]:
        """Allocate the lowest-numbered available blocks.

        The operation is all-or-nothing.
        """

        if type(count) is not int:
            raise TypeError(
                "Allocation count must be an integer."
            )

        if count < 0:
            raise ValueError(
                "Allocation count cannot be negative."
            )

        if count > self.free_count:
            raise ValueError(
                "Not enough free blocks."
            )

        if count == 0:
            return ()

        selected = self.free_blocks[:count]

        for block in selected:
            self._set_allocated(block)

        return selected

    # ==================================================
    # BLOCK RELEASE
    # ==================================================

    def release(self, blocks: Iterable[int]) -> None:
        """Release allocated blocks.

        Validate the complete request before changing
        the bitmap.
        """

        selected = tuple(blocks)

        # Validate every block number.
        for block in selected:
            self._validate_block(block)

        # Reject duplicate block references.
        if len(selected) != len(set(selected)):
            raise ValueError(
                "Duplicate block numbers are not allowed."
            )

        # Ensure that all blocks are allocated.
        for block in selected:
            if not self.is_allocated(block):
                raise ValueError(
                    f"Block {block} is already free."
                )

        # Apply changes only after full validation.
        for block in selected:
            self._set_free(block)

    # ==================================================
    # BINARY SERIALIZATION
    # ==================================================

    def to_bytes(self) -> bytes:
        """Return an immutable binary snapshot."""

        return bytes(self._data)

    @classmethod
    def from_bytes(cls, data: bytes) -> "BlockBitmap":
        """Restore a bitmap from its binary representation."""

        if not isinstance(data, bytes):
            raise TypeError(
                "Bitmap data must be bytes."
            )

        if len(data) != BITMAP_SIZE:
            raise ValueError(
                f"Bitmap must contain exactly "
                f"{BITMAP_SIZE} bytes."
            )

        bitmap = cls()
        bitmap._data[:] = data

        return bitmap

    # ==================================================
    # DISK INTEGRATION
    # ==================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Persist the bitmap on a formatted ESINOS disk."""

        # Verify the disk format before modifying it.
        Superblock.read_from(disk)

        disk.write(
            BITMAP_OFFSET,
            self.to_bytes(),
        )

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "BlockBitmap":
        """Load the bitmap from a formatted ESINOS disk."""

        Superblock.read_from(disk)

        data = disk.read(
            BITMAP_OFFSET,
            BITMAP_SIZE,
        )

        return cls.from_bytes(data)
