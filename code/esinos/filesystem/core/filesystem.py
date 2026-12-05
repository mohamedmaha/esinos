
from dataclasses import dataclass
from pathlib import Path

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.inode import required_blocks
from esinos.filesystem.metadata.inode_table import InodeTable
from esinos.filesystem.analysis.statistics import FileSystemStatistics
from esinos.filesystem.storage.persistence import create_image
from esinos.filesystem.storage.persistence import replace_image
from esinos.filesystem.metadata.directory import DirectoryEntry
from esinos.filesystem.metadata.directory import RootDirectory
from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import SUPERBLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import DISK_SIZE


@dataclass
class _FileSystemState:
    """Internal snapshot of a virtual disk image."""

    superblock: Superblock
    bitmap: BlockBitmap
    inode_table: InodeTable
    directory: RootDirectory
    image: bytes


class FileSystem:
    """Persistent inode-based ESINOS file system."""

    def __init__(self, disk: VirtualDisk) -> None:
        if not isinstance(disk, VirtualDisk):
            raise TypeError("disk must be a VirtualDisk.")

        self._disk = disk
        self._load_state()

    # ==============================================
    # INITIALIZATION
    # ==============================================

    @classmethod
    def create(cls, path: str | Path) -> "FileSystem":
        """Atomically create a new empty file system."""

        image = (
            Superblock().to_bytes()
            + bytes(DISK_SIZE - SUPERBLOCK_SIZE)
        )

        cls._decode_state(image)

        create_image(path, image)

        return cls.open(path)

    @classmethod
    def open(cls, path: str | Path) -> "FileSystem":
        """Open and validate an existing file system."""

        disk = VirtualDisk.open(
            path,
            expected_size=DISK_SIZE,
        )

        return cls(disk)

    # ==============================================
    # PROPERTIES
    # ==============================================

    @property
    def path(self) -> Path:
        return self._disk.path

    @property
    def superblock(self) -> Superblock:
        return self._load_state().superblock

    @property
    def file_count(self) -> int:
        return self._load_state().directory.file_count

    # ==============================================
    # DISK STATE DECODING
    # ==============================================

    @classmethod
    def _decode_state(
        cls,
        image: bytes,
    ) -> _FileSystemState:
        """Decode and validate a complete disk image."""

        if len(image) != DISK_SIZE:
            raise ValueError("Invalid file system disk size.")

        superblock = Superblock.from_bytes(
            image[:SUPERBLOCK_SIZE]
        )

        bitmap = BlockBitmap.from_bytes(
            image[BITMAP_OFFSET:BITMAP_OFFSET + BITMAP_SIZE]
        )

        inode_table = InodeTable.from_bytes(
            image[
                INODE_TABLE_OFFSET:
                INODE_TABLE_OFFSET + INODE_TABLE_SIZE
            ]
        )

        directory = RootDirectory.from_bytes(
            image[
                DIRECTORY_OFFSET:
                DIRECTORY_OFFSET + DIRECTORY_SIZE
            ]
        )

        state = _FileSystemState(
            superblock=superblock,
            bitmap=bitmap,
            inode_table=inode_table,
            directory=directory,
            image=image,
        )

        cls._validate_state(state)

        return state

    def _load_state(self) -> _FileSystemState:
        """Read and validate the latest disk snapshot."""

        if self._disk.size != DISK_SIZE:
            raise ValueError("Invalid file system disk size.")

        image = self._disk.read(0, DISK_SIZE)

        return self._decode_state(image)

    # ==============================================
    # METADATA CONSISTENCY
    # ==============================================

    @staticmethod
    def _validate_state(state: _FileSystemState) -> None:
        """Verify relationships between metadata regions."""

        active_inodes = {
            inode.inode_number
            for inode in state.inode_table.allocated_inodes
        }

        directory_inodes = {
            entry.inode_number
            for entry in state.directory.entries
        }

        if active_inodes != directory_inodes:
            raise ValueError(
                "Directory and inode table are inconsistent."
            )

        owned_blocks = {
            block
            for inode in state.inode_table.allocated_inodes
            for block in inode.blocks
        }

        allocated_blocks = set(
            state.bitmap.allocated_blocks
        )

        if owned_blocks != allocated_blocks:
            raise ValueError(
                "Bitmap and inode table are inconsistent."
            )

    # ==============================================
    # FILE LOOKUP
    # ==============================================

    @staticmethod
    def _lookup_inode(
        state: _FileSystemState,
        name: str,
    ) -> Inode:

        inode_number = state.directory.lookup(name)

        return state.inode_table.get_inode(inode_number)

    def list_files(self) -> tuple[DirectoryEntry, ...]:
        return self._load_state().directory.entries

    def exists(self, name: str) -> bool:
        state = self._load_state()
        return state.directory.contains(name)

    def get_inode(self, name: str) -> Inode:
        state = self._load_state()
        return self._lookup_inode(state, name)

    # ==============================================
    # FILE READING
    # ==============================================

    def read_file(self, name: str) -> bytes:
        """Reconstruct a file from its direct blocks."""

        state = self._load_state()
        inode = self._lookup_inode(state, name)

        chunks = []

        for block in inode.blocks:
            offset = DATA_OFFSET + block * BLOCK_SIZE

            chunks.append(
                state.image[offset:offset + BLOCK_SIZE]
            )

        return b"".join(chunks)[:inode.size]

    # ==============================================
    # CONTENT VALIDATION
    # ==============================================

    @staticmethod
    def _validate_content(content: bytes) -> int:
        if not isinstance(content, bytes):
            raise TypeError("File content must be bytes.")

        return required_blocks(len(content))

    # ==============================================
    # DATA BLOCK WRITING
    # ==============================================

    @staticmethod
    def _write_content(
        image: bytearray,
        inode: Inode,
        content: bytes,
    ) -> None:

        if not inode.allocated:
            raise ValueError("Cannot write to a free inode.")

        if len(content) != inode.size:
            raise ValueError(
                "Content size does not match inode size."
            )

        for index, block in enumerate(inode.blocks):
            start = index * BLOCK_SIZE
            chunk = content[start:start + BLOCK_SIZE]

            offset = DATA_OFFSET + block * BLOCK_SIZE

            image[offset:offset + BLOCK_SIZE] = (
                chunk.ljust(BLOCK_SIZE, b"\x00")
            )

    # ==============================================
    # DATA BLOCK CLEARING
    # ==============================================

    @staticmethod
    def _clear_blocks(
        image: bytearray,
        blocks: tuple[int, ...],
    ) -> None:

        for block in blocks:
            offset = DATA_OFFSET + block * BLOCK_SIZE

            image[offset:offset + BLOCK_SIZE] = (
                bytes(BLOCK_SIZE)
            )

    # ==============================================
    # ATOMIC STATE COMMIT
    # ==============================================

    def _commit_state(
        self,
        state: _FileSystemState,
        image: bytearray,
    ) -> None:
        """Validate and atomically persist the new state."""

        self._validate_state(state)

        if len(image) != DISK_SIZE:
            raise ValueError(
                "Invalid updated disk image size."
            )

        image[BITMAP_OFFSET:BITMAP_OFFSET + BITMAP_SIZE] = (
            state.bitmap.to_bytes()
        )

        image[
            INODE_TABLE_OFFSET:
            INODE_TABLE_OFFSET + INODE_TABLE_SIZE
        ] = state.inode_table.to_bytes()

        image[
            DIRECTORY_OFFSET:
            DIRECTORY_OFFSET + DIRECTORY_SIZE
        ] = state.directory.to_bytes()

        final_image = bytes(image)

        # Validate the actual serialized image before publication.
        self._decode_state(final_image)

        # Atomically replace the original disk.
        replace_image(self.path, final_image)

    # ==============================================
    # FILE CREATION
    # ==============================================

    def create_file(
        self,
        name: str,
        content: bytes = b"",
    ) -> Inode:

        state = self._load_state()

        if state.directory.contains(name):
            raise FileExistsError(name)

        count = self._validate_content(content)

        if state.inode_table.is_full:
            raise ValueError("No free inode available.")

        if state.directory.is_full:
            raise ValueError("Root directory is full.")

        if count > state.bitmap.free_count:
            raise ValueError("Not enough free blocks.")

        blocks = state.bitmap.allocate(count)

        inode = state.inode_table.allocate(
            size=len(content),
            blocks=blocks,
        )

        state.directory.add(name, inode.inode_number)

        image = bytearray(state.image)

        self._write_content(image, inode, content)
        self._commit_state(state, image)

        return inode

    # ==============================================
    # FILE MODIFICATION
    # ==============================================

    def write_file(
        self,
        name: str,
        content: bytes,
    ) -> Inode:

        state = self._load_state()
        current = self._lookup_inode(state, name)

        new_count = self._validate_content(content)
        old_count = current.block_count

        image = bytearray(state.image)

        if new_count > old_count:
            additional_count = new_count - old_count

            if additional_count > state.bitmap.free_count:
                raise ValueError("Not enough free blocks.")

            additional_blocks = state.bitmap.allocate(
                additional_count
            )

            blocks = current.blocks + additional_blocks

        elif new_count < old_count:
            blocks = current.blocks[:new_count]

            released_blocks = current.blocks[new_count:]

            state.bitmap.release(released_blocks)
            self._clear_blocks(image, released_blocks)

        else:
            blocks = current.blocks

        updated = Inode(
            inode_number=current.inode_number,
            allocated=True,
            size=len(content),
            blocks=blocks,
        )

        state.inode_table.update(updated)

        self._write_content(image, updated, content)
        self._commit_state(state, image)

        return updated

    # ==============================================
    # FILE DELETION
    # ==============================================

    def delete_file(self, name: str) -> Inode:

        state = self._load_state()
        inode = self._lookup_inode(state, name)

        image = bytearray(state.image)

        self._clear_blocks(image, inode.blocks)

        state.bitmap.release(inode.blocks)
        state.directory.remove(name)
        state.inode_table.release(inode.inode_number)

        self._commit_state(state, image)

        return inode

    # ==============================================
    # FILE SYSTEM STATISTICS
    # ==============================================

    def get_statistics(self) -> FileSystemStatistics:
        state = self._load_state()

        return FileSystemStatistics(
            file_count=state.directory.file_count,
            used_blocks=state.bitmap.used_count,
            useful_data=state.inode_table.total_file_size,
        )

    # ==============================================
    # INODE TABLE INSPECTION
    # ==============================================

    def get_inode_table(self) -> tuple[Inode, ...]:
        return self._load_state().inode_table.entries

    # ==============================================
    # BLOCK BITMAP INSPECTION
    # ==============================================

    def get_block_bitmap(self) -> tuple[bool, ...]:
        state = self._load_state()

        return tuple(
            state.bitmap.is_allocated(block)
            for block in range(DATA_BLOCK_COUNT)
        )

    # ==============================================
    # BLOCK OWNERSHIP INSPECTION
    # ==============================================

    def get_block_owners(self) -> tuple[int | None, ...]:
        state = self._load_state()

        owners: list[int | None] = [None] * DATA_BLOCK_COUNT

        for inode in state.inode_table.allocated_inodes:
            for block in inode.blocks:
                owners[block] = inode.inode_number

        return tuple(owners)
