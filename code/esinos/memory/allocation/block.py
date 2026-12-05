from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MemoryBlock:
    """
    Represent one contiguous physical memory block.

    start: first physical byte address
    size: number of bytes in the block
    pid: owning process, or None if the block is free

    Memory interval: [start, end)
    """

    start: int
    size: int
    pid: str | None = None

    def __post_init__(self) -> None:
        """Validate the block attributes."""

        # Step 1: Validate the start address
        if type(self.start) is not int:
            raise TypeError("start must be an integer")

        if self.start < 0:
            raise ValueError("start cannot be negative")

        # Step 2: Validate the block size
        if type(self.size) is not int:
            raise TypeError("size must be an integer")

        if self.size <= 0:
            raise ValueError("size must be positive")

        # Step 3: Validate the owning process
        if self.pid is not None:
            if not isinstance(self.pid, str):
                raise TypeError("pid must be a string or None")

            if not self.pid.strip():
                raise ValueError("pid cannot be empty")

    @property
    def end(self) -> int:
        """Return the exclusive ending address."""
        return self.start + self.size

    @property
    def is_free(self) -> bool:
        """Check whether this memory block is free."""
        return self.pid is None

    def contains(self, address: int) -> bool:
        """Check whether an address belongs to the block."""

        if type(address) is not int:
            raise TypeError("address must be an integer")

        return self.start <= address < self.end
