
"""Contiguous physical memory management for ESINOS.

This module simulates dynamic partition allocation using three
classical operating system memory allocation strategies:

    First Fit:
        Select the first suitable free memory block.

    Best Fit:
        Select the smallest suitable free memory block.

    Worst Fit:
        Select the largest suitable free memory block.

The memory manager maintains an ordered collection of contiguous,
non-overlapping memory blocks.

Allocation may split a free block into smaller regions.
Deallocation merges adjacent free blocks to reduce external
fragmentation.
"""

# ============================================================
# IMPORTS
# ============================================================

from esinos.memory.allocation.block import MemoryBlock


# ============================================================
# ALLOCATION STRATEGIES
# ============================================================

SUPPORTED_STRATEGIES = (
    "first_fit",
    "best_fit",
    "worst_fit",
)


# ============================================================
# PHYSICAL MEMORY MANAGER
# ============================================================


class MemoryManager:
    """Simulate dynamic contiguous physical memory allocation.

    Memory is represented by an ordered list of MemoryBlock objects.

    The memory layout maintains the following invariants:

        - Memory blocks are ordered by physical address.
        - Blocks never overlap.
        - Blocks cover the entire simulated memory space.
        - Each allocated process owns exactly one contiguous block.
        - Adjacent free blocks are merged after deallocation.

    First Fit is used as the default allocation strategy.
    """

    def __init__(self, total_size: int) -> None:
        """Initialize the memory manager with an entirely free region.

        Args:
            total_size: Total physical memory capacity in bytes.

        Raises:
            TypeError: If the memory size is not an integer.
            ValueError: If the memory size is not positive.
        """
        if type(total_size) is not int:
            raise TypeError("total_size must be an integer")

        if total_size <= 0:
            raise ValueError("total_size must be positive")

        self._total_size = total_size

        # Initially, the entire physical memory is represented
        # by one free contiguous block starting at address zero.
        self._blocks: list[MemoryBlock] = [
            MemoryBlock(start=0, size=total_size)
        ]

    # ========================================================
    # 1. INPUT VALIDATION
    # ========================================================

    @staticmethod
    def _validate_pid(pid: str) -> None:
        """Ensure that a process identifier is a non-empty string."""
        if not isinstance(pid, str):
            raise TypeError("pid must be a string")

        if not pid.strip():
            raise ValueError("pid cannot be empty")

    @staticmethod
    def _validate_size(size: int) -> None:
        """Ensure that an allocation request has a positive size."""

        # Exact integer comparison also rejects boolean values.
        if type(size) is not int:
            raise TypeError("size must be an integer")

        if size <= 0:
            raise ValueError("size must be positive")

    @staticmethod
    def _validate_strategy(strategy: str) -> None:
        """Ensure that the requested allocation strategy is supported."""
        if type(strategy) is not str:
            raise TypeError("strategy must be a string")

        if strategy not in SUPPORTED_STRATEGIES:
            raise ValueError(
                f"unsupported allocation strategy: {strategy}"
            )

    # ========================================================
    # 2. MEMORY CONFIGURATION
    # ========================================================

    @property
    def total_size(self) -> int:
        """Return the total physical memory capacity in bytes."""
        return self._total_size

    @property
    def blocks(self) -> tuple[MemoryBlock, ...]:
        """Return an immutable snapshot of the current memory layout.

        Returning a tuple prevents callers from directly modifying
        the internal collection of memory blocks.
        """
        return tuple(self._blocks)

    # ========================================================
    # 3. MEMORY STATISTICS
    # ========================================================

    @property
    def free_memory(self) -> int:
        """Return the total number of unallocated memory bytes."""
        return sum(
            block.size
            for block in self._blocks
            if block.is_free
        )

    @property
    def used_memory(self) -> int:
        """Return the total amount of memory assigned to processes."""
        return self.total_size - self.free_memory

    @property
    def largest_free_block(self) -> int:
        """Return the size of the largest contiguous free region.

        Returns zero when no free memory block exists.
        """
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
        """Return free memory located outside the largest free block.

        Formula:
            fragmentation = free memory - largest free block

        This is a simple indicator of external fragmentation,
        rather than a direct measure of every possible allocation
        failure.
        """
        return self.free_memory - self.largest_free_block

    # ========================================================
    # 4. ALLOCATION STRATEGY SELECTION
    # ========================================================

    def _select_free_block_index(
        self,
        size: int,
        strategy: str,
    ) -> int | None:
        """Select a suitable free block using the requested strategy.

        A candidate must be free and large enough to satisfy the
        requested memory allocation.

        Best Fit and Worst Fit resolve equal-sized candidates
        by selecting the block with the lowest physical address.

        Returns:
            Index of the selected free block, or None if no
            suitable block exists.
        """

        # Generate suitable candidates without constructing
        # a complete intermediate list.
        candidates = (
            index
            for index, block in enumerate(self._blocks)
            if block.is_free and block.size >= size
        )

        # Preserve the original behavior when no candidate exists.
        first_candidate = next(candidates, None)

        if first_candidate is None:
            return None

        # ----------------------------------------------------
        # First Fit
        # ----------------------------------------------------

        # Memory blocks are already ordered by physical address.
        # Stop at the first suitable block.
        if strategy == "first_fit":
            return first_candidate

        # ----------------------------------------------------
        # Best Fit and Worst Fit
        # ----------------------------------------------------

        # Determine whether smaller or larger blocks are preferred.
        if strategy == "best_fit":
            direction = 1
        elif strategy == "worst_fit":
            direction = -1
        else:
            raise ValueError(
                f"unsupported allocation strategy: {strategy}"
            )

        # A positive direction selects the smallest block.
        # A negative direction selects the largest block.
        #
        # The starting address provides deterministic tie-breaking.
        def selection_key(index: int) -> tuple[int, int]:
            block = self._blocks[index]
            return direction * block.size, block.start

        selected_index = first_candidate
        selected_key = selection_key(selected_index)

        # Inspect the remaining suitable blocks and retain
        # the candidate with the best selection key.
        for index in candidates:
            candidate_key = selection_key(index)

            if candidate_key < selected_key:
                selected_index = index
                selected_key = candidate_key

        return selected_index

    # ========================================================
    # 5. CONTIGUOUS MEMORY ALLOCATION
    # ========================================================

    def allocate(
        self,
        pid: str,
        size: int,
        strategy: str = "first_fit",
    ) -> MemoryBlock | None:
        """Allocate a contiguous memory region to a process.

        Each process may own only one memory block.

        If the selected free region is larger than the requested
        size, it is split into an allocated block and a remaining
        free block.

        Args:
            pid: Identifier of the requesting process.
            size: Requested memory capacity in bytes.
            strategy: Memory allocation strategy.

        Returns:
            The allocated MemoryBlock, or None if no suitable
            contiguous free region exists.

        Raises:
            TypeError: If an argument has an invalid type.
            ValueError: If an argument is invalid or the process
                already owns memory.
        """

        # Step 1: Validate the complete allocation request.
        self._validate_pid(pid)
        self._validate_size(size)
        self._validate_strategy(strategy)

        # Step 2: Prevent a process from owning multiple blocks.
        if any(block.pid == pid for block in self._blocks):
            raise ValueError(f"process {pid} already owns memory")

        # Step 3: Find a suitable contiguous free region.
        index = self._select_free_block_index(size, strategy)

        # Allocation may fail even when the total free memory
        # is sufficient, due to external fragmentation.
        if index is None:
            return None

        free_block = self._blocks[index]

        # Step 4: Create the allocated block at the beginning
        # of the selected free region.
        allocated = MemoryBlock(
            start=free_block.start,
            size=size,
            pid=pid,
        )

        replacement = [allocated]

        # Step 5: Preserve the unused portion of the free block.
        remaining_size = free_block.size - size

        if remaining_size > 0:
            replacement.append(
                MemoryBlock(
                    start=allocated.end,
                    size=remaining_size,
                )
            )

        # Step 6: Replace the original free block with the newly
        # allocated region and its optional free remainder.
        #
        # Slice assignment preserves the physical address order.
        self._blocks[index : index + 1] = replacement

        return allocated

    # ========================================================
    # 6. MEMORY DEALLOCATION
    # ========================================================

    def release(self, pid: str) -> None:
        """Release the contiguous memory block owned by a process.

        After deallocation, neighboring free regions are merged
        to restore the largest possible contiguous free blocks.

        Args:
            pid: Identifier of the process releasing its memory.

        Raises:
            TypeError: If the PID is not a string.
            ValueError: If the PID is empty.
            KeyError: If the process owns no memory.
        """
        self._validate_pid(pid)

        for index, block in enumerate(self._blocks):
            if block.pid != pid:
                continue

            # Replace the allocated block with a free block
            # while preserving its original physical boundaries.
            self._blocks[index] = MemoryBlock(
                start=block.start,
                size=block.size,
            )

            # Coalesce adjacent free regions after deallocation.
            self._merge_free_blocks()

            return

        raise KeyError(f"process {pid} has no memory allocation")

    # ========================================================
    # 7. FREE BLOCK COALESCING
    # ========================================================

    def _merge_free_blocks(self) -> None:
        """Merge neighboring free memory blocks.

        This operation reduces external fragmentation by combining
        adjacent free regions without relocating allocated processes.

        A single traversal is sufficient because the memory layout
        is maintained in ascending physical address order.
        """
        merged: list[MemoryBlock] = []

        for block in self._blocks:

            # Merge the current block with the preceding region
            # only when both blocks are free.
            if merged and merged[-1].is_free and block.is_free:
                previous = merged[-1]

                # Replace the preceding free block with one larger
                # region covering both contiguous blocks.
                merged[-1] = MemoryBlock(
                    start=previous.start,
                    size=previous.size + block.size,
                )

            else:
                # Allocated blocks and isolated free blocks
                # retain their original positions.
                merged.append(block)

        self._blocks = merged
