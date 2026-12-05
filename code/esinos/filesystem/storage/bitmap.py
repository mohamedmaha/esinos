
"""Data block allocation bitmap for the ESINOS file system.

The bitmap tracks the allocation state of every physical data block
using a single bit per block.

Bit values:
    0 = free block
    1 = allocated block

Bits are numbered from the least significant bit (LSB-first)
within each byte.

This module handles block allocation, release, storage statistics,
binary serialization, and disk integration.
"""

# ============================================================
# IMPORTS
# ============================================================

from collections.abc import Iterable

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
    BITMAP_SIZE,
    DATA_BLOCK_COUNT,
    Superblock,
)


# ============================================================
# BLOCK BITMAP MANAGER
# ============================================================


class BlockBitmap:
    """Manage the allocation state of physical data blocks.

    Each data block is represented by one bit in a compact bytearray.

    Allocation follows the lowest-numbered available block policy.
    Allocation and release requests are validated before the bitmap
    is modified.
    """

    def __init__(self) -> None:
        """Initialize a bitmap with all data blocks marked as free."""

        # A zero-filled bytearray represents an entirely free disk.
        self._data = bytearray(BITMAP_SIZE)

    # ========================================================
    # 1. BLOCK VALIDATION AND BIT ADDRESSING
    # ========================================================

    @staticmethod
    def _validate_block(block_number: int) -> None:
        """Ensure that a block number identifies a valid data block.

        Raises:
            TypeError: If the block number is not an integer.
            ValueError: If the block number is outside disk boundaries.
        """
        # Reject boolean values as well as non-integer values.
        if type(block_number) is not int:
            raise TypeError("Block number must be an integer.")

        if not 0 <= block_number < DATA_BLOCK_COUNT:
            raise ValueError(
                "Block number is outside disk boundaries."
            )

    @staticmethod
    def _bit_position(block_number: int) -> tuple[int, int]:
        """Convert a block number into a byte index and bit mask.

        Each byte contains eight allocation bits.

        The quotient identifies the byte, while the remainder
        identifies the bit position within that byte.

        Example:
            Block 10 -> byte index 1, bit index 2, mask 0b00000100.
        """
        byte_index, bit_index = divmod(block_number, 8)

        return byte_index, 1 << bit_index

    # ========================================================
    # 2. BLOCK STATUS AND BIT MANIPULATION
    # ========================================================

    def is_allocated(self, block_number: int) -> bool:
        """Return whether the specified data block is allocated."""
        self._validate_block(block_number)

        byte_index, mask = self._bit_position(block_number)

        # Bitwise AND isolates the allocation bit.
        return bool(self._data[byte_index] & mask)

    def _set_allocated(self, block_number: int) -> None:
        """Set the allocation bit of an already validated block."""
        byte_index, mask = self._bit_position(block_number)

        # Bitwise OR sets the selected bit to 1 without modifying
        # the allocation states of the other blocks in the byte.
        self._data[byte_index] |= mask

    def _set_free(self, block_number: int) -> None:
        """Clear the allocation bit of an already validated block."""
        byte_index, mask = self._bit_position(block_number)

        # Invert the mask and use bitwise AND to clear only
        # the selected allocation bit.
        self._data[byte_index] &= ~mask

    # ========================================================
    # 3. BLOCK INVENTORY
    # ========================================================

    @property
    def block_count(self) -> int:
        """Return the total number of managed data blocks."""
        return DATA_BLOCK_COUNT

    @property
    def allocated_blocks(self) -> tuple[int, ...]:
        """Return allocated block numbers in ascending order."""
        return tuple(
            block_number
            for block_number in range(self.block_count)
            if self.is_allocated(block_number)
        )

    @property
    def free_blocks(self) -> tuple[int, ...]:
        """Return available block numbers in ascending order."""
        return tuple(
            block_number
            for block_number in range(self.block_count)
            if not self.is_allocated(block_number)
        )

    # ========================================================
    # 4. ALLOCATION STATISTICS
    # ========================================================

    @property
    def used_count(self) -> int:
        """Return the total number of allocated data blocks."""

        # Count set bits directly instead of inspecting every block.
        return sum(byte.bit_count() for byte in self._data)

    @property
    def free_count(self) -> int:
        """Return the number of available data blocks."""
        return self.block_count - self.used_count

    @property
    def is_full(self) -> bool:
        """Return whether all data blocks are allocated."""
        return self.free_count == 0

    @property
    def utilization(self) -> float:
        """Return the percentage of allocated data blocks."""
        return self.used_count / self.block_count * 100

    # ========================================================
    # 5. BLOCK ALLOCATION
    # ========================================================

    def allocate(self, count: int) -> tuple[int, ...]:
        """Allocate the lowest-numbered available data blocks.

        The operation is all-or-nothing for valid bitmap states:
        an insufficient number of free blocks leaves the bitmap
        unchanged.

        Args:
            count: Number of data blocks required.

        Returns:
            Allocated block numbers in ascending order.

        Raises:
            TypeError: If the allocation count is not an integer.
            ValueError: If the count is negative or exceeds capacity.
        """

        # Step 1: Validate the allocation request.
        if type(count) is not int:
            raise TypeError("Allocation count must be an integer.")

        if count < 0:
            raise ValueError("Allocation count cannot be negative.")

        if count > self.free_count:
            raise ValueError("Not enough free blocks.")

        # Empty files do not require data block allocation.
        if count == 0:
            return ()

        # Step 2: Find the required number of free blocks.
        # Stop scanning as soon as the request is satisfied.
        selected: list[int] = []

        for block_number in range(self.block_count):
            if not self.is_allocated(block_number):
                selected.append(block_number)

                if len(selected) == count:
                    break

        # Step 3: Apply the allocation only after selecting
        # all requested blocks.
        for block_number in selected:
            self._set_allocated(block_number)

        return tuple(selected)

    # ========================================================
    # 6. BLOCK RELEASE
    # ========================================================

    def release(self, blocks: Iterable[int]) -> None:
        """Release previously allocated data blocks.

        Every requested block must be valid, unique, and currently
        allocated before any allocation bit is cleared.

        Args:
            blocks: Iterable containing the blocks to release.

        Raises:
            TypeError: If a block number is not an integer.
            ValueError: If a block is invalid, duplicated, or free.
        """

        # Materialize the iterable once so that generators and
        # other single-use iterables can be safely validated.
        selected = tuple(blocks)

        # Step 1: Validate every block number.
        for block_number in selected:
            self._validate_block(block_number)

        # Step 2: Reject duplicate block references.
        if len(selected) != len(set(selected)):
            raise ValueError(
                "Duplicate block numbers are not allowed."
            )

        # Step 3: Verify that every requested block is allocated.
        for block_number in selected:
            if not self.is_allocated(block_number):
                raise ValueError(
                    f"Block {block_number} is already free."
                )

        # Step 4: Modify the bitmap only after the complete
        # release request has passed validation.
        for block_number in selected:
            self._set_free(block_number)

    # ========================================================
    # 7. BINARY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Return an immutable snapshot of the binary bitmap."""
        return bytes(self._data)

    @classmethod
    def from_bytes(cls, data: bytes) -> "BlockBitmap":
        """Restore a bitmap from its fixed-size binary representation.

        The restored bitmap owns its own mutable bytearray.
        """
        if not isinstance(data, bytes):
            raise TypeError("Bitmap data must be bytes.")

        if len(data) != BITMAP_SIZE:
            raise ValueError(
                f"Bitmap must contain exactly {BITMAP_SIZE} bytes."
            )

        bitmap = cls()

        # Copy the serialized allocation bits into the bitmap.
        bitmap._data[:] = data

        return bitmap

    # ========================================================
    # 8. VIRTUAL DISK INTEGRATION
    # ========================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Write the allocation bitmap to its reserved disk region."""

        # Validate the disk format before using its fixed offsets.
        Superblock.read_from(disk)

        disk.write(BITMAP_OFFSET, self.to_bytes())

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "BlockBitmap":
        """Load and validate the bitmap from a virtual disk."""

        # Ensure that the disk uses the expected ESINOS layout.
        Superblock.read_from(disk)

        data = disk.read(BITMAP_OFFSET, BITMAP_SIZE)

        return cls.from_bytes(data)
