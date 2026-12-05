
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.metadata.inode import Inode

from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_SIZE
from esinos.filesystem.storage.superblock import Superblock


class InodeTable:
    """Manage the fixed-size ESINOS inode table."""

    def __init__(self) -> None:
        self._entries = [
            Inode(number)
            for number in range(INODE_COUNT)
        ]

    # ==================================================
    # VALIDATION
    # ==================================================

    @staticmethod
    def _validate_number(inode_number: int) -> None:
        if type(inode_number) is not int:
            raise TypeError(
                "Inode number must be an integer."
            )

        if not 0 <= inode_number < INODE_COUNT:
            raise ValueError(
                "Inode number is outside table boundaries."
            )

    def _validate_block_ownership(
        self,
        candidate: Inode,
    ) -> None:
        """Prevent different inodes from sharing blocks."""

        candidate_blocks = set(candidate.blocks)

        for inode in self._entries:
            if inode.is_free:
                continue

            if inode.inode_number == candidate.inode_number:
                continue

            conflicts = candidate_blocks.intersection(
                inode.blocks
            )

            if conflicts:
                raise ValueError(
                    f"Blocks already owned by inode "
                    f"{inode.inode_number}: "
                    f"{sorted(conflicts)}."
                )

    # ==================================================
    # PROPERTIES
    # ==================================================

    @property
    def inode_count(self) -> int:
        return INODE_COUNT

    @property
    def entries(self) -> tuple[Inode, ...]:
        """Return an immutable table snapshot."""
        return tuple(self._entries)

    @property
    def allocated_inodes(self) -> tuple[Inode, ...]:
        return tuple(
            inode
            for inode in self._entries
            if inode.allocated
        )

    @property
    def free_inode_numbers(self) -> tuple[int, ...]:
        return tuple(
            inode.inode_number
            for inode in self._entries
            if inode.is_free
        )

    @property
    def used_count(self) -> int:
        return len(self.allocated_inodes)

    @property
    def free_count(self) -> int:
        return self.inode_count - self.used_count

    @property
    def is_full(self) -> bool:
        return self.free_count == 0

    @property
    def utilization(self) -> float:
        return self.used_count / self.inode_count * 100

    @property
    def total_file_size(self) -> int:
        return sum(
            inode.size
            for inode in self.allocated_inodes
        )

    @property
    def total_allocated_space(self) -> int:
        return sum(
            inode.allocated_space
            for inode in self.allocated_inodes
        )

    @property
    def total_internal_fragmentation(self) -> int:
        return (
            self.total_allocated_space
            - self.total_file_size
        )

    # ==================================================
    # INODE LOOKUP
    # ==================================================

    def get_inode(self, inode_number: int) -> Inode:
        """Return an inode by its table index."""

        self._validate_number(inode_number)

        return self._entries[inode_number]

    # ==================================================
    # INODE ALLOCATION
    # ==================================================

    def allocate(
        self,
        size: int = 0,
        blocks: tuple[int, ...] = (),
    ) -> Inode:
        """Allocate the lowest-numbered free inode."""

        free_numbers = self.free_inode_numbers

        if not free_numbers:
            raise ValueError(
                "No free inode available."
            )

        inode_number = free_numbers[0]

        candidate = Inode(
            inode_number=inode_number,
            allocated=True,
            size=size,
            blocks=blocks,
        )

        self._validate_block_ownership(candidate)

        self._entries[inode_number] = candidate

        return candidate

    # ==================================================
    # INODE UPDATE
    # ==================================================

    def update(self, inode: Inode) -> None:
        """Replace the metadata of an allocated inode."""

        if not isinstance(inode, Inode):
            raise TypeError(
                "Expected an Inode instance."
            )

        current = self.get_inode(inode.inode_number)

        if current.is_free:
            raise ValueError(
                "Cannot update a free inode."
            )

        if inode.is_free:
            raise ValueError(
                "Use release() to free an inode."
            )

        self._validate_block_ownership(inode)

        self._entries[inode.inode_number] = inode

    # ==================================================
    # INODE RELEASE
    # ==================================================

    def release(self, inode_number: int) -> Inode:
        """Free an inode and return its previous metadata."""

        inode = self.get_inode(inode_number)

        if inode.is_free:
            raise ValueError(
                f"Inode {inode_number} is already free."
            )

        self._entries[inode_number] = Inode(
            inode_number
        )

        return inode

    # ==================================================
    # SERIALIZATION
    # ==================================================

    def to_bytes(self) -> bytes:
        """Serialize the complete 1024-byte inode table."""

        return b"".join(
            inode.to_bytes()
            for inode in self._entries
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "InodeTable":
        """Deserialize and validate the complete table."""

        if not isinstance(data, bytes):
            raise TypeError(
                "Inode table data must be bytes."
            )

        if len(data) != INODE_TABLE_SIZE:
            raise ValueError(
                f"Inode table must contain exactly "
                f"{INODE_TABLE_SIZE} bytes."
            )

        table = cls()

        for inode_number in range(INODE_COUNT):
            start = inode_number * INODE_SIZE
            end = start + INODE_SIZE

            inode = Inode.from_bytes(
                inode_number,
                data[start:end],
            )

            table._validate_block_ownership(inode)

            table._entries[inode_number] = inode

        return table

    # ==================================================
    # DISK INTEGRATION
    # ==================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Persist the inode table on an ESINOS disk."""

        Superblock.read_from(disk)

        disk.write(
            INODE_TABLE_OFFSET,
            self.to_bytes(),
        )

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "InodeTable":
        """Load and validate the inode table from disk."""

        Superblock.read_from(disk)

        data = disk.read(
            INODE_TABLE_OFFSET,
            INODE_TABLE_SIZE,
        )

        return cls.from_bytes(data)
