
"""Read-only consistency checker for the ESINOS file system.

This module validates the structure and integrity of a virtual disk image,
including its superblock, block bitmap, inode table, directory entries,
block ownership, and data padding.

The checker detects and reports inconsistencies without modifying or
repairing the original disk image.
"""

# ============================================================
# IMPORTS
# ============================================================

# Standard library
import stat
from dataclasses import dataclass
from pathlib import Path

# File system metadata
from esinos.filesystem.metadata.directory import DirectoryEntry
from esinos.filesystem.metadata.inode import Inode

# Storage structures and disk layout constants
from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
    BITMAP_SIZE,
    BLOCK_SIZE,
    DATA_BLOCK_COUNT,
    DATA_OFFSET,
    DIRECTORY_ENTRY_SIZE,
    DIRECTORY_OFFSET,
    DISK_SIZE,
    INODE_COUNT,
    INODE_SIZE,
    INODE_TABLE_OFFSET,
    SUPERBLOCK_SIZE,
    Superblock,
)


# ============================================================
# DIAGNOSTIC MODELS
# ============================================================


@dataclass(frozen=True, slots=True)
class ConsistencyIssue:
    """Represent a single detected file system inconsistency.

    Attributes:
        code: Unique identifier for the type of inconsistency.
        message: Human-readable description of the detected problem.
    """

    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ConsistencyReport:
    """Store the immutable result of a file system integrity check.

    An empty collection of issues indicates a clean file system.
    """

    issues: tuple[ConsistencyIssue, ...] = ()

    @property
    def is_clean(self) -> bool:
        """Return whether the file system has no detected issues."""
        return not self.issues

    @property
    def error_count(self) -> int:
        """Return the total number of detected inconsistencies."""
        return len(self.issues)

    @property
    def status(self) -> str:
        """Return the overall diagnostic status.

        CLEAN:
            No inconsistencies were detected.

        UNREADABLE:
            The disk image could not be accessed or read.

        CORRUPTED:
            One or more structural inconsistencies were detected.
        """
        if self.is_clean:
            return "CLEAN"

        if self.has_issue("DISK_IO_ERROR"):
            return "UNREADABLE"

        return "CORRUPTED"

    @property
    def error_codes(self) -> tuple[str, ...]:
        """Return the error codes in their original detection order."""
        return tuple(issue.code for issue in self.issues)

    def has_issue(self, code: str) -> bool:
        """Check whether a specific inconsistency was detected."""
        return any(issue.code == code for issue in self.issues)


# ============================================================
# DIAGNOSTIC UTILITIES
# ============================================================


def _single_issue_report(
    code: str,
    message: str,
) -> ConsistencyReport:
    """Build a diagnostic report containing a single issue.

    Used when a critical error prevents further validation,
    such as an invalid disk size or an unreadable disk image.
    """
    return ConsistencyReport(
        issues=(ConsistencyIssue(code, message),),
    )


# ============================================================
# INODE TABLE VALIDATION
# ============================================================


def _read_inodes(
    image: bytes,
    issues: list[ConsistencyIssue],
) -> tuple[dict[int, Inode], bool]:
    """Read and validate all inode records in the disk image.

    Returns:
        A dictionary containing valid allocated inodes and a flag
        indicating whether every inode record was successfully decoded.
    """
    inodes: dict[int, Inode] = {}
    records_valid = True

    for inode_number in range(INODE_COUNT):

        # Locate the inode using its fixed position in the inode table.
        offset = INODE_TABLE_OFFSET + inode_number * INODE_SIZE
        record = image[offset : offset + INODE_SIZE]

        try:
            inode = Inode.from_bytes(inode_number, record)

        except ValueError as error:
            records_valid = False

            issues.append(
                ConsistencyIssue(
                    "INVALID_INODE",
                    f"Inode {inode_number}: {error}",
                )
            )

            # Continue inspecting the remaining inode records.
            continue

        # Free inodes do not own files or data blocks.
        if inode.allocated:
            inodes[inode_number] = inode

    return inodes, records_valid


# ============================================================
# ROOT DIRECTORY VALIDATION
# ============================================================


def _read_directory(
    image: bytes,
    issues: list[ConsistencyIssue],
) -> tuple[dict[int, DirectoryEntry], bool]:
    """Read directory entries and validate their structure.

    Each directory slot must reference its corresponding inode.
    File names must also be unique within the root directory.
    """
    directory: dict[int, DirectoryEntry] = {}
    names: dict[str, int] = {}

    records_valid = True

    for slot_number in range(INODE_COUNT):

        # Locate the directory record using its fixed-size slot.
        offset = DIRECTORY_OFFSET + slot_number * DIRECTORY_ENTRY_SIZE
        record = image[offset : offset + DIRECTORY_ENTRY_SIZE]

        try:
            entry = DirectoryEntry.from_bytes(record)

        except ValueError as error:
            records_valid = False

            issues.append(
                ConsistencyIssue(
                    "INVALID_DIRECTORY_ENTRY",
                    f"Directory slot {slot_number}: {error}",
                )
            )

            continue

        # An empty directory slot does not represent a file.
        if entry is None:
            continue

        # ESINOS uses a direct correspondence between directory
        # slot numbers and inode numbers.
        if entry.inode_number != slot_number:
            records_valid = False

            issues.append(
                ConsistencyIssue(
                    "DIRECTORY_SLOT_MISMATCH",
                    f"Slot {slot_number} references inode "
                    f"{entry.inode_number}.",
                )
            )

            continue

        # Preserve the first occurrence of each filename so that
        # subsequent duplicates can identify the original inode.
        if entry.name in names:
            issues.append(
                ConsistencyIssue(
                    "DUPLICATE_FILENAME",
                    f"Filename {entry.name!r} belongs to "
                    f"inodes {names[entry.name]} and {slot_number}.",
                )
            )
        else:
            names[entry.name] = slot_number

        directory[slot_number] = entry

    return directory, records_valid


# ============================================================
# DATA BLOCK OWNERSHIP VALIDATION
# ============================================================


def _collect_block_owners(
    inodes: dict[int, Inode],
    issues: list[ConsistencyIssue],
) -> dict[int, list[int]]:
    """Build a mapping between data blocks and their owning inodes.

    In ESINOS, an allocated data block must belong to only one inode.
    Multiple owners indicate an allocation inconsistency.
    """
    owners: dict[int, list[int]] = {}

    # Build the reverse mapping: block number -> inode numbers.
    for inode_number, inode in inodes.items():
        for block_number in inode.blocks:
            owners.setdefault(block_number, []).append(inode_number)

    # Detect data blocks referenced by multiple inodes.
    for block_number, inode_numbers in sorted(owners.items()):
        if len(inode_numbers) > 1:
            issues.append(
                ConsistencyIssue(
                    "SHARED_BLOCK",
                    f"Block {block_number} is owned by "
                    f"inodes {inode_numbers}.",
                )
            )

    return owners


# ============================================================
# DIRECTORY AND INODE CONSISTENCY
# ============================================================


def _check_directory_links(
    inodes: dict[int, Inode],
    directory: dict[int, DirectoryEntry],
    issues: list[ConsistencyIssue],
) -> None:
    """Verify the correspondence between allocated inodes and filenames.

    Detects allocated inodes without directory entries and directory
    entries referencing free inodes.

    This check requires valid inode and directory records.
    """
    active_inodes = set(inodes)
    directory_inodes = set(directory)

    # An allocated inode must have a corresponding directory entry.
    for inode_number in sorted(active_inodes - directory_inodes):
        issues.append(
            ConsistencyIssue(
                "ORPHAN_INODE",
                f"Allocated inode {inode_number} has no filename.",
            )
        )

    # Every directory entry must reference an allocated inode.
    for inode_number in sorted(directory_inodes - active_inodes):
        issues.append(
            ConsistencyIssue(
                "DANGLING_DIRECTORY_ENTRY",
                f"Filename {directory[inode_number].name!r} "
                f"references free inode {inode_number}.",
            )
        )


# ============================================================
# BLOCK BITMAP AND FREE DATA VALIDATION
# ============================================================


def _check_block_allocation(
    image: bytes,
    allocated_blocks: set[int],
    owners: dict[int, list[int]],
    issues: list[ConsistencyIssue],
) -> None:
    """Compare bitmap allocation states with actual inode references.

    The bitmap and inode table must agree on which data blocks are
    allocated. Free, unreferenced blocks must contain only zero bytes.
    """
    referenced_blocks = set(owners)

    # Blocks referenced by inodes must be marked as allocated.
    for block_number in sorted(referenced_blocks - allocated_blocks):
        issues.append(
            ConsistencyIssue(
                "REFERENCED_BLOCK_FREE",
                f"Block {block_number} is referenced but marked free.",
            )
        )

    # Allocated blocks must belong to at least one inode.
    for block_number in sorted(allocated_blocks - referenced_blocks):
        issues.append(
            ConsistencyIssue(
                "ORPHAN_BLOCK",
                f"Allocated block {block_number} has no owner.",
            )
        )

    # A block is considered safely free only when it is neither
    # allocated in the bitmap nor referenced by an inode.
    occupied_blocks = allocated_blocks | referenced_blocks

    # Verify that free blocks do not retain residual data.
    for block_number in range(DATA_BLOCK_COUNT):
        if block_number in occupied_blocks:
            continue

        offset = DATA_OFFSET + block_number * BLOCK_SIZE
        block_data = image[offset : offset + BLOCK_SIZE]

        if any(block_data):
            issues.append(
                ConsistencyIssue(
                    "DIRTY_FREE_BLOCK",
                    f"Free block {block_number} contains residual data.",
                )
            )


# ============================================================
# FILE PADDING VALIDATION
# ============================================================


def _check_file_padding(
    image: bytes,
    inodes: dict[int, Inode],
    owners: dict[int, list[int]],
    issues: list[ConsistencyIssue],
) -> None:
    """Verify that unused bytes in the final file block are zero.

    Files are stored in fixed-size blocks. When the file size is not
    an exact multiple of BLOCK_SIZE, the remaining bytes in its final
    block are unused padding.
    """
    for inode_number, inode in inodes.items():

        # Empty files do not require any data blocks.
        if not inode.blocks:
            continue

        used_bytes = inode.size % BLOCK_SIZE

        # A fully occupied final block has no padding to validate.
        if used_bytes == 0:
            continue

        # The final pointer represents the last logical file block,
        # even when the file's physical blocks are not contiguous.
        last_block = inode.blocks[-1]

        # Avoid attributing padding errors to a block already known
        # to be shared by multiple inodes.
        if len(owners[last_block]) != 1:
            continue

        offset = DATA_OFFSET + last_block * BLOCK_SIZE

        # Inspect only the unused bytes of the final data block.
        padding = image[
            offset + used_bytes : offset + BLOCK_SIZE
        ]

        if any(padding):
            issues.append(
                ConsistencyIssue(
                    "INVALID_FILE_PADDING",
                    f"Inode {inode_number}, block {last_block}: "
                    "unused bytes are not zero.",
                )
            )


# ============================================================
# COMPLETE DISK IMAGE CONSISTENCY CHECKER
# ============================================================


def check_image(image: bytes) -> ConsistencyReport:
    """Inspect a complete binary disk image without modifying it.

    Validation order:
        1. Disk size
        2. Superblock
        3. Block bitmap
        4. Inode records
        5. Directory records
        6. Block ownership
        7. Directory/inode consistency
        8. Bitmap/inode consistency
        9. Free block sanitization
        10. File padding

    Args:
        image: Complete binary contents of an ESINOS disk image.

    Returns:
        An immutable report containing all detected inconsistencies.

    Raises:
        TypeError: If image is not a bytes object.
    """
    if not isinstance(image, bytes):
        raise TypeError("Disk image must be bytes.")

    # --------------------------------------------------------
    # 1. Validate disk size
    # --------------------------------------------------------

    # The binary layout uses fixed offsets. An incorrect image size
    # prevents reliable inspection of its storage regions.
    if len(image) != DISK_SIZE:
        return _single_issue_report(
            "INVALID_DISK_SIZE",
            f"Expected {DISK_SIZE} bytes, got {len(image)}.",
        )

    # --------------------------------------------------------
    # 2. Validate the superblock
    # --------------------------------------------------------

    try:
        Superblock.from_bytes(image[:SUPERBLOCK_SIZE])

    except ValueError as error:

        # Stop immediately because the disk format cannot be trusted.
        return _single_issue_report(
            "INVALID_SUPERBLOCK",
            str(error),
        )

    issues: list[ConsistencyIssue] = []

    # --------------------------------------------------------
    # 3. Decode the block allocation bitmap
    # --------------------------------------------------------

    bitmap = BlockBitmap.from_bytes(
        image[BITMAP_OFFSET : BITMAP_OFFSET + BITMAP_SIZE]
    )

    allocated_blocks = set(bitmap.allocated_blocks)

    # --------------------------------------------------------
    # 4. Read and validate inode records
    # --------------------------------------------------------

    inodes, inode_records_valid = _read_inodes(image, issues)

    # --------------------------------------------------------
    # 5. Read and validate directory records
    # --------------------------------------------------------

    directory, directory_records_valid = _read_directory(
        image,
        issues,
    )

    # --------------------------------------------------------
    # 6. Detect conflicting data block ownership
    # --------------------------------------------------------

    owners = _collect_block_owners(inodes, issues)

    # --------------------------------------------------------
    # 7. Validate directory and inode relationships
    # --------------------------------------------------------

    # Invalid metadata could produce misleading orphan or dangling
    # entry diagnostics. Perform this check only with valid records.
    if inode_records_valid and directory_records_valid:
        _check_directory_links(inodes, directory, issues)

    # --------------------------------------------------------
    # 8-9. Validate block allocation and free block contents
    # --------------------------------------------------------

    # Complete ownership information is required to distinguish
    # genuinely free blocks from blocks owned by invalid inodes.
    if inode_records_valid:
        _check_block_allocation(
            image,
            allocated_blocks,
            owners,
            issues,
        )

    # --------------------------------------------------------
    # 10. Validate unused bytes in final file blocks
    # --------------------------------------------------------

    _check_file_padding(image, inodes, owners, issues)

    # Freeze the collected issues to preserve the diagnostic result.
    return ConsistencyReport(issues=tuple(issues))


# ============================================================
# PUBLIC FILE SYSTEM CONSISTENCY CHECKER
# ============================================================


def check_filesystem(path: str | Path) -> ConsistencyReport:
    """Inspect an ESINOS disk image directly from the host file system.

    The image is opened in read-only binary mode. No data is modified,
    repaired, deleted, or written during the consistency check.

    Args:
        path: Path to the virtual disk image.

    Returns:
        A diagnostic report describing the condition of the disk.
    """
    path = Path(path).absolute()

    try:
        file_info = path.stat()

        # Reject directories and special files before reading.
        if not stat.S_ISREG(file_info.st_mode):
            return _single_issue_report(
                "DISK_IO_ERROR",
                "Disk image must be a regular file.",
            )

        # Validate the size before loading the image into memory.
        if file_info.st_size != DISK_SIZE:
            return _single_issue_report(
                "INVALID_DISK_SIZE",
                f"Expected {DISK_SIZE} bytes, got {file_info.st_size}.",
            )

        # Read one additional byte to detect unexpected image growth
        # between the initial size check and the actual read.
        with path.open("rb") as handle:
            image = handle.read(DISK_SIZE + 1)

    except OSError as error:
        return _single_issue_report(
            "DISK_IO_ERROR",
            str(error),
        )

    # Delegate binary structure validation to the image checker.
    return check_image(image)
