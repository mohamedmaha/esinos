
"""File system statistics and storage utilization metrics.

This module provides an immutable snapshot of inode usage, block
allocation, storage capacity, and internal fragmentation.

All derived statistics are calculated from three fundamental values:
the number of files, the number of allocated blocks, and the amount
of useful file data.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass

from esinos.filesystem.storage.superblock import (
    BLOCK_SIZE,
    DATA_BLOCK_COUNT,
    DATA_OFFSET,
    DATA_SIZE,
    DIRECT_POINTERS,
    DISK_SIZE,
    INODE_COUNT,
)


# ============================================================
# FILE SYSTEM STATISTICS MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class FileSystemStatistics:
    """Represent an immutable snapshot of file system statistics.

    Attributes:
        file_count: Number of existing files, including empty files.
        used_blocks: Number of allocated data blocks.
        useful_data: Total number of bytes occupied by file contents.

    All storage sizes are expressed in bytes.
    All utilization and efficiency rates are expressed as percentages.
    """

    file_count: int
    used_blocks: int
    useful_data: int

    # ========================================================
    # 1. STATISTICS VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Ensure that the statistics describe a possible disk state.

        Validation is performed automatically after initialization
        to prevent inconsistent or impossible storage statistics.

        Raises:
            TypeError: If a statistic is not an integer.
            ValueError: If the values violate file system constraints.
        """

        # Reject non-integer values, including boolean values.
        # bool is a subclass of int in Python.
        values = (
            self.file_count,
            self.used_blocks,
            self.useful_data,
        )

        if any(type(value) is not int for value in values):
            raise TypeError("Statistics must contain integers.")

        # Each file requires exactly one allocated inode.
        if not 0 <= self.file_count <= INODE_COUNT:
            raise ValueError("Invalid file count.")

        # Allocated blocks cannot exceed physical data block capacity.
        if not 0 <= self.used_blocks <= DATA_BLOCK_COUNT:
            raise ValueError("Invalid used block count.")

        # Each inode can reference at most DIRECT_POINTERS data blocks.
        maximum_file_blocks = self.file_count * DIRECT_POINTERS

        if self.used_blocks > maximum_file_blocks:
            raise ValueError("Block count exceeds file capacity.")

        # Useful file contents cannot exceed the allocated block space.
        if not 0 <= self.useful_data <= self.allocated_space:
            raise ValueError("Invalid useful data size.")

        # Only non-empty files require data blocks.
        # Their number cannot exceed either the file or block count.
        maximum_non_empty_files = min(
            self.file_count,
            self.used_blocks,
        )

        # Each non-empty file can waste at most BLOCK_SIZE - 1 bytes
        # in its final allocated block.
        maximum_fragmentation = (
            maximum_non_empty_files * (BLOCK_SIZE - 1)
        )

        if self.internal_fragmentation > maximum_fragmentation:
            raise ValueError("Invalid internal fragmentation.")

    # ========================================================
    # 2. DISK CONFIGURATION
    # ========================================================

    @property
    def disk_size(self) -> int:
        """Return the total size of the virtual disk in bytes."""
        return DISK_SIZE

    @property
    def metadata_size(self) -> int:
        """Return the space reserved for file system metadata.

        The metadata region extends from the beginning of the disk
        to the beginning of the data block area.
        """
        return DATA_OFFSET

    @property
    def data_capacity(self) -> int:
        """Return the total capacity available for file data."""
        return DATA_SIZE

    @property
    def block_size(self) -> int:
        """Return the fixed size of a data block in bytes."""
        return BLOCK_SIZE

    @property
    def total_blocks(self) -> int:
        """Return the total number of available data blocks."""
        return DATA_BLOCK_COUNT

    @property
    def total_inodes(self) -> int:
        """Return the total number of inode slots."""
        return INODE_COUNT

    # ========================================================
    # 3. INODE STATISTICS
    # ========================================================

    @property
    def used_inodes(self) -> int:
        """Return the number of allocated inodes.

        ESINOS assigns one inode to each existing file,
        including files with no data.
        """
        return self.file_count

    @property
    def free_inodes(self) -> int:
        """Return the number of available inode slots."""
        return self.total_inodes - self.used_inodes

    @property
    def inode_utilization(self) -> float:
        """Return the percentage of occupied inode slots."""
        return self.used_inodes / self.total_inodes * 100

    @property
    def inode_table_full(self) -> bool:
        """Return whether all inode slots are occupied.

        A full inode table prevents the creation of additional
        files, even when free data blocks remain available.
        """
        return self.free_inodes == 0

    # ========================================================
    # 4. BLOCK ALLOCATION STATISTICS
    # ========================================================

    @property
    def free_blocks(self) -> int:
        """Return the number of unallocated data blocks."""
        return self.total_blocks - self.used_blocks

    @property
    def block_utilization(self) -> float:
        """Return the percentage of allocated data blocks."""
        return self.used_blocks / self.total_blocks * 100

    @property
    def data_area_full(self) -> bool:
        """Return whether all data blocks are allocated."""
        return self.free_blocks == 0

    # ========================================================
    # 5. STORAGE CAPACITY STATISTICS
    # ========================================================

    @property
    def allocated_space(self) -> int:
        """Return the total space occupied by allocated data blocks.

        Includes useful file contents and unused block padding.
        """
        return self.used_blocks * self.block_size

    @property
    def free_space(self) -> int:
        """Return the space available in unallocated data blocks."""
        return self.data_capacity - self.allocated_space

    @property
    def internal_fragmentation(self) -> int:
        """Return the total unused space inside allocated blocks.

        Internal fragmentation occurs when file contents do not
        completely occupy their allocated data blocks.

        Formula:
            fragmentation = allocated space - useful data
        """
        return self.allocated_space - self.useful_data

    # ========================================================
    # 6. STORAGE EFFICIENCY METRICS
    # ========================================================

    @property
    def storage_efficiency(self) -> float:
        """Return the percentage of allocated space containing data.

        Formula:
            efficiency = useful data / allocated space * 100

        Returns 0.0 when no data blocks are allocated.
        """

        # Avoid division by zero when the data area is empty.
        if self.allocated_space == 0:
            return 0.0

        return self.useful_data / self.allocated_space * 100

    @property
    def fragmentation_rate(self) -> float:
        """Return the percentage of allocated space that is unused.

        Formula:
            rate = internal fragmentation / allocated space * 100

        Returns 0.0 when no data blocks are allocated.
        """
        if self.allocated_space == 0:
            return 0.0

        return (
            self.internal_fragmentation / self.allocated_space * 100
        )

    @property
    def data_utilization(self) -> float:
        """Return the percentage of data capacity storing useful data.

        Unlike block utilization, this metric excludes unused padding
        inside allocated blocks.
        """
        return self.useful_data / self.data_capacity * 100
