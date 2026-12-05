
"""Physical memory block model for the ESINOS memory manager.

This module defines the fundamental unit of contiguous memory
allocation.

Each memory block represents a continuous range of physical
addresses and is either free or assigned to a process.

Memory blocks are immutable to prevent accidental modifications
during allocation, deallocation, splitting, and merging.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass


# ============================================================
# PHYSICAL MEMORY BLOCK MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class MemoryBlock:
    """Represent a contiguous region of physical memory.

    Attributes:
        start: First physical byte address of the block.
        size: Total block size in bytes.
        pid: Owning process identifier, or None if the block is free.

    Address interval:
        [start, end)

    The starting address is inclusive.
    The ending address is exclusive.
    """

    start: int
    size: int
    pid: str | None = None

    # ========================================================
    # 1. BLOCK VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate the memory block attributes.

        A valid block must have a non-negative starting address,
        a strictly positive size, and a valid process identifier
        when allocated.

        Raises:
            TypeError: If an attribute has an invalid type.
            ValueError: If an attribute contains an invalid value.
        """

        # Validate the physical starting address.
        # Exact integer checks also reject boolean values.
        if type(self.start) is not int:
            raise TypeError("start must be an integer")

        if self.start < 0:
            raise ValueError("start cannot be negative")

        # Every memory block must occupy at least one byte.
        # Zero-sized and negative-sized blocks are invalid.
        if type(self.size) is not int:
            raise TypeError("size must be an integer")

        if self.size <= 0:
            raise ValueError("size must be positive")

        # None represents a free memory block.
        # Allocated blocks must have a non-empty process identifier.
        if self.pid is not None:
            if not isinstance(self.pid, str):
                raise TypeError("pid must be a string or None")

            if not self.pid.strip():
                raise ValueError("pid cannot be empty")

    # ========================================================
    # 2. COMPUTED PROPERTIES
    # ========================================================

    @property
    def end(self) -> int:
        """Return the exclusive ending address of the block.

        Formula:
            end = start + size

        The last valid byte address is end - 1.
        """
        return self.start + self.size

    @property
    def is_free(self) -> bool:
        """Return whether the block is available for allocation.

        A block is free when it has no owning process.
        """
        return self.pid is None

    # ========================================================
    # 3. ADDRESS MEMBERSHIP
    # ========================================================

    def contains(self, address: int) -> bool:
        """Check whether a physical address belongs to the block.

        Args:
            address: Physical byte address to inspect.

        Returns:
            True if start <= address < end, otherwise False.

        Raises:
            TypeError: If the address is not an integer.
        """
        if type(address) is not int:
            raise TypeError("address must be an integer")

        # The half-open interval prevents adjacent blocks
        # from sharing the same boundary address.
        return self.start <= address < self.end
