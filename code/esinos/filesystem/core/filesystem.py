
"""Core engine of the ESINOS inode-based file system.

This module coordinates file operations, block allocation, metadata
management, disk validation, and persistent storage.

File modifications are prepared in memory before being validated
and published through the atomic persistence layer.

ESINOS simulates a flat, inode-based file system using a binary
virtual disk image stored on the host file system.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass
from pathlib import Path

# File system analysis
from esinos.filesystem.analysis.statistics import FileSystemStatistics

# Metadata structures
from esinos.filesystem.metadata.directory import DirectoryEntry, RootDirectory
from esinos.filesystem.metadata.inode import Inode, required_blocks
from esinos.filesystem.metadata.inode_table import InodeTable

# Storage and persistence
from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.persistence import create_image, replace_image

# Binary disk layout
from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
    BITMAP_SIZE,
    BLOCK_SIZE,
    DATA_BLOCK_COUNT,
    DATA_OFFSET,
    DIRECTORY_OFFSET,
    DIRECTORY_SIZE,
    DISK_SIZE,
    INODE_TABLE_OFFSET,
    INODE_TABLE_SIZE,
    SUPERBLOCK_SIZE,
    Superblock,
)


# ============================================================
# INTERNAL DISK STATE
# ============================================================


@dataclass
class _FileSystemState:
    """Represent a decoded snapshot of the virtual disk.

    The metadata objects can be modified in memory before the
    updated disk image is committed to persistent storage.

    Attributes:
        superblock: File system configuration and layout.
        bitmap: Allocation state of every data block.
        inode_table: Metadata records of existing and free inodes.
        directory: Mapping between filenames and inode numbers.
        image: Original binary contents of the disk snapshot.
    """

    superblock: Superblock
    bitmap: BlockBitmap
    inode_table: InodeTable
    directory: RootDirectory
    image: bytes


# ============================================================
# STORAGE UTILITIES
# ============================================================


def _block_offset(block_number: int) -> int:
    """Calculate the physical byte offset of a data block.

    Data blocks are numbered relative to the data region,
    not relative to the beginning of the disk.

    Block numbers must already be validated by the metadata layer.
    """
    return DATA_OFFSET + block_number * BLOCK_SIZE


# ============================================================
# CORE FILE SYSTEM ENGINE
# ============================================================


class FileSystem:
    """Manage a persistent inode-based ESINOS file system.

    Responsibilities:
        - Create and open virtual disk images.
        - Manage file creation, reading, modification, and deletion.
        - Coordinate inode and data block allocation.
        - Validate metadata relationships.
        - Persist updated disk images atomically.
        - Expose storage statistics and inspection tools.
    """

    def __init__(self, disk: VirtualDisk) -> None:
        """Initialize the file system using a validated virtual disk."""
        if not isinstance(disk, VirtualDisk):
            raise TypeError("disk must be a VirtualDisk.")

        self._disk = disk

        # Reject invalid disk images during initialization.
        self._load_state()

    # ========================================================
    # 1. FILE SYSTEM INITIALIZATION
    # ========================================================

    @classmethod
    def create(cls, path: str | Path) -> "FileSystem":
        """Atomically create and open a new empty file system."""

        # Initialize the superblock and fill the remaining disk
        # regions with zeros to represent empty metadata and data.
        image = (
            Superblock().to_bytes()
            + bytes(DISK_SIZE - SUPERBLOCK_SIZE)
        )

        # Validate the complete image before creating the disk file.
        cls._decode_state(image)

        create_image(path, image)

        return cls.open(path)

    @classmethod
    def open(cls, path: str | Path) -> "FileSystem":
        """Open and validate an existing virtual disk image."""
        disk = VirtualDisk.open(path, expected_size=DISK_SIZE)

        return cls(disk)

    # ========================================================
    # 2. FILE SYSTEM PROPERTIES
    # ========================================================

    @property
    def path(self) -> Path:
        """Return the host file system path of the virtual disk."""
        return self._disk.path

    @property
    def superblock(self) -> Superblock:
        """Return the configuration of the current file system."""
        return self._load_state().superblock

    @property
    def file_count(self) -> int:
        """Return the number of existing files in the root directory."""
        return self._load_state().directory.file_count

    # ========================================================
    # 3. DISK STATE DECODING AND LOADING
    # ========================================================

    @classmethod
    def _decode_state(cls, image: bytes) -> _FileSystemState:
        """Decode and validate the metadata of a complete disk image."""
        if len(image) != DISK_SIZE:
            raise ValueError("Invalid file system disk size.")

        # Decode each metadata region using its fixed binary offset.
        superblock = Superblock.from_bytes(image[:SUPERBLOCK_SIZE])

        bitmap = BlockBitmap.from_bytes(
            image[BITMAP_OFFSET : BITMAP_OFFSET + BITMAP_SIZE]
        )

        inode_table = InodeTable.from_bytes(
            image[INODE_TABLE_OFFSET : INODE_TABLE_OFFSET + INODE_TABLE_SIZE]
        )

        directory = RootDirectory.from_bytes(
            image[DIRECTORY_OFFSET : DIRECTORY_OFFSET + DIRECTORY_SIZE]
        )

        # Assemble the decoded metadata and original binary image.
        state = _FileSystemState(
            superblock=superblock,
            bitmap=bitmap,
            inode_table=inode_table,
            directory=directory,
            image=image,
        )

        # Individually valid metadata structures must also agree
        # with each other before the state can be used.
        cls._validate_state(state)

        return state

    def _load_state(self) -> _FileSystemState:
        """Read and validate the latest persistent disk snapshot."""

        # Reload the disk instead of relying on cached metadata,
        # allowing successive operations to observe persisted changes.
        if self._disk.size != DISK_SIZE:
            raise ValueError("Invalid file system disk size.")

        image = self._disk.read(0, DISK_SIZE)

        return self._decode_state(image)

    # ========================================================
    # 4. METADATA CONSISTENCY VALIDATION
    # ========================================================

    @staticmethod
    def _validate_state(state: _FileSystemState) -> None:
        """Verify the relationships between metadata structures.

        The directory must reference exactly the allocated inodes,
        and the bitmap must match the blocks referenced by them.
        """

        # Invariant 1:
        # Every allocated inode must have a directory entry,
        # and every directory entry must reference an allocated inode.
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

        # Invariant 2:
        # Blocks referenced by allocated inodes must match
        # the allocation information recorded in the bitmap.
        owned_blocks = {
            block
            for inode in state.inode_table.allocated_inodes
            for block in inode.blocks
        }

        allocated_blocks = set(state.bitmap.allocated_blocks)

        if owned_blocks != allocated_blocks:
            raise ValueError(
                "Bitmap and inode table are inconsistent."
            )

    # ========================================================
    # 5. FILE LOOKUP AND DIRECTORY OPERATIONS
    # ========================================================

    @staticmethod
    def _lookup_inode(state: _FileSystemState, name: str) -> Inode:
        """Resolve a filename to its corresponding inode."""

        # The directory stores the filename-to-inode relationship.
        inode_number = state.directory.lookup(name)

        return state.inode_table.get_inode(inode_number)

    def list_files(self) -> tuple[DirectoryEntry, ...]:
        """Return all existing entries in the root directory."""
        return self._load_state().directory.entries

    def exists(self, name: str) -> bool:
        """Return whether a file exists in the root directory."""
        state = self._load_state()

        return state.directory.contains(name)

    def get_inode(self, name: str) -> Inode:
        """Return the metadata inode associated with a filename."""
        state = self._load_state()

        return self._lookup_inode(state, name)

    # ========================================================
    # 6. FILE CONTENT READING
    # ========================================================

    def read_file(self, name: str) -> bytes:
        """Reconstruct a file using its direct block pointers.

        Physical data blocks are not necessarily contiguous.
        Their logical order is defined by the inode's block pointers.
        """
        state = self._load_state()
        inode = self._lookup_inode(state, name)

        chunks: list[bytes] = []

        # Read each physical block in logical file order.
        for block_number in inode.blocks:
            offset = _block_offset(block_number)

            chunks.append(
                state.image[offset : offset + BLOCK_SIZE]
            )

        # Remove unused padding from the final allocated block.
        return b"".join(chunks)[:inode.size]

    # ========================================================
    # 7. CONTENT VALIDATION AND BLOCK MANIPULATION
    # ========================================================

    @staticmethod
    def _validate_content(content: bytes) -> int:
        """Validate file contents and return the required block count.

        The required_blocks() function also enforces the maximum
        file size supported by direct inode pointers.
        """
        if not isinstance(content, bytes):
            raise TypeError("File content must be bytes.")

        return required_blocks(len(content))

    @staticmethod
    def _write_content(
        image: bytearray,
        inode: Inode,
        content: bytes,
    ) -> None:
        """Write file contents into the blocks owned by an inode.

        The operation modifies only the staged in-memory disk image.
        """

        # A free inode cannot own file contents.
        if not inode.allocated:
            raise ValueError("Cannot write to a free inode.")

        # The inode must accurately describe the stored file size.
        if len(content) != inode.size:
            raise ValueError(
                "Content size does not match inode size."
            )

        for index, block_number in enumerate(inode.blocks):

            # Extract the next logical chunk of file contents.
            start = index * BLOCK_SIZE
            chunk = content[start : start + BLOCK_SIZE]

            # Locate the corresponding physical data block.
            offset = _block_offset(block_number)

            # Pad incomplete blocks with zeros to preserve the
            # fixed block size and eliminate unused residual bytes.
            image[offset : offset + BLOCK_SIZE] = chunk.ljust(
                BLOCK_SIZE, b"\x00"
            )

    @staticmethod
    def _clear_blocks(
        image: bytearray,
        blocks: tuple[int, ...],
    ) -> None:
        """Overwrite released blocks with zeros in the staged image."""

        # Reuse a zero-filled block for every released data block.
        empty_block = bytes(BLOCK_SIZE)

        for block_number in blocks:
            offset = _block_offset(block_number)

            image[offset : offset + BLOCK_SIZE] = empty_block

    # ========================================================
    # 8. ATOMIC STATE PERSISTENCE
    # ========================================================

    def _commit_state(
        self,
        state: _FileSystemState,
        image: bytearray,
    ) -> None:
        """Validate, serialize, and atomically persist a staged state.

        The original disk is not replaced until the updated metadata
        and serialized image have passed validation.
        """

        # Step 1: Validate the updated metadata relationships.
        self._validate_state(state)

        if len(image) != DISK_SIZE:
            raise ValueError("Invalid updated disk image size.")

        # Step 2: Serialize the updated allocation bitmap.
        image[BITMAP_OFFSET : BITMAP_OFFSET + BITMAP_SIZE] = (
            state.bitmap.to_bytes()
        )

        # Step 3: Serialize the updated inode table.
        image[
            INODE_TABLE_OFFSET : INODE_TABLE_OFFSET + INODE_TABLE_SIZE
        ] = state.inode_table.to_bytes()

        # Step 4: Serialize the updated root directory.
        image[
            DIRECTORY_OFFSET : DIRECTORY_OFFSET + DIRECTORY_SIZE
        ] = state.directory.to_bytes()

        # Step 5: Freeze the staged image into immutable bytes.
        final_image = bytes(image)

        # Validate the actual serialized image, not only the
        # in-memory metadata objects.
        self._decode_state(final_image)

        # Step 6: Atomically publish the validated disk image.
        replace_image(self.path, final_image)

    # ========================================================
    # 9. FILE CREATION
    # ========================================================

    def create_file(
        self,
        name: str,
        content: bytes = b"",
    ) -> Inode:
        """Create a new file and allocate its inode and data blocks.

        Empty files require an inode but do not require data blocks.

        Returns:
            The newly allocated inode describing the file.
        """
        state = self._load_state()

        # Step 1: Prevent duplicate filenames.
        if state.directory.contains(name):
            raise FileExistsError(name)

        # Step 2: Validate content and calculate storage requirements.
        required_count = self._validate_content(content)

        # Step 3: Ensure that sufficient metadata slots are available.
        if state.inode_table.is_full:
            raise ValueError("No free inode available.")

        if state.directory.is_full:
            raise ValueError("Root directory is full.")

        # Ensure sufficient physical data blocks are available.
        if required_count > state.bitmap.free_count:
            raise ValueError("Not enough free blocks.")

        # Step 4: Reserve data blocks in the allocation bitmap.
        blocks = state.bitmap.allocate(required_count)

        # Step 5: Allocate the inode and attach its block pointers.
        inode = state.inode_table.allocate(
            size=len(content),
            blocks=blocks,
        )

        # Step 6: Associate the filename with the new inode.
        state.directory.add(name, inode.inode_number)

        # Step 7: Stage the file contents and persist the new state.
        image = bytearray(state.image)

        self._write_content(image, inode, content)
        self._commit_state(state, image)

        return inode

    # ========================================================
    # 10. FILE MODIFICATION
    # ========================================================

    def write_file(self, name: str, content: bytes) -> Inode:
        """Replace the contents of an existing file.

        Existing blocks are reused whenever possible. Additional
        blocks are allocated when the file grows, and unused blocks
        are released when the file shrinks.

        The file keeps its original inode number and filename.

        Returns:
            The updated inode containing the new file metadata.
        """
        state = self._load_state()
        current_inode = self._lookup_inode(state, name)

        # Compare the existing allocation with the new requirements.
        new_count = self._validate_content(content)
        old_count = current_inode.block_count

        image = bytearray(state.image)

        # ----------------------------------------------------
        # Case 1: The file requires additional data blocks.
        # ----------------------------------------------------

        if new_count > old_count:
            additional_count = new_count - old_count

            if additional_count > state.bitmap.free_count:
                raise ValueError("Not enough free blocks.")

            additional_blocks = state.bitmap.allocate(
                additional_count
            )

            # Preserve the existing logical block order and
            # append the newly allocated physical blocks.
            blocks = current_inode.blocks + additional_blocks

        # ----------------------------------------------------
        # Case 2: The file requires fewer data blocks.
        # ----------------------------------------------------

        elif new_count < old_count:

            # Retain the blocks still required by the new contents.
            blocks = current_inode.blocks[:new_count]

            # Release blocks that are no longer needed.
            released_blocks = current_inode.blocks[new_count:]

            state.bitmap.release(released_blocks)
            self._clear_blocks(image, released_blocks)

        # ----------------------------------------------------
        # Case 3: The existing allocation is sufficient.
        # ----------------------------------------------------

        else:

            # No allocation changes are necessary.
            blocks = current_inode.blocks

        # Construct updated metadata while preserving file identity.
        updated_inode = Inode(
            inode_number=current_inode.inode_number,
            allocated=True,
            size=len(content),
            blocks=blocks,
        )

        state.inode_table.update(updated_inode)

        # Write the replacement contents and persist the new state.
        self._write_content(image, updated_inode, content)
        self._commit_state(state, image)

        return updated_inode

    # ========================================================
    # 11. FILE DELETION
    # ========================================================

    def delete_file(self, name: str) -> Inode:
        """Delete a file and release its inode and data blocks.

        Returns:
            The original inode, allowing callers to inspect the
            resources released by the deletion.
        """
        state = self._load_state()
        inode = self._lookup_inode(state, name)

        image = bytearray(state.image)

        # Step 1: Clear the contents of the file's allocated blocks
        # in the staged virtual disk image.
        self._clear_blocks(image, inode.blocks)

        # Step 2: Mark the data blocks as available for reuse.
        state.bitmap.release(inode.blocks)

        # Step 3: Remove the filename from the root directory.
        state.directory.remove(name)

        # Step 4: Release the inode slot.
        state.inode_table.release(inode.inode_number)

        # Step 5: Validate and persist the updated disk state.
        self._commit_state(state, image)

        return inode

    # ========================================================
    # 12. FILE SYSTEM STATISTICS
    # ========================================================

    def get_statistics(self) -> FileSystemStatistics:
        """Build an immutable snapshot of storage statistics."""
        state = self._load_state()

        # Derive all three fundamental values from the same
        # validated disk snapshot.
        return FileSystemStatistics(
            file_count=state.directory.file_count,
            used_blocks=state.bitmap.used_count,
            useful_data=state.inode_table.total_file_size,
        )

    # ========================================================
    # 13. METADATA AND STORAGE INSPECTION
    # ========================================================

    def get_inode_table(self) -> tuple[Inode, ...]:
        """Return all inode records, including free inode slots."""
        return self._load_state().inode_table.entries

    def get_block_bitmap(self) -> tuple[bool, ...]:
        """Return the allocation state of every physical data block.

        True represents an allocated block.
        False represents a free block.
        """
        state = self._load_state()

        return tuple(
            state.bitmap.is_allocated(block_number)
            for block_number in range(DATA_BLOCK_COUNT)
        )

    def get_block_owners(self) -> tuple[int | None, ...]:
        """Return the inode associated with each physical data block.

        Each tuple index represents a physical data block number.
        Its value is the owning inode number, or None for a free block.
        """
        state = self._load_state()

        owners: list[int | None] = [None] * DATA_BLOCK_COUNT

        # Build a reverse mapping from block numbers to inode numbers.
        for inode in state.inode_table.allocated_inodes:
            for block_number in inode.blocks:
                owners[block_number] = inode.inode_number

        return tuple(owners)
