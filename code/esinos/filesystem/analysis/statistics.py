
from dataclasses import dataclass

from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import DIRECT_POINTERS
from esinos.filesystem.storage.superblock import DATA_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import DISK_SIZE


@dataclass(frozen=True, slots=True)
class FileSystemStatistics:
    """Immutable snapshot of file system statistics."""

    file_count: int
    used_blocks: int
    useful_data: int

    # ==============================================
    # VALIDATION
    # ==============================================

    def __post_init__(self) -> None:
        values = (
            self.file_count,
            self.used_blocks,
            self.useful_data,
        )

        if any(type(value) is not int for value in values):
            raise TypeError("Statistics must contain integers.")

        if not 0 <= self.file_count <= INODE_COUNT:
            raise ValueError("Invalid file count.")

        if not 0 <= self.used_blocks <= DATA_BLOCK_COUNT:
            raise ValueError("Invalid used block count.")

        if self.used_blocks > self.file_count * DIRECT_POINTERS:
            raise ValueError("Block count exceeds file capacity.")

        if not 0 <= self.useful_data <= self.allocated_space:
            raise ValueError("Invalid useful data size.")

        # Each non-empty file can waste at most 63 bytes.
        maximum_non_empty_files = min(
            self.file_count,
            self.used_blocks,
        )

        maximum_fragmentation = (
            maximum_non_empty_files * (BLOCK_SIZE - 1)
        )

        if self.internal_fragmentation > maximum_fragmentation:
            raise ValueError("Invalid internal fragmentation.")

    # ==============================================
    # DISK CONFIGURATION
    # ==============================================

    @property
    def disk_size(self) -> int:
        return DISK_SIZE

    @property
    def metadata_size(self) -> int:
        return DATA_OFFSET

    @property
    def data_capacity(self) -> int:
        return DATA_SIZE

    @property
    def block_size(self) -> int:
        return BLOCK_SIZE

    @property
    def total_blocks(self) -> int:
        return DATA_BLOCK_COUNT

    @property
    def total_inodes(self) -> int:
        return INODE_COUNT

    # ==============================================
    # INODE STATISTICS
    # ==============================================

    @property
    def used_inodes(self) -> int:
        return self.file_count

    @property
    def free_inodes(self) -> int:
        return self.total_inodes - self.used_inodes

    @property
    def inode_utilization(self) -> float:
        return self.used_inodes / self.total_inodes * 100

    @property
    def inode_table_full(self) -> bool:
        return self.free_inodes == 0

    # ==============================================
    # BLOCK STATISTICS
    # ==============================================

    @property
    def free_blocks(self) -> int:
        return self.total_blocks - self.used_blocks

    @property
    def block_utilization(self) -> float:
        return self.used_blocks / self.total_blocks * 100

    @property
    def data_area_full(self) -> bool:
        return self.free_blocks == 0

    # ==============================================
    # STORAGE STATISTICS
    # ==============================================

    @property
    def allocated_space(self) -> int:
        return self.used_blocks * self.block_size

    @property
    def free_space(self) -> int:
        return self.data_capacity - self.allocated_space

    @property
    def internal_fragmentation(self) -> int:
        return self.allocated_space - self.useful_data

    @property
    def storage_efficiency(self) -> float:
        if self.allocated_space == 0:
            return 0.0

        return self.useful_data / self.allocated_space * 100

    @property
    def fragmentation_rate(self) -> float:
        if self.allocated_space == 0:
            return 0.0

        return (
            self.internal_fragmentation
            / self.allocated_space
            * 100
        )

    @property
    def data_utilization(self) -> float:
        return self.useful_data / self.data_capacity * 100
