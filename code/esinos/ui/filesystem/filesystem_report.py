
from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.analysis.consistency import ConsistencyReport

from esinos.filesystem.storage.superblock import SUPERBLOCK_SIZE
from esinos.filesystem.storage.superblock import BITMAP_OFFSET
from esinos.filesystem.storage.superblock import BITMAP_SIZE
from esinos.filesystem.storage.superblock import INODE_TABLE_OFFSET
from esinos.filesystem.storage.superblock import INODE_TABLE_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import DATA_OFFSET
from esinos.filesystem.storage.superblock import DATA_SIZE


REPORT_WIDTH = 76
BLOCKS_PER_ROW = 16


# ==================================================
# SHARED REPORT UTILITIES
# ==================================================

def _validate_filesystem(fs: FileSystem) -> None:
    if not isinstance(fs, FileSystem):
        raise TypeError("Expected a FileSystem instance.")


def _header(title: str) -> list[str]:
    return [
        "=" * REPORT_WIDTH,
        f"ESINOS | {title}",
        "=" * REPORT_WIDTH,
    ]


def _progress_bar(
    percentage: float,
    width: int = 30,
) -> str:
    filled = round(percentage / 100 * width)

    return (
        "[" + "#" * filled
        + "." * (width - filled) + "]"
    )


def _format_blocks(blocks: tuple[int, ...]) -> str:
    if not blocks:
        return "-"

    return ", ".join(str(block) for block in blocks)


# ==================================================
# FILE LISTING
# ==================================================

def render_file_listing(fs: FileSystem) -> str:
    """Render all files in the root directory."""

    _validate_filesystem(fs)

    entries = fs.list_files()
    inodes = fs.get_inode_table()

    lines = _header("ROOT DIRECTORY")

    if not entries:
        lines.append("Directory is empty.")
    else:
        lines.append(
            f"{'Inode':<8}"
            f"{'Size (B)':<12}"
            f"{'Blocks':<9}"
            "Filename"
        )

        lines.append("-" * REPORT_WIDTH)

        for entry in entries:
            inode = inodes[entry.inode_number]

            lines.append(
                f"{inode.inode_number:<8}"
                f"{inode.size:<12}"
                f"{inode.block_count:<9}"
                f"{entry.name!r}"
            )

    lines.extend([
        "-" * REPORT_WIDTH,
        f"Total Files: {len(entries)}",
        "=" * REPORT_WIDTH,
    ])

    return "\n".join(lines)


# ==================================================
# INODE TABLE REPORT
# ==================================================

def render_inode_table(fs: FileSystem) -> str:
    """Render the complete inode table."""

    _validate_filesystem(fs)

    inodes = fs.get_inode_table()

    names = {
        entry.inode_number: entry.name
        for entry in fs.list_files()
    }

    lines = _header("INODE TABLE")

    lines.append(
        f"{'Inode':<7}"
        f"{'Status':<8}"
        f"{'Size':<7}"
        f"{'Count':<7}"
        f"{'Direct Blocks':<36}"
        "Filename"
    )

    lines.append("-" * REPORT_WIDTH)

    for inode in inodes:
        status = "USED" if inode.allocated else "FREE"

        name = names.get(inode.inode_number)

        filename = repr(name) if name is not None else "-"

        lines.append(
            f"{inode.inode_number:<7}"
            f"{status:<8}"
            f"{inode.size:<7}"
            f"{inode.block_count:<7}"
            f"{_format_blocks(inode.blocks):<36}"
            f"{filename}"
        )

    used = sum(inode.allocated for inode in inodes)

    lines.extend([
        "-" * REPORT_WIDTH,
        f"Total Inodes: {len(inodes)}",
        f"Used Inodes: {used}",
        f"Free Inodes: {len(inodes) - used}",
        "=" * REPORT_WIDTH,
    ])

    return "\n".join(lines)


# ==================================================
# BLOCK BITMAP REPORT
# ==================================================

def render_block_bitmap(fs: FileSystem) -> str:
    """Render the allocation status of every data block."""

    _validate_filesystem(fs)

    bitmap = fs.get_block_bitmap()

    lines = _header("BLOCK BITMAP")

    lines.append("Legend: 0 = FREE | 1 = ALLOCATED")
    lines.append("")

    for start in range(0, len(bitmap), BLOCKS_PER_ROW):
        group = bitmap[start:start + BLOCKS_PER_ROW]

        end = start + len(group) - 1

        bits = " ".join(
            "1" if allocated else "0"
            for allocated in group
        )

        lines.append(
            f"B{start:03d}-B{end:03d}: {bits}"
        )

    used = sum(bitmap)
    free = len(bitmap) - used

    utilization = used / len(bitmap) * 100

    lines.extend([
        "-" * REPORT_WIDTH,
        f"Total Blocks: {len(bitmap)}",
        f"Used Blocks: {used}",
        f"Free Blocks: {free}",
        f"Utilization: {utilization:.2f}%",
        "=" * REPORT_WIDTH,
    ])

    return "\n".join(lines)


# ==================================================
# PHYSICAL DISK MAP
# ==================================================

def render_disk_map(fs: FileSystem) -> str:
    """Render disk regions and physical block ownership."""

    _validate_filesystem(fs)

    owners = fs.get_block_owners()

    entries = fs.list_files()

    regions = (
        ("Superblock", 0, SUPERBLOCK_SIZE),
        ("Block Bitmap", BITMAP_OFFSET, BITMAP_SIZE),
        ("Inode Table", INODE_TABLE_OFFSET, INODE_TABLE_SIZE),
        ("Root Directory", DIRECTORY_OFFSET, DIRECTORY_SIZE),
        ("Data Area", DATA_OFFSET, DATA_SIZE),
    )

    lines = _header("PHYSICAL DISK MAP")

    lines.append(
        f"{'Region':<20}"
        f"{'Start':>10}"
        f"{'End':>10}"
        f"{'Size (B)':>12}"
    )

    lines.append("-" * REPORT_WIDTH)

    for name, start, size in regions:
        end = start + size - 1

        lines.append(
            f"{name:<20}"
            f"{start:>10}"
            f"{end:>10}"
            f"{size:>12}"
        )

    lines.extend([
        "",
        "DATA BLOCK OWNERSHIP",
        "Legend: --- = FREE | Ixx = Owner inode",
        "",
    ])

    for start in range(0, len(owners), 8):
        group = owners[start:start + 8]

        end = start + len(group) - 1

        cells = " ".join(
            "---" if owner is None else f"I{owner:02d}"
            for owner in group
        )

        lines.append(
            f"B{start:03d}-B{end:03d}: {cells}"
        )

    lines.extend([
        "",
        "INODE OWNERS",
    ])

    if not entries:
        lines.append("No files.")

    for entry in entries:
        lines.append(
            f"I{entry.inode_number:02d}: {entry.name!r}"
        )

    lines.append("=" * REPORT_WIDTH)

    return "\n".join(lines)


# ==================================================
# FILE SYSTEM STATISTICS
# ==================================================

def render_filesystem_statistics(fs: FileSystem) -> str:
    """Render complete storage and allocation statistics."""

    _validate_filesystem(fs)

    stats = fs.get_statistics()

    lines = _header("FILE SYSTEM STATISTICS")

    lines.extend([
        "",
        "DISK CONFIGURATION",
        f"Disk Image Size: {stats.disk_size} B",
        f"Metadata Size: {stats.metadata_size} B",
        f"Data Capacity: {stats.data_capacity} B",
        f"Block Size: {stats.block_size} B",
        "",
        "INODE STATISTICS",
        f"Total Inodes: {stats.total_inodes}",
        f"Used Inodes: {stats.used_inodes}",
        f"Free Inodes: {stats.free_inodes}",
        f"Inode Utilization: {stats.inode_utilization:.2f}%",
        _progress_bar(stats.inode_utilization),
        "",
        "BLOCK STATISTICS",
        f"Total Blocks: {stats.total_blocks}",
        f"Used Blocks: {stats.used_blocks}",
        f"Free Blocks: {stats.free_blocks}",
        f"Block Utilization: {stats.block_utilization:.2f}%",
        _progress_bar(stats.block_utilization),
        "",
        "STORAGE STATISTICS",
        f"Useful Data: {stats.useful_data} B",
        f"Allocated Space: {stats.allocated_space} B",
        f"Free Space: {stats.free_space} B",
        f"Internal Fragmentation: {stats.internal_fragmentation} B",
        f"Fragmentation Rate: {stats.fragmentation_rate:.2f}%",
        f"Storage Efficiency: {stats.storage_efficiency:.2f}%",
        f"Data Utilization: {stats.data_utilization:.2f}%",
        "",
        "CAPACITY STATUS",
        f"Inode Table: {'FULL' if stats.inode_table_full else 'AVAILABLE'}",
        f"Data Area: {'FULL' if stats.data_area_full else 'AVAILABLE'}",
    ])

    if stats.allocated_space == 0:
        lines.append(
            "Note: No data blocks are allocated."
        )

    lines.append("=" * REPORT_WIDTH)

    return "\n".join(lines)


# ==================================================
# CONSISTENCY REPORT
# ==================================================

def render_consistency_report(
    report: ConsistencyReport,
) -> str:
    """Render an independent file system diagnostic."""

    if not isinstance(report, ConsistencyReport):
        raise TypeError(
            "Expected a ConsistencyReport instance."
        )

    lines = _header("FILE SYSTEM CHECKER")

    lines.extend([
        f"Status: {report.status}",
        f"Detected Errors: {report.error_count}",
        "-" * REPORT_WIDTH,
    ])

    if report.is_clean:
        lines.append("No inconsistencies detected.")

    else:
        for number, issue in enumerate(
            report.issues,
            start=1,
        ):
            lines.extend([
                f"{number}. [{issue.code}]",
                f"   {issue.message}",
            ])

    lines.extend([
        "-" * REPORT_WIDTH,
        "Mode: READ ONLY",
        "No automatic repair performed.",
        "=" * REPORT_WIDTH,
    ])

    return "\n".join(lines)
