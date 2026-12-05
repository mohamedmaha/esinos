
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



from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.ui.common.layout import (
    metric_strip,
    ratio_bar,
)

from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)

from esinos.ui.common.messages import status_message


FS_DATA_COLOR = "#2DD4BF"
FS_METADATA_COLOR = "#60A5FA"
FS_FRAGMENTATION_COLOR = "#FBBF24"
FS_FREE_COLOR = "#475569"


def _fs_header(title, subtitle, context):

    return Group(
        breadcrumb("File System", context),
        Text(""),
        Text(title, style="filesystem"),
        Text(subtitle, style="muted"),
    )


def _fs_table(*headers):

    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="filesystem",
        border_style="border",
        padding=(0, 1),
    )

    for header in headers:

        table.add_column(
            header,
            justify="center",
            overflow="fold",
        )

    return table


def _fs_bytes(value):

    return f"{value:,} B"


def _fs_filename(name):

    # repr protects control characters while Text
    # prevents Rich markup interpretation.

    return Text(
        repr(name),
        style="filesystem",
        overflow="fold",
    )


# ==================================================
# 3. STORAGE CAPACITY OVERVIEW
# ==================================================

def build_storage_overview(stats, *, width=100):

    bar_width = min(64, width - 14)

    data_details = Text()

    data_details.append(
        f"Allocated: {_fs_bytes(stats.allocated_space)}",
        style="filesystem",
    )

    data_details.append("  |  ", style="muted")

    data_details.append(
        f"Available: {_fs_bytes(stats.free_space)}",
        style="success",
    )

    return Group(
        Text(
            f"Data blocks: {stats.used_blocks}"
            f" / {stats.total_blocks}",
            style="filesystem",
        ),
        ratio_bar(
            stats.used_blocks,
            stats.total_blocks,
            width=bar_width,
            style="filesystem",
        ),
        data_details,
        Text(""),
        Text(
            f"Inodes: {stats.used_inodes}"
            f" / {stats.total_inodes}",
            style="filesystem",
        ),
        ratio_bar(
            stats.used_inodes,
            stats.total_inodes,
            width=bar_width,
            style="filesystem",
        ),
        Text(
            f"Available inodes: {stats.free_inodes}",
            style="muted",
        ),
    )


# ==================================================
# 4. STORAGE EFFICIENCY VISUALIZATION
# ==================================================

def build_storage_efficiency(stats, *, width=100):

    metrics = metric_strip(
        [
            ("Useful Data", _fs_bytes(stats.useful_data)),
            ("Allocated Space", _fs_bytes(stats.allocated_space)),
            (
                "Internal Fragmentation",
                _fs_bytes(stats.internal_fragmentation),
            ),
            (
                "Storage Efficiency",
                f"{stats.storage_efficiency:.2f}%",
            ),
        ],
        width=width,
        accent="filesystem",
    )

    if stats.allocated_space == 0:

        return Group(
            metrics,
            Text(""),
            Text(
                "No data blocks are allocated.",
                style="muted",
            ),
        )

    bar_width = min(72, width - 4)

    useful = (
        2 * stats.useful_data * bar_width
        + stats.allocated_space
    ) // (2 * stats.allocated_space)

    fragmented = bar_width - useful

    bar = Text(no_wrap=True)

    bar.append(
        "█" * useful,
        style=FS_DATA_COLOR,
    )

    bar.append(
        "█" * fragmented,
        style=FS_FRAGMENTATION_COLOR,
    )

    legend = Text()

    legend.append(
        f"Useful data: {stats.storage_efficiency:.2f}%",
        style=FS_DATA_COLOR,
    )

    legend.append("  |  ", style="muted")

    legend.append(
        f"Fragmentation: {stats.fragmentation_rate:.2f}%",
        style=FS_FRAGMENTATION_COLOR,
    )

    return Group(
        metrics,
        Text(""),
        bar,
        legend,
        Text(
            "Scale: allocated data space.",
            style="muted",
        ),
    )


# ==================================================
# 5. CENTERED FILE INVENTORY
# ==================================================

def build_file_inventory(fs, *, width=100):

    _validate_filesystem(fs)

    entries = fs.list_files()
    inodes = fs.get_inode_table()

    if not entries:

        return Panel(
            Group(
                Text(
                    "Directory is empty.",
                    style="muted",
                    justify="center",
                ),
                Text(
                    "Use [1] Create File to add a file.",
                    justify="center",
                ),
            ),
            border_style="border",
            box=box.ROUNDED,
            padding=(1, 1),
        )

    if width >= 72:

        table = _fs_table(
            "Filename",
            "Inode",
            "Size",
            "Blocks",
            "Allocated",
            "Unused",
        )

        for entry in entries:

            inode = inodes[entry.inode_number]

            table.add_row(
                _fs_filename(entry.name),
                Text(f"I{inode.inode_number:02d}"),
                Text(_fs_bytes(inode.size)),
                Text(str(inode.block_count)),
                Text(_fs_bytes(inode.allocated_space)),
                Text(
                    _fs_bytes(
                        inode.allocated_space - inode.size
                    ),
                    style=(
                        "warning"
                        if inode.allocated_space > inode.size
                        else "muted"
                    ),
                ),
            )

    else:

        # Preserve every value at compact widths.

        table = _fs_table(
            "Filename",
            "File details",
        )

        for entry in entries:

            inode = inodes[entry.inode_number]

            details = Text(
                f"Inode: I{inode.inode_number:02d}\n"
                f"Size: {_fs_bytes(inode.size)}\n"
                f"Blocks: {inode.block_count}\n"
                f"Allocated: "
                f"{_fs_bytes(inode.allocated_space)}\n"
                f"Unused: "
                f"{_fs_bytes(inode.allocated_space - inode.size)}"
            )

            table.add_row(
                _fs_filename(entry.name),
                details,
            )

    return table


# ==================================================
# 6. COMPLETE ROOT DIRECTORY DASHBOARD
# ==================================================

def build_visual_file_listing(fs, *, width=100):

    _validate_filesystem(fs)

    width = min(width, 112)

    stats = fs.get_statistics()

    return Constrain(
        Group(
            _fs_header(
                "File Explorer",
                "Root directory / Inode-based storage",
                "Root Directory",
            ),
            Text(""),
            Text(
                f"Disk: {str(fs.path)!r}",
                style="muted",
                overflow="fold",
            ),
            Text(""),
            metric_strip(
                [
                    (
                        "Files",
                        f"{stats.file_count} / {stats.total_inodes}",
                    ),
                    (
                        "Useful Data",
                        _fs_bytes(stats.useful_data),
                    ),
                    (
                        "Data Blocks",
                        f"{stats.used_blocks} / {stats.total_blocks}",
                    ),
                ],
                width=width,
                accent="filesystem",
            ),
            Text(""),
            section_title(
                "01 / ROOT DIRECTORY",
                style="filesystem",
            ),
            Text(
                "/",
                style="filesystem",
            ),
            build_file_inventory(
                fs,
                width=width,
            ),
            Text(""),
            Text(
                f"Total Files: {stats.file_count}",
                style="muted",
            ),
            Text(""),
            section_title(
                "02 / STORAGE EFFICIENCY",
                style="filesystem",
            ),
            build_storage_efficiency(
                stats,
                width=width,
            ),
            Text(""),
            section_title(
                "03 / AVAILABLE CAPACITY",
                style="filesystem",
            ),
            build_storage_overview(
                stats,
                width=width,
            ),
            Text(""),
            status_message(
                "Directory inspection completed.",
                level="success",
            ),
        ),
        width=width,
    )


# ==================================================
# 7. RESPONSIVE NAVIGATION PANELS
# ==================================================

def _fs_navigation_panel(title, operations, *, accent="filesystem"):

    table = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    table.add_column(
        width=4,
        no_wrap=True,
    )

    table.add_column(ratio=1)

    for number, label in operations:

        style = (
            "error" if number == 11
            else "muted" if number == 0
            else accent
        )

        table.add_row(
            Text(f"[{number}]", style=style),
            Text(label),
        )

    return Panel(
        table,
        title=Text(title, style=accent),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


def build_filesystem_navigation(*, width=100):

    operations = _fs_navigation_panel(
        "FILE OPERATIONS",
        (
            (1, "Create File"),
            (2, "Read File"),
            (3, "Write File"),
            (4, "Delete File"),
            (5, "List Files"),
        ),
    )

    inspection = _fs_navigation_panel(
        "DISK INSPECTION",
        (
            (6, "Show Inode Table"),
            (7, "Show Block Bitmap"),
            (8, "Show Disk Map"),
            (9, "Disk Statistics"),
            (10, "Check File System Consistency"),
        ),
    )

    administration = _fs_navigation_panel(
        "ADMINISTRATION & NAVIGATION",
        (
            (11, "Format Virtual Disk"),
            (0, "Back to Main Menu"),
        ),
        accent="muted",
    )

    if width >= 104:

        grid = Table.grid(
            expand=True,
            padding=(0, 1),
            pad_edge=False,
        )

        grid.add_column(ratio=1)
        grid.add_column(ratio=1)

        grid.add_row(
            operations,
            inspection,
        )

        return Group(
            grid,
            Text(""),
            administration,
        )

    return Group(
        operations,
        Text(""),
        inspection,
        Text(""),
        administration,
    )


# ==================================================
# 8. ULTIMATE FILE SYSTEM HOME
# ==================================================

def build_filesystem_home(
    path,
    *,
    fs=None,
    error=None,
    width=100,
):

    width = min(width, 112)

    elements = [
        _fs_header(
            "File System Explorer",
            "Inode-based virtual storage",
            "Home",
        ),
        Text(""),
        Text(
            f"Disk: {str(path)!r}",
            style="muted",
            overflow="fold",
        ),
        Text(""),
    ]

    if fs is None:

        # Never hide the diagnostic menu when
        # the disk cannot be opened.

        elements.extend([
            Panel(
                Group(
                    Text(
                        "DISK UNAVAILABLE",
                        style="error",
                    ),
                    Text(
                        repr(str(error))
                        if error is not None
                        else "Unable to open virtual disk.",
                        overflow="fold",
                    ),
                    Text(""),
                    Text(
                        "Use [10] to diagnose the disk.",
                        style="warning",
                    ),
                ),
                border_style="error",
                box=box.ROUNDED,
                padding=(1, 1),
            ),
            Text(""),
        ])

    else:

        _validate_filesystem(fs)

        stats = fs.get_statistics()

        elements.extend([
            Text(
                "ACCESSIBLE",
                style="success",
            ),
            Text(
                "Full consistency check: option [10].",
                style="muted",
            ),
            Text(""),
            metric_strip(
                [
                    ("Disk Image", _fs_bytes(stats.disk_size)),
                    ("Data Capacity", _fs_bytes(stats.data_capacity)),
                    (
                        "Files",
                        f"{stats.file_count} / {stats.total_inodes}",
                    ),
                    (
                        "Data Blocks",
                        f"{stats.used_blocks} / {stats.total_blocks}",
                    ),
                ],
                width=width,
                accent="filesystem",
            ),
            Text(""),
            section_title(
                "01 / STORAGE OVERVIEW",
                style="filesystem",
            ),
            build_storage_overview(
                stats,
                width=width,
            ),
            Text(""),
        ])

        if stats.inode_table_full:

            elements.append(
                status_message(
                    "Inode table is full.",
                    level="warning",
                )
            )

        if stats.data_area_full:

            elements.append(
                status_message(
                    "Data area is full.",
                    level="warning",
                )
            )

    elements.extend([
        Text(""),
        section_title(
            "02 / FILE SYSTEM OPERATIONS",
            style="filesystem",
        ),
        build_filesystem_navigation(
            width=width,
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )
