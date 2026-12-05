from esinos.memory.allocation.block import MemoryBlock


class MemoryManager:
    """
    Simulate contiguous physical memory allocation.

    Initial strategy: First Fit.
    Memory is represented by contiguous MemoryBlock objects.
    """

    def __init__(self, total_size: int) -> None:
        if type(total_size) is not int:
            raise TypeError(
                "total_size must be an integer"
            )

        if total_size <= 0:
            raise ValueError(
                "total_size must be positive"
            )

        self._total_size = total_size
        self._blocks: list[MemoryBlock] = [
            MemoryBlock(start=0, size=total_size)
        ]

    @property
    def total_size(self) -> int:
        return self._total_size

    @property
    def blocks(self) -> tuple[MemoryBlock, ...]:
        """Return a read-only snapshot of the blocks."""
        return tuple(self._blocks)

    @property
    def free_memory(self) -> int:
        return sum(
            block.size
            for block in self._blocks
            if block.is_free
        )

    @property
    def used_memory(self) -> int:
        return self.total_size - self.free_memory

    @property
    def largest_free_block(self) -> int:
        return max(
            (
                block.size
                for block in self._blocks
                if block.is_free
            ),
            default=0,
        )

    @property
    def external_fragmentation(self) -> int:
        """
        Free bytes outside the largest free block.

        This is a simple fragmentation indicator.
        """
        return (
            self.free_memory
            - self.largest_free_block
        )

    def _select_free_block_index(
        self,
        size: int,
        strategy: str,
    ) -> int | None:
        """Find a suitable free block using a fit strategy."""

        # Find all free blocks large enough
        candidates = [
            index
            for index, block in enumerate(self._blocks)
            if block.is_free and block.size >= size
        ]

        if not candidates:
            return None

        if strategy == "first_fit":
            # First suitable block in address order
            return candidates[0]

        if strategy == "best_fit":
            # Smallest suitable block
            return min(
                candidates,
                key=lambda index: (
                    self._blocks[index].size,
                    self._blocks[index].start,
                ),
            )

        if strategy == "worst_fit":
            # Largest suitable block
            return min(
                candidates,
                key=lambda index: (
                    -self._blocks[index].size,
                    self._blocks[index].start,
                ),
            )

        raise ValueError(
            f"unsupported allocation strategy: {strategy}"
        )


    def allocate(
        self,
        pid: str,
        size: int,
        strategy: str = "first_fit",
    ) -> MemoryBlock | None:
        """
        Allocate contiguous memory.

        Supported strategies:
        - first_fit
        - best_fit
        - worst_fit

        Returns the allocated block, or None
        if no suitable block exists.
        """

        # Step 1: Validate PID
        if not isinstance(pid, str):
            raise TypeError("pid must be a string")

        if not pid.strip():
            raise ValueError("pid cannot be empty")

        # Step 2: Validate requested size
        if type(size) is not int:
            raise TypeError("size must be an integer")

        if size <= 0:
            raise ValueError("size must be positive")

        # Step 3: Validate allocation strategy
        if type(strategy) is not str:
            raise TypeError("strategy must be a string")

        supported = (
            "first_fit",
            "best_fit",
            "worst_fit",
        )

        if strategy not in supported:
            raise ValueError(
                f"unsupported allocation strategy: {strategy}"
            )

        # Step 4: Prevent duplicate process allocation
        if any(
            block.pid == pid
            for block in self._blocks
        ):
            raise ValueError(
                f"process {pid} already owns memory"
            )

        # Step 5: Select a suitable free block
        index = self._select_free_block_index(
            size,
            strategy,
        )

        if index is None:
            return None

        free_block = self._blocks[index]

        # Step 6: Build the allocated block
        allocated = MemoryBlock(
            start=free_block.start,
            size=size,
            pid=pid,
        )

        replacement = [allocated]

        # Step 7: Preserve unused free space
        remaining = free_block.size - size

        if remaining > 0:
            replacement.append(
                MemoryBlock(
                    start=allocated.end,
                    size=remaining,
                )
            )

        # Step 8: Update memory layout
        self._blocks[index:index + 1] = replacement

        return allocated


    def release(self, pid: str) -> None:
        """Release all memory owned by one process."""

        if not isinstance(pid, str):
            raise TypeError("pid must be a string")

        if not pid.strip():
            raise ValueError("pid cannot be empty")

        for index, block in enumerate(self._blocks):

            if block.pid != pid:
                continue

            # Replace allocated block with a free block
            self._blocks[index] = MemoryBlock(
                start=block.start,
                size=block.size,
            )

            # Merge adjacent free blocks
            self._merge_free_blocks()
            return

        raise KeyError(
            f"process {pid} has no memory allocation"
        )

    def _merge_free_blocks(self) -> None:
        """Coalesce adjacent free memory blocks."""

        merged: list[MemoryBlock] = []

        for block in self._blocks:

            if (
                merged
                and merged[-1].is_free
                and block.is_free
            ):
                previous = merged.pop()

                merged.append(
                    MemoryBlock(
                        start=previous.start,
                        size=previous.size + block.size,
                    )
                )
            else:
                merged.append(block)

        self._blocks = merged
