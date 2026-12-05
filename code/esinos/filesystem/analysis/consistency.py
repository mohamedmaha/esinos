
import stat

from dataclasses import dataclass
from pathlib import Path

from esinos.filesystem.storage.bitmap import BlockBitmap
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.metadata.directory import DirectoryEntry

from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import SUPERBLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import INODE_SIZE
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_ENTRY_SIZE
from esinos.filesystem.storage.superblock import DATA_BLOCK_COUNT
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import BLOCK_SIZE
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==================================================
# DIAGNOSTIC MODELS
# ==================================================

@dataclass(frozen=True, slots=True)
class ConsistencyIssue:
    """A detected file system inconsistency."""

    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ConsistencyReport:
    """Immutable file system diagnostic report."""

    issues: tuple[ConsistencyIssue, ...] = ()

    @property
    def is_clean(self) -> bool:
        return not self.issues

    @property
    def error_count(self) -> int:
        return len(self.issues)

    @property
    def status(self) -> str:
        if self.is_clean:
            return "CLEAN"

        if "DISK_IO_ERROR" in self.error_codes:
            return "UNREADABLE"

        return "CORRUPTED"

    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(issue.code for issue in self.issues)

    def has_issue(self, code: str) -> bool:
        return code in self.error_codes


# ==================================================
# IMAGE CONSISTENCY CHECKER
# ==================================================

def check_image(image: bytes) -> ConsistencyReport:
    """Inspect a complete binary image without modifying it."""

    if not isinstance(image, bytes):
        raise TypeError("Disk image must be bytes.")

    issues: list[ConsistencyIssue] = []

    def add_issue(code: str, message: str) -> None:
        issues.append(ConsistencyIssue(code, message))

    # ----------------------------------------------
    # 1. DISK SIZE
    # ----------------------------------------------

    if len(image) != DISK_SIZE:
        add_issue(
            "INVALID_DISK_SIZE",
            f"Expected {DISK_SIZE} bytes, got {len(image)}.",
        )

        return ConsistencyReport(tuple(issues))

    # ----------------------------------------------
    # 2. SUPERBLOCK
    # ----------------------------------------------

    try:
        Superblock.from_bytes(image[:SUPERBLOCK_SIZE])

    except ValueError as error:
        add_issue("INVALID_SUPERBLOCK", str(error))

        # The disk format cannot be trusted.
        return ConsistencyReport(tuple(issues))

    # ----------------------------------------------
    # 3. BLOCK BITMAP
    # ----------------------------------------------

    bitmap = BlockBitmap.from_bytes(
        image[BITMAP_OFFSET:BITMAP_OFFSET + BITMAP_SIZE]
    )

    allocated_blocks = set(bitmap.allocated_blocks)

    # ----------------------------------------------
    # 4. INODE RECORDS
    # ----------------------------------------------

    inodes: dict[int, Inode] = {}
    inode_records_valid = True

    for number in range(INODE_COUNT):
        offset = INODE_TABLE_OFFSET + number * INODE_SIZE

        record = image[offset:offset + INODE_SIZE]

        try:
            inode = Inode.from_bytes(number, record)

        except ValueError as error:
            inode_records_valid = False

            add_issue(
                "INVALID_INODE",
                f"Inode {number}: {error}",
            )

            continue

        if inode.allocated:
            inodes[number] = inode

    # ----------------------------------------------
    # 5. DIRECTORY RECORDS
    # ----------------------------------------------

    directory: dict[int, DirectoryEntry] = {}
    names: dict[str, int] = {}

    directory_records_valid = True

    for number in range(INODE_COUNT):
        offset = (
            DIRECTORY_OFFSET
            + number * DIRECTORY_ENTRY_SIZE
        )

        record = image[
            offset:offset + DIRECTORY_ENTRY_SIZE
        ]

        try:
            entry = DirectoryEntry.from_bytes(record)

        except ValueError as error:
            directory_records_valid = False

            add_issue(
                "INVALID_DIRECTORY_ENTRY",
                f"Directory slot {number}: {error}",
            )

            continue

        if entry is None:
            continue

        if entry.inode_number != number:
            directory_records_valid = False

            add_issue(
                "DIRECTORY_SLOT_MISMATCH",
                f"Slot {number} references inode "
                f"{entry.inode_number}.",
            )

            continue

        if entry.name in names:
            add_issue(
                "DUPLICATE_FILENAME",
                f"Filename {entry.name!r} belongs to "
                f"inodes {names[entry.name]} and {number}.",
            )

        else:
            names[entry.name] = number

        directory[number] = entry

    # ----------------------------------------------
    # 6. BLOCK OWNERSHIP
    # ----------------------------------------------

    owners: dict[int, list[int]] = {}

    for number, inode in inodes.items():
        for block in inode.blocks:
            owners.setdefault(block, []).append(number)

    for block, inode_numbers in sorted(owners.items()):
        if len(inode_numbers) > 1:
            add_issue(
                "SHARED_BLOCK",
                f"Block {block} is owned by "
                f"inodes {inode_numbers}.",
            )

    # ----------------------------------------------
    # 7. DIRECTORY / INODE CONSISTENCY
    # ----------------------------------------------

    if inode_records_valid and directory_records_valid:
        active_inodes = set(inodes)
        directory_inodes = set(directory)

        for number in sorted(active_inodes - directory_inodes):
            add_issue(
                "ORPHAN_INODE",
                f"Allocated inode {number} has no filename.",
            )

        for number in sorted(directory_inodes - active_inodes):
            add_issue(
                "DANGLING_DIRECTORY_ENTRY",
                f"Filename {directory[number].name!r} "
                f"references free inode {number}.",
            )

    # ----------------------------------------------
    # 8. BITMAP / INODE CONSISTENCY
    # ----------------------------------------------

    if inode_records_valid:
        referenced_blocks = set(owners)

        for block in sorted(
            referenced_blocks - allocated_blocks
        ):
            add_issue(
                "REFERENCED_BLOCK_FREE",
                f"Block {block} is referenced but marked free.",
            )

        for block in sorted(
            allocated_blocks - referenced_blocks
        ):
            add_issue(
                "ORPHAN_BLOCK",
                f"Allocated block {block} has no owner.",
            )

        # ------------------------------------------
        # 9. FREE BLOCK SANITIZATION
        # ------------------------------------------

        for block in range(DATA_BLOCK_COUNT):
            if block in allocated_blocks or block in owners:
                continue

            offset = DATA_OFFSET + block * BLOCK_SIZE

            data = image[offset:offset + BLOCK_SIZE]

            if any(data):
                add_issue(
                    "DIRTY_FREE_BLOCK",
                    f"Free block {block} contains residual data.",
                )

    # ----------------------------------------------
    # 10. FILE PADDING VALIDATION
    # ----------------------------------------------

    for number, inode in inodes.items():
        if not inode.blocks:
            continue

        remainder = inode.size % BLOCK_SIZE

        if remainder == 0:
            continue

        last_block = inode.blocks[-1]

        # Avoid attributing padding errors to a shared block.
        if len(owners[last_block]) != 1:
            continue

        offset = DATA_OFFSET + last_block * BLOCK_SIZE

        padding = image[
            offset + remainder:
            offset + BLOCK_SIZE
        ]

        if any(padding):
            add_issue(
                "INVALID_FILE_PADDING",
                f"Inode {number}, block {last_block}: "
                "unused bytes are not zero.",
            )

    return ConsistencyReport(tuple(issues))


# ==================================================
# DISK CONSISTENCY CHECKER
# ==================================================

def check_filesystem(
    path: str | Path,
) -> ConsistencyReport:
    """Check a disk image directly, using read-only access."""

    path = Path(path).absolute()

    try:
        info = path.stat()

        if not stat.S_ISREG(info.st_mode):
            return ConsistencyReport((
                ConsistencyIssue(
                    "DISK_IO_ERROR",
                    "Disk image must be a regular file.",
                ),
            ))

        if info.st_size != DISK_SIZE:
            return ConsistencyReport((
                ConsistencyIssue(
                    "INVALID_DISK_SIZE",
                    f"Expected {DISK_SIZE} bytes, "
                    f"got {info.st_size}.",
                ),
            ))

        with path.open("rb") as handle:
            image = handle.read(DISK_SIZE + 1)

    except OSError as error:
        return ConsistencyReport((
            ConsistencyIssue(
                "DISK_IO_ERROR",
                str(error),
            ),
        ))

    return check_image(image)
