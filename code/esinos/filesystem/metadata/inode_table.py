
"""Inode table management for the ESINOS file system.

This module manages inode allocation, metadata updates, inode release,
block ownership validation, and binary persistence.

The inode table contains a fixed number of slots. Each slot represents
either an allocated inode describing an existing file or a free inode
available for future allocation.

Different allocated inodes must never reference the same data block.
"""

# ============================================================
# IMPORTS
# ============================================================

from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.superblock import (
    INODE_COUNT,
    INODE_SIZE,
    INODE_TABLE_OFFSET,
    INODE_TABLE_SIZE,
    Superblock,
)


# ============================================================
# INODE TABLE MANAGER
# ============================================================


class InodeTable:
    """Manage the fixed-size inode table of ESINOS.

    Responsibilities:
        - Allocate the lowest-numbered available inode.
        - Update existing inode metadata.
        - Release allocated inodes.
        - Prevent conflicting data block ownership.
        - Calculate inode and storage statistics.
        - Serialize and restore the complete inode table.

    Each inode is stored at the table index corresponding to
    its inode number.
    """

    def __init__(self) -> None:
        """Initialize the inode table with free inode records."""

        # Each slot contains a distinct inode with its own number.
        self._entries: list[Inode] = [
            Inode(inode_number)
            for inode_number in range(INODE_COUNT)
        ]

    # ========================================================
    # 1. INODE VALIDATION
    # ========================================================

    @staticmethod
    def _validate_number(inode_number: int) -> None:
        """Ensure that an inode number identifies a valid table slot.

        Boolean values are rejected because inode numbers must
        be actual integers.

        Raises:
            TypeError: If the inode number is not an integer.
            ValueError: If the inode number is outside the table.
        """
        if type(inode_number) is not int:
            raise TypeError("Inode number must be an integer.")

        if not 0 <= inode_number < INODE_COUNT:
            raise ValueError(
                "Inode number is outside table boundaries."
            )

    def _validate_block_ownership(self, candidate: Inode) -> None:
        """Ensure that the candidate inode owns no conflicting blocks.

        Every allocated data block must belong to at most one inode.

        During an inode update, the original inode is excluded
        from the comparison because retaining its existing blocks
        is permitted.
        """
        candidate_blocks = set(candidate.blocks)

        # Empty files and free inodes have no blocks to compare.
        if not candidate_blocks:
            return

        for inode in self._entries:

            # Free inodes do not own data blocks.
            # The candidate's own slot is excluded during updates.
            if (
                inode.is_free
                or inode.inode_number == candidate.inode_number
            ):
                continue

            # Find blocks referenced by both inodes.
            conflicts = candidate_blocks.intersection(inode.blocks)

            if conflicts:
                raise ValueError(
                    f"Blocks already owned by inode "
                    f"{inode.inode_number}: "
                    f"{sorted(conflicts)}."
                )

    # ========================================================
    # 2. TABLE CONFIGURATION AND SNAPSHOTS
    # ========================================================

    @property
    def inode_count(self) -> int:
        """Return the total number of inode slots."""
        return INODE_COUNT

    @property
    def entries(self) -> tuple[Inode, ...]:
        """Return an immutable snapshot of every inode record."""
        return tuple(self._entries)

    @property
    def allocated_inodes(self) -> tuple[Inode, ...]:
        """Return all allocated inodes in table order."""
        return tuple(
            inode for inode in self._entries
            if inode.allocated
        )

    @property
    def free_inode_numbers(self) -> tuple[int, ...]:
        """Return the numbers of all available inode slots."""
        return tuple(
            inode.inode_number
            for inode in self._entries
            if inode.is_free
        )

    # ========================================================
    # 3. INODE UTILIZATION STATISTICS
    # ========================================================

    @property
    def used_count(self) -> int:
        """Return the number of allocated inodes.

        Empty files are included because they still require
        an inode even when they occupy no data blocks.
        """
        return sum(
            inode.allocated for inode in self._entries
        )

    @property
    def free_count(self) -> int:
        """Return the number of available inode slots."""
        return self.inode_count - self.used_count

    @property
    def is_full(self) -> bool:
        """Return whether all inode slots are occupied."""
        return self.free_count == 0

    @property
    def utilization(self) -> float:
        """Return the percentage of allocated inode slots."""
        return self.used_count / self.inode_count * 100

    # ========================================================
    # 4. STORAGE STATISTICS
    # ========================================================

    @property
    def total_file_size(self) -> int:
        """Return the total amount of useful file data in bytes."""
        return sum(
            inode.size
            for inode in self._entries
            if inode.allocated
        )

    @property
    def total_allocated_space(self) -> int:
        """Return the total space occupied by allocated data blocks.

        This includes useful file contents and unused padding
        inside the final block of each non-empty file.
        """
        return sum(
            inode.allocated_space
            for inode in self._entries
            if inode.allocated
        )

    @property
    def total_internal_fragmentation(self) -> int:
        """Return the unused space inside allocated data blocks.

        Formula:
            fragmentation = allocated space - useful data
        """
        return self.total_allocated_space - self.total_file_size

    # ========================================================
    # 5. INODE LOOKUP
    # ========================================================

    def get_inode(self, inode_number: int) -> Inode:
        """Return an inode using its table index.

        Both allocated and free inode records can be inspected.
        """
        self._validate_number(inode_number)

        return self._entries[inode_number]

    # ========================================================
    # 6. INODE ALLOCATION
    # ========================================================

    def allocate(
        self,
        size: int = 0,
        blocks: tuple[int, ...] = (),
    ) -> Inode:
        """Allocate the lowest-numbered available inode.

        Args:
            size: File content size in bytes.
            blocks: Ordered tuple of direct data block pointers.

        Returns:
            The newly allocated inode.

        Raises:
            ValueError: If no free inode is available or the
                requested metadata violates allocation constraints.
        """

        # Search in table order to preserve the lowest-numbered
        # free inode allocation policy.
        free_inode = next(
            (
                inode for inode in self._entries
                if inode.is_free
            ),
            None,
        )

        if free_inode is None:
            raise ValueError("No free inode available.")

        inode_number = free_inode.inode_number

        # Construct and validate the candidate before modifying
        # the current inode table.
        candidate = Inode(
            inode_number=inode_number,
            allocated=True,
            size=size,
            blocks=blocks,
        )

        # Ensure that no other inode owns the requested blocks.
        self._validate_block_ownership(candidate)

        # Publish the validated inode in its corresponding slot.
        self._entries[inode_number] = candidate

        return candidate

    # ========================================================
    # 7. INODE UPDATE
    # ========================================================

    def update(self, inode: Inode) -> None:
        """Replace the metadata of an existing allocated inode.

        The inode number remains unchanged. Only allocated inodes
        can be updated through this method.

        Inode allocation and release must be performed using
        allocate() and release(), respectively.
        """
        if not isinstance(inode, Inode):
            raise TypeError("Expected an Inode instance.")

        current = self.get_inode(inode.inode_number)

        # An update cannot turn a free slot into an allocated inode.
        if current.is_free:
            raise ValueError("Cannot update a free inode.")

        # Releasing an inode is a separate operation.
        if inode.is_free:
            raise ValueError("Use release() to free an inode.")

        # Existing blocks may be retained, but newly assigned
        # blocks must not belong to another inode.
        self._validate_block_ownership(inode)

        self._entries[inode.inode_number] = inode

    # ========================================================
    # 8. INODE RELEASE
    # ========================================================

    def release(self, inode_number: int) -> Inode:
        """Release an allocated inode and return its previous metadata.

        This operation resets only the inode record. Data block
        clearing, bitmap updates, and directory entry removal
        are coordinated separately by the FileSystem engine.
        """
        inode = self.get_inode(inode_number)

        # Prevent the same inode from being released twice.
        if inode.is_free:
            raise ValueError(
                f"Inode {inode_number} is already free."
            )

        # Restore the canonical empty inode while preserving
        # the identity of the corresponding table slot.
        self._entries[inode_number] = Inode(inode_number)

        # Return the original metadata for resource inspection.
        return inode

    # ========================================================
    # 9. BINARY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Serialize the complete inode table into a binary region.

        All inode records are included, including free inodes,
        to preserve the fixed-size disk layout.

        The resulting size is INODE_COUNT * INODE_SIZE bytes.
        """
        return b"".join(
            inode.to_bytes() for inode in self._entries
        )

    # ========================================================
    # 10. BINARY DESERIALIZATION
    # ========================================================

    @classmethod
    def from_bytes(cls, data: bytes) -> "InodeTable":
        """Restore and validate a complete binary inode table.

        Validation ensures that:
            - The binary region has the expected size.
            - Every inode record is structurally valid.
            - Each inode occupies its corresponding table slot.
            - Different inodes do not share data blocks.
        """
        if not isinstance(data, bytes):
            raise TypeError("Inode table data must be bytes.")

        if len(data) != INODE_TABLE_SIZE:
            raise ValueError(
                f"Inode table must contain exactly "
                f"{INODE_TABLE_SIZE} bytes."
            )

        table = cls()

        # Decode every inode using its fixed position in the table.
        for inode_number in range(INODE_COUNT):
            start = inode_number * INODE_SIZE
            end = start + INODE_SIZE

            inode = Inode.from_bytes(
                inode_number,
                data[start:end],
            )

            # Previously restored inodes are already stored in
            # the table, allowing shared blocks to be detected.
            table._validate_block_ownership(inode)

            table._entries[inode_number] = inode

        return table

    # ========================================================
    # 11. VIRTUAL DISK INTEGRATION
    # ========================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Write the complete inode table to its disk region."""

        # Validate the disk format before using fixed offsets.
        Superblock.read_from(disk)

        disk.write(INODE_TABLE_OFFSET, self.to_bytes())

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "InodeTable":
        """Load and validate the inode table from a virtual disk."""

        # Ensure that the disk uses the expected ESINOS layout.
        Superblock.read_from(disk)

        data = disk.read(
            INODE_TABLE_OFFSET,
            INODE_TABLE_SIZE,
        )

        return cls.from_bytes(data)
