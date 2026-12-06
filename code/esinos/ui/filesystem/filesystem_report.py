"""Plain-text and Rich reports for the ESINOS file system."""

from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.analysis.consistency import ConsistencyReport

from esinos.filesystem.storage.superblock import (
    SUPERBLOCK_SIZE,
    BITMAP_OFFSET,
    BITMAP_SIZE,
    INODE_TABLE_OFFSET,
    INODE_TABLE_SIZE,
    DIRECTORY_OFFSET,
    DIRECTORY_SIZE,
    DATA_OFFSET,
    DATA_SIZE,
)


REPORT_WIDTH = 76
BLOCKS_PER_ROW = 16


# ==================================================
# SHARED REPORT UTILITIES
# ==================================================

def _validate_filesystem(fs: FileSystem) -> None:
    """Validate the filesystem object used by a text report."""

    if not isinstance(fs, FileSystem):
        raise TypeError("Expected a FileSystem instance.")


def _header(title: str) -> list[str]:
    """Build the shared heading for a text report."""

    return [
        "=" * REPORT_WIDTH,
        f"ESINOS | {title}",
        "=" * REPORT_WIDTH,
    ]


def _progress_bar(
    percentage: float,
    width: int = 30,
) -> str:
    """Build a plain-text percentage bar."""

    filled = round(percentage / 100 * width)

    return (
        "[" + "#" * filled
        + "." * (width - filled) + "]"
    )


def _format_blocks(blocks: tuple[int, ...]) -> str:
    """Format block numbers for text reports."""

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

    """Build the shared header for filesystem views."""

    return Group(
        breadcrumb("File System", context),
        Text(""),
        Text(title, style="filesystem"),
        Text(subtitle, style="muted"),
    )


def _fs_table(*headers):

    """Build a filesystem table with centered columns."""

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

    """Format a byte count for display."""

    return f"{value:,} B"


def _fs_filename(name):

    # repr protects control characters while Text
    # prevents Rich markup interpretation.

    """Render a filename safely as literal text."""

    return Text(
        repr(name),
        style="filesystem",
        overflow="fold",
    )


# ==================================================
# 3. STORAGE CAPACITY OVERVIEW
# ==================================================

def build_storage_overview(stats, *, width=100):

    """Build the storage overview view."""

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

    """Build the storage efficiency view."""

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

    """Build the file inventory view."""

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

    """Build the visual file listing."""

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

    """Build a filesystem navigation panel."""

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

    """Build the filesystem navigation view."""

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

    """Build the filesystem home screen."""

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



from esinos.filesystem.storage.superblock import (
    BLOCK_SIZE,
    INODE_COUNT,
    INODE_SIZE,
    DIRECT_POINTERS,
    DATA_BLOCK_COUNT,
    DISK_SIZE,
)

from esinos.filesystem.metadata.inode import (
    Inode,
    UNUSED_POINTER,
    RESERVED_SIZE,
)

from esinos.ui.common.layout import process_palette


DISK_REGIONS = (
    ("Superblock", 0, SUPERBLOCK_SIZE, "#F87171"),
    ("Block Bitmap", BITMAP_OFFSET, BITMAP_SIZE, "#FBBF24"),
    ("Inode Table", INODE_TABLE_OFFSET, INODE_TABLE_SIZE, "#60A5FA"),
    ("Root Directory", DIRECTORY_OFFSET, DIRECTORY_SIZE, "#C084FC"),
    ("Data Area", DATA_OFFSET, DATA_SIZE, "#2DD4BF"),
)


def inode_label(number):

    """Format an inode label."""

    return f"I{number:02d}"


def block_label(number):

    """Format a block label."""

    return f"B{number:03d}"


def inode_palette():

    """Build the inode color palette."""

    return process_palette(
        [inode_label(i) for i in range(INODE_COUNT)]
    )


def block_disk_offset(block):

    """Return the disk offset of a data block."""

    if type(block) is not int:
        raise TypeError("Block number must be an integer.")

    if not 0 <= block < DATA_BLOCK_COUNT:
        raise ValueError("Invalid data block number.")

    return DATA_OFFSET + block * BLOCK_SIZE


# ==================================================
# 3. RESPONSIVE INODE ALLOCATION MAP
# ==================================================

def build_inode_allocation_map(fs, *, width=100):

    """Build the inode allocation map."""

    _validate_filesystem(fs)

    inodes = fs.get_inode_table()

    palette = inode_palette()

    columns = min(
        8,
        max(2, width // 15),
    )

    grid = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    for _ in range(columns):

        grid.add_column(ratio=1)

    panels = []

    for inode in inodes:

        label = inode_label(inode.inode_number)

        color = (
            palette[label]
            if inode.allocated
            else "muted"
        )

        panel = Panel(
            Group(
                Text(
                    label,
                    style=color,
                    justify="center",
                ),
                Text(
                    "USED" if inode.allocated else "FREE",
                    style=(
                        "success"
                        if inode.allocated
                        else "muted"
                    ),
                    justify="center",
                ),
                Text(
                    f"{inode.block_count} block(s)",
                    justify="center",
                    style="muted",
                ),
            ),
            border_style=(
                color if inode.allocated else "border"
            ),
            box=box.ROUNDED,
            padding=(0, 0),
        )

        panels.append(panel)

    for start in range(0, len(panels), columns):

        row = panels[start:start + columns]

        row.extend(
            Text("")
            for _ in range(columns - len(row))
        )

        grid.add_row(*row)

        if start + columns < len(panels):

            grid.add_row(
                *[Text("") for _ in range(columns)]
            )

    return grid


# ==================================================
# 4. COMPLETE CENTERED INODE INVENTORY
# ==================================================

def build_inode_inventory(fs, *, width=100):

    """Build the inode inventory view."""

    _validate_filesystem(fs)

    inodes = fs.get_inode_table()

    names = {
        entry.inode_number: entry.name
        for entry in fs.list_files()
    }

    palette = inode_palette()

    if width >= 90:

        table = _fs_table(
            "Inode",
            "Status",
            "Size (B)",
            "Blocks",
            "Direct Pointers",
            "Filename",
        )

    else:

        table = _fs_table(
            "Inode",
            "Metadata",
            "Filename",
        )

    for inode in inodes:

        label = inode_label(inode.inode_number)

        name = names.get(inode.inode_number)

        owner = (
            _fs_filename(name)
            if name is not None
            else Text("-", style="muted")
        )

        pointers = (
            ", ".join(map(str, inode.blocks))
            if inode.blocks
            else "-"
        )

        identifier = Text(
            label,
            style=(
                palette[label]
                if inode.allocated
                else "muted"
            ),
        )

        status = Text(
            "USED" if inode.allocated else "FREE",
            style=(
                "success"
                if inode.allocated
                else "muted"
            ),
        )

        if width >= 90:

            table.add_row(
                identifier,
                status,
                Text(str(inode.size)),
                Text(str(inode.block_count)),
                Text(pointers),
                owner,
            )

        else:

            metadata = Text()

            metadata.append(status)

            metadata.append(
                f"\nSize: {inode.size} B"
                f"\nBlocks: {inode.block_count}"
                f"\nPointers: {pointers}"
            )

            table.add_row(
                identifier,
                metadata,
                owner,
            )

    return table


# ==================================================
# 5. LOGICAL POINTER AND BLOCK MAPPING
# ==================================================

def build_inode_mapping(inode, filename, *, width=100):
    """Inspect one allocated inode without reading file content."""

    if not isinstance(inode, Inode):
        raise TypeError("Expected an Inode instance.")

    if not inode.allocated:
        raise ValueError("Cannot inspect an unallocated file.")

    palette = inode_palette()

    identifier = inode_label(inode.inode_number)

    color = palette[identifier]

    # Preserve logical pointer order.
    # Never sort the physical block numbers.

    pointers = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    columns = 8 if width >= 90 else 4

    for _ in range(columns):

        pointers.add_column(ratio=1)

    cells = []

    for index in range(DIRECT_POINTERS):

        allocated = index < inode.block_count

        block = (
            inode.blocks[index]
            if allocated
            else None
        )

        cells.append(
            Panel(
                Group(
                    Text(
                        f"PTR {index}",
                        style="muted",
                        justify="center",
                    ),
                    Text(
                        block_label(block)
                        if allocated
                        else "UNUSED",
                        style=color if allocated else "muted",
                        justify="center",
                    ),
                ),
                border_style=(
                    color if allocated else "border"
                ),
                box=box.ROUNDED,
                padding=(0, 0),
            )
        )

    for start in range(0, len(cells), columns):

        pointers.add_row(
            *cells[start:start + columns]
        )

    details = _fs_table(
        "Logical",
        "Block",
        "Disk Offset",
        "Data (B)",
        "Unused (B)",
    )

    for index, block in enumerate(inode.blocks):

        # A file's final block may be partially used.

        useful = min(
            BLOCK_SIZE,
            max(0, inode.size - index * BLOCK_SIZE),
        )

        unused = BLOCK_SIZE - useful

        details.add_row(
            Text(str(index)),
            Text(block_label(block), style=color),
            Text(str(block_disk_offset(block))),
            Text(str(useful), style="filesystem"),
            Text(
                str(unused),
                style="warning" if unused else "muted",
            ),
        )

    metrics = metric_strip(
        [
            ("File Size", _fs_bytes(inode.size)),
            ("Allocated", _fs_bytes(inode.allocated_space)),
            (
                "Fragmentation",
                _fs_bytes(inode.internal_fragmentation),
            ),
        ],
        width=width - 4,
        accent="filesystem",
    )

    elements = [
        _fs_filename(filename),
        Text(
            f"{identifier} / {inode.block_count} direct blocks",
            style=color,
        ),
        Text(""),
        metrics,
        Text(""),
        Text("DIRECT POINTERS", style="filesystem"),
        pointers,
    ]

    if inode.block_count:

        elements.extend([
            Text(""),
            Text("LOGICAL BLOCK ORDER", style="filesystem"),
            details,
            Text(
                "Disk offset = data offset + block number * block size.",
                style="muted",
            ),
        ])

    else:

        elements.extend([
            Text(""),
            Text(
                "Empty file: inode allocated, no data blocks.",
                style="muted",
            ),
        ])

    return Panel(
        Group(*elements),
        title=Text(
            f"FILE MAPPING / {identifier}",
            style=color,
        ),
        title_align="left",
        border_style=color,
        box=box.ROUNDED,
        padding=(1, 1),
    )


# ==================================================
# 6. INODE BINARY FORMAT
# ==================================================

def build_inode_binary_format():

    """Build the inode binary format view."""

    table = _fs_table(
        "Field",
        "Relative Offset",
        "Size (B)",
    )

    fields = (
        ("Allocation Status", 0, 4),
        ("File Size", 4, 4),
        ("Block Count", 8, 4),
        (
            "Direct Pointers",
            12,
            DIRECT_POINTERS * 4,
        ),
        (
            "Reserved",
            12 + DIRECT_POINTERS * 4,
            RESERVED_SIZE,
        ),
    )

    for name, offset, size in fields:

        table.add_row(
            Text(name),
            Text(str(offset)),
            Text(str(size)),
        )

    table.add_row(
        Text("TOTAL", style="filesystem"),
        Text("-"),
        Text(
            str(INODE_SIZE),
            style="filesystem",
        ),
    )

    return Group(
        table,
        Text(
            "Encoding: little-endian unsigned integers.",
            style="muted",
        ),
        Text(
            f"Unused allocated-inode pointers: "
            f"0x{UNUSED_POINTER:08X}",
            style="muted",
        ),
        Text(
            "Free inode records contain only zero bytes.",
            style="muted",
        ),
    )


# ==================================================
# 7. COMPLETE INODE INSPECTOR
# ==================================================

def build_visual_inode_table(fs, *, width=100):

    """Build the visual inode table report."""

    _validate_filesystem(fs)

    width = min(width, 112)

    stats = fs.get_statistics()

    inodes = fs.get_inode_table()

    names = {
        entry.inode_number: entry.name
        for entry in fs.list_files()
    }

    elements = [
        _fs_header(
            "Inode Inspector",
            f"{INODE_COUNT} inode slots / "
            f"{INODE_SIZE} B per record / "
            f"{DIRECT_POINTERS} direct pointers",
            "Inodes",
        ),
        Text(""),
        metric_strip(
            [
                ("Total Inodes", stats.total_inodes),
                ("Allocated", stats.used_inodes),
                ("Available", stats.free_inodes),
                ("Utilization", f"{stats.inode_utilization:.2f}%"),
            ],
            width=width,
            accent="filesystem",
        ),
        Text(""),
        section_title(
            "01 / INODE ALLOCATION MAP",
            style="filesystem",
        ),
        build_inode_allocation_map(
            fs, width=width
        ),
        Text(""),
        section_title(
            "02 / INODE TABLE",
            style="filesystem",
        ),
        build_inode_inventory(
            fs, width=width
        ),
        Text(""),
        section_title(
            "03 / DIRECT BLOCK MAPPING",
            style="filesystem",
        ),
    ]

    allocated = [
        inode for inode in inodes
        if inode.allocated
    ]

    if not allocated:

        elements.append(
            Text(
                "No allocated inodes.",
                style="muted",
            )
        )

    else:

        for inode in allocated:

            elements.extend([
                build_inode_mapping(
                    inode,
                    names[inode.inode_number],
                    width=width,
                ),
                Text(""),
            ])

    elements.extend([
        Text(""),
        section_title(
            "04 / INODE BINARY FORMAT",
            style="filesystem",
        ),
        build_inode_binary_format(),
        Text(""),
        status_message(
            "Inode inspection completed.",
            level="success",
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 8. PROPORTIONAL BINARY DISK LAYOUT
# ==================================================

def disk_region_boundaries(width):

    """Calculate display boundaries for disk regions."""

    if type(width) is not int or width <= 0:
        raise ValueError("Width must be a positive integer.")

    addresses = [
        start for _, start, _, _ in DISK_REGIONS
    ] + [DISK_SIZE]

    return tuple(
        (2 * address * width + DISK_SIZE)
        // (2 * DISK_SIZE)
        for address in addresses
    )


def build_disk_layout(*, width=100):

    """Build the disk layout view."""

    chart_width = max(1, min(100, width - 4))

    boundaries = disk_region_boundaries(chart_width)

    bar = Text(no_wrap=True)

    hidden = []

    table = _fs_table(
        "Region", "Size (B)", "Share"
    )

    for index, (name, _, size, color) in enumerate(
        DISK_REGIONS
    ):

        cells = boundaries[index + 1] - boundaries[index]

        if cells == 0:

            hidden.append(name)

        bar.append(
            "█" * cells,
            style=color,
        )

        table.add_row(
            Text("■ " + name, style=color),
            Text(str(size)),
            Text(f"{size / DISK_SIZE:.2%}"),
        )

    elements = [
        bar,
        Text(
            f"0 B | {DISK_SIZE:,} B total",
            style="muted",
        ),
        Text(""),
        table,
    ]

    if hidden:

        elements.append(
            Text(
                "Below chart resolution: " + ", ".join(hidden),
                style="warning",
            )
        )

    elements.append(
        Text(
            "Exact region offsets are listed below.",
            style="muted",
        )
    )

    return Group(*elements)


# ==================================================
# 9. EXACT DISK REGION INVENTORY
# ==================================================

def build_disk_region_inventory():

    """Build the disk region inventory view."""

    table = _fs_table(
        "Region",
        "Start",
        "End*",
        "Size (B)",
    )

    for name, start, size, color in DISK_REGIONS:

        table.add_row(
            Text(name, style=color),
            Text(str(start)),
            Text(str(start + size)),
            Text(str(size)),
        )

    table.add_row(
        Text("TOTAL", style="filesystem"),
        Text("0"),
        Text(str(DISK_SIZE)),
        Text(str(DISK_SIZE)),
    )

    return Group(
        table,
        Text(
            "Address ranges: [start, end), end excluded.",
            style="muted",
        ),
    )


# ==================================================
# 10. COMPLETE BLOCK OWNERSHIP MAP
# ==================================================

def build_block_ownership(fs, *, width=100):

    """Build the block ownership view."""

    _validate_filesystem(fs)

    owners = fs.get_block_owners()

    palette = inode_palette()

    columns = 8 if width >= 90 else 4

    grid = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    for _ in range(columns):

        grid.add_column(
            ratio=1,
            justify="center",
        )

    for start in range(0, len(owners), columns):

        row = []

        for block in range(
            start,
            min(start + columns, len(owners)),
        ):

            owner = owners[block]

            label = (
                inode_label(owner)
                if owner is not None
                else "FREE"
            )

            row.append(
                Panel(
                    Group(
                        Text(
                            block_label(block),
                            style="muted",
                            justify="center",
                        ),
                        Text(
                            label,
                            style=(
                                palette[label]
                                if owner is not None
                                else "muted"
                            ),
                            justify="center",
                        ),
                    ),
                    border_style=(
                        palette[label]
                        if owner is not None
                        else "border"
                    ),
                    box=box.ROUNDED,
                    padding=(0, 0),
                )
            )

        row.extend(
            Text("")
            for _ in range(columns - len(row))
        )

        grid.add_row(*row)

    legend = _fs_table("Inode", "Filename")

    entries = fs.list_files()

    for entry in entries:

        label = inode_label(entry.inode_number)

        legend.add_row(
            Text(label, style=palette[label]),
            _fs_filename(entry.name),
        )

    elements = [
        grid,
        Text(""),
        Text(
            "FREE = unallocated data block.",
            style="muted",
        ),
        Text(""),
        Text("INODE OWNERS", style="filesystem"),
    ]

    if entries:

        elements.append(legend)

    else:

        elements.append(
            Text("No files.", style="muted")
        )

    return Group(*elements)


# ==================================================
# 11. COMPLETE PHYSICAL DISK DASHBOARD
# ==================================================

def build_visual_disk_map(fs, *, width=100):

    """Build the visual disk map report."""

    _validate_filesystem(fs)

    width = min(width, 112)

    stats = fs.get_statistics()

    superblock = fs.superblock

    return Constrain(
        Group(
            _fs_header(
                "Physical Disk Structure",
                "Inode-based binary disk layout",
                "Disk Map",
            ),
            Text(""),
            Text(
                f"Magic: {superblock.magic.decode('ascii')}"
                f" / Format version: {superblock.version}"
                " / Little-endian",
                style="muted",
            ),
            Text(""),
            metric_strip(
                [
                    ("Disk Image", _fs_bytes(stats.disk_size)),
                    ("Metadata", _fs_bytes(stats.metadata_size)),
                    ("Data Area", _fs_bytes(stats.data_capacity)),
                    ("Block Size", _fs_bytes(stats.block_size)),
                ],
                width=width,
                accent="filesystem",
            ),
            Text(""),
            section_title(
                "01 / BINARY DISK LAYOUT",
                style="filesystem",
            ),
            build_disk_layout(width=width),
            Text(""),
            section_title(
                "02 / REGION INVENTORY",
                style="filesystem",
            ),
            build_disk_region_inventory(),
            Text(""),
            section_title(
                "03 / DATA BLOCK OWNERSHIP",
                style="filesystem",
            ),
            build_block_ownership(
                fs, width=width
            ),
            Text(""),
            section_title(
                "04 / CAPACITY OVERVIEW",
                style="filesystem",
            ),
            build_storage_overview(
                stats, width=width
            ),
            Text(""),
            status_message(
                "Disk inspection completed.",
                level="success",
            ),
        ),
        width=width,
    )



from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
    BITMAP_SIZE,
    BLOCK_SIZE,
    DATA_BLOCK_COUNT,
)

from esinos.filesystem.analysis.statistics import (
    FileSystemStatistics,
)


def bitmap_bytes(bitmap):
    """Encode a bitmap snapshot using LSB-first ordering."""

    bitmap = tuple(bitmap)

    if len(bitmap) != DATA_BLOCK_COUNT:
        raise ValueError("Invalid bitmap length.")

    if any(type(bit) is not bool for bit in bitmap):
        raise TypeError("Expected boolean allocation states.")

    return bytes(
        sum(
            int(bitmap[start + bit]) << bit
            for bit in range(8)
        )
        for start in range(0, len(bitmap), 8)
    )


# ==================================================
# 3. COMPLETE ALLOCATION BITMAP
# ==================================================

def build_bitmap_matrix(bitmap, *, width=100):
    """Display every data block in ascending block order."""

    bitmap = tuple(bitmap)

    # Validate the complete snapshot.

    bitmap_bytes(bitmap)

    per_row = 16 if width >= 64 else 8

    table = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    table.add_column(
        "Block range",
        justify="center",
        no_wrap=True,
    )

    table.add_column(
        justify="center",
        ratio=1,
    )

    for start in range(0, len(bitmap), per_row):

        chunk = bitmap[start:start + per_row]

        bits = Text(no_wrap=True)

        for index, allocated in enumerate(chunk):

            if index:
                bits.append(" ")

            bits.append(
                "1" if allocated else "0",
                style=(
                    FS_DATA_COLOR if allocated else "muted"
                ),
            )

        table.add_row(
            Text(
                f"B{start:03d}-B{start + len(chunk) - 1:03d}",
                style="muted",
            ),
            bits,
        )

        # Separate groups visually.

        if start + per_row < len(bitmap):
            table.add_row(Text(""), Text(""))

    legend = Text.assemble(
        ("1 = ALLOCATED", FS_DATA_COLOR),
        ("   |   ", "muted"),
        ("0 = FREE", "muted"),
    )

    return Panel(
        Group(
            table,
            Text(""),
            legend,
        ),
        title=Text(
            "128-BIT ALLOCATION MAP",
            style="filesystem",
        ),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(1, 1),
    )


# ==================================================
# 4. BINARY AND HEXADECIMAL INVENTORY
# ==================================================

def build_bitmap_encoding(bitmap, *, width=100):

    """Build the bitmap encoding view."""

    bitmap = tuple(bitmap)

    encoded = bitmap_bytes(bitmap)

    wide = width >= 80

    headers = (
        ("Byte", "Disk Offset", "Blocks", "Bits b0 -> b7", "Hex")
        if wide
        else ("Byte", "Blocks", "Bits b0 -> b7", "Hex")
    )

    table = _fs_table(*headers)

    for index, value in enumerate(encoded):

        start = index * 8

        bits = Text()

        for bit in range(8):

            if bit:
                bits.append(" ")

            allocated = bitmap[start + bit]

            bits.append(
                "1" if allocated else "0",
                style=(
                    FS_DATA_COLOR if allocated else "muted"
                ),
            )

        row = [Text(str(index))]

        if wide:
            row.append(
                Text(str(BITMAP_OFFSET + index))
            )

        row.extend([
            Text(f"{start:03d}-{start + 7:03d}"),
            bits,
            Text(f"0x{value:02X}", style="filesystem"),
        ])

        table.add_row(*row)

    hexadecimal = " ".join(
        f"{value:02X}"
        for value in encoded
    )

    return Group(
        table,
        Text(""),
        Text(
            f"Bitmap region: [{BITMAP_OFFSET}, "
            f"{BITMAP_OFFSET + BITMAP_SIZE})",
            style="muted",
        ),
        Text(
            "Bits are displayed in ascending block order (LSB-first).",
            style="muted",
        ),
        Text(""),
        Text(
            "HEX SNAPSHOT",
            style="filesystem",
        ),
        Text(
            hexadecimal,
            overflow="fold",
        ),
        Text(
            "Hexadecimal bytes reconstructed from the bitmap snapshot.",
            style="muted",
        ),
    )


# ==================================================
# 5. COMPLETE BLOCK BITMAP DASHBOARD
# ==================================================

def build_visual_block_bitmap(fs, *, width=100):

    """Build the visual block bitmap report."""

    _validate_filesystem(fs)

    width = min(width, 112)

    bitmap = fs.get_block_bitmap()
    stats = fs.get_statistics()

    return Constrain(
        Group(
            _fs_header(
                "Block Allocation Monitor",
                f"{DATA_BLOCK_COUNT} data blocks / "
                f"{BITMAP_SIZE} bitmap bytes / LSB-first",
                "Bitmap",
            ),
            Text(""),
            metric_strip(
                [
                    ("Total Blocks", stats.total_blocks),
                    ("Allocated Blocks", stats.used_blocks),
                    ("Free Blocks", stats.free_blocks),
                    (
                        "Utilization",
                        f"{stats.block_utilization:.2f}%",
                    ),
                ],
                width=width,
                accent="filesystem",
            ),
            Text(""),
            section_title(
                "01 / ALLOCATION BITMAP",
                style="filesystem",
            ),
            build_bitmap_matrix(
                bitmap,
                width=width,
            ),
            Text(""),
            section_title(
                "02 / BINARY ENCODING",
                style="filesystem",
            ),
            build_bitmap_encoding(
                bitmap,
                width=width,
            ),
            Text(""),
            section_title(
                "03 / STORAGE OCCUPANCY",
                style="filesystem",
            ),
            build_storage_overview(
                stats,
                width=width,
            ),
            Text(""),
            status_message(
                "Bitmap inspection completed.",
                level="success",
            ),
        ),
        width=width,
    )


# ==================================================
# 6. DISK CAPACITY BREAKDOWN
# ==================================================

def storage_capacity_components(stats):

    """Calculate the storage capacity components."""

    if not isinstance(stats, FileSystemStatistics):
        raise TypeError("Invalid file system statistics.")

    return (
        ("Metadata", stats.metadata_size, "#94A3B8"),
        ("Useful Data", stats.useful_data, "#60A5FA"),
        (
            "Internal Fragmentation",
            stats.internal_fragmentation,
            FS_FRAGMENTATION_COLOR,
        ),
        ("Free Data Space", stats.free_space, FS_DATA_COLOR),
    )


def build_disk_capacity_breakdown(stats, *, width=100):

    """Build the disk capacity breakdown view."""

    components = storage_capacity_components(stats)

    total = stats.disk_size

    bar_width = min(80, width - 4)

    bar = Text(no_wrap=True)

    table = _fs_table(
        "Component",
        "Size",
        "Disk Share",
    )

    cumulative = 0
    previous = 0

    for label, size, color in components:

        cumulative += size

        position = (
            2 * cumulative * bar_width + total
        ) // (2 * total)

        bar.append(
            "█" * (position - previous),
            style=color,
        )

        previous = position

        table.add_row(
            Text("■ " + label, style=color),
            Text(_fs_bytes(size)),
            Text(f"{size / total:.2%}"),
        )

    table.add_row(
        Text("TOTAL", style="filesystem"),
        Text(_fs_bytes(total)),
        Text("100.00%"),
    )

    return Group(
        bar,
        Text(""),
        table,
        Text(
            "Scale: entire disk image, including metadata.",
            style="muted",
        ),
        Text(
            "Small regions may be below chart resolution.",
            style="muted",
        ),
    )


# ==================================================
# 7. RESOURCE UTILIZATION
# ==================================================

def build_resource_utilization(stats, *, width=100):

    """Build the resource utilization view."""

    bar_width = min(64, width - 12)

    indicators = (
        (
            "Inode utilization",
            stats.used_inodes,
            stats.total_inodes,
            stats.inode_utilization,
        ),
        (
            "Block utilization",
            stats.used_blocks,
            stats.total_blocks,
            stats.block_utilization,
        ),
        (
            "Useful data utilization",
            stats.useful_data,
            stats.data_capacity,
            stats.data_utilization,
        ),
        (
            "Storage efficiency",
            stats.useful_data,
            stats.allocated_space,
            stats.storage_efficiency,
        ),
    )

    elements = []

    for label, used, total, percentage in indicators:

        if elements:
            elements.append(Text(""))

        elements.append(
            Text(
                f"{label}: {percentage:.2f}%",
                style="filesystem",
            )
        )

        if total == 0:

            elements.append(
                Text(
                    "No allocated data space.",
                    style="muted",
                )
            )

        else:

            elements.append(
                ratio_bar(
                    used,
                    total,
                    width=bar_width,
                    style="filesystem",
                )
            )

    return Group(*elements)


# ==================================================
# 8. CAPACITY STATUS
# ==================================================

def build_capacity_status(stats):

    """Build the capacity status view."""

    table = _fs_table(
        "Resource",
        "Available",
        "Status",
    )

    for label, available, full in (
        (
            "Inode Table",
            str(stats.free_inodes),
            stats.inode_table_full,
        ),
        (
            "Data Area",
            _fs_bytes(stats.free_space),
            stats.data_area_full,
        ),
    ):

        table.add_row(
            Text(label),
            Text(available),
            Text(
                "FULL" if full else "AVAILABLE",
                style="warning" if full else "success",
            ),
        )

    elements = [table]

    if stats.inode_table_full:

        elements.append(
            Text(
                "No additional files can be created: "
                "all inode slots are occupied.",
                style="warning",
            )
        )

    if stats.data_area_full:

        elements.append(
            Text(
                "No additional data blocks are available.",
                style="warning",
            )
        )

    return Group(*elements)


# ==================================================
# 9. COMPLETE STORAGE ANALYTICS
# ==================================================

def build_visual_filesystem_statistics(fs, *, width=100):

    """Build the visual filesystem statistics report."""

    _validate_filesystem(fs)

    width = min(width, 112)

    stats = fs.get_statistics()

    configuration = metric_strip(
        [
            ("Disk Image", _fs_bytes(stats.disk_size)),
            ("Metadata", _fs_bytes(stats.metadata_size)),
            ("Data Capacity", _fs_bytes(stats.data_capacity)),
            ("Block Size", _fs_bytes(stats.block_size)),
        ],
        width=width,
        accent="filesystem",
    )

    return Constrain(
        Group(
            _fs_header(
                "Storage Analytics",
                "Capacity / Utilization / Internal fragmentation",
                "Statistics",
            ),
            Text(""),
            configuration,
            Text(""),
            section_title(
                "01 / DISK CAPACITY BREAKDOWN",
                style="filesystem",
            ),
            build_disk_capacity_breakdown(
                stats,
                width=width,
            ),
            Text(""),
            section_title(
                "02 / RESOURCE UTILIZATION",
                style="filesystem",
            ),
            build_resource_utilization(
                stats,
                width=width,
            ),
            Text(""),
            section_title(
                "03 / ALLOCATED SPACE EFFICIENCY",
                style="filesystem",
            ),
            build_storage_efficiency(
                stats,
                width=width,
            ),
            Text(""),
            section_title(
                "04 / CAPACITY STATUS",
                style="filesystem",
            ),
            build_capacity_status(stats),
            Text(""),
            section_title(
                "05 / STORAGE MODEL",
                style="filesystem",
            ),
            Text(
                "Allocated space = used blocks * block size\n"
                "Internal fragmentation = allocated space - useful data\n"
                "Storage efficiency = useful data / allocated space\n"
                "Data utilization = useful data / total data capacity",
                style="muted",
            ),
            Text(""),
            Text(
                "Data blocks may be noncontiguous. "
                "A continuous free region is not required.",
                style="muted",
            ),
            Text(""),
            status_message(
                "Storage analysis completed.",
                level="success",
            ),
        ),
        width=width,
    )



def safe_fs_text(value):
    """Escape control characters before terminal display."""

    return "".join(
        character
        if character.isprintable()
        else repr(character)[1:-1]
        for character in str(value)
    )


# ==================================================
# 3. OPERATION FEEDBACK
# ==================================================

def build_operation_notice(
    title,
    message,
    level="warning",
    *,
    width=100,
):

    """Build an operation notice."""

    return Constrain(
        Panel(
            Text(
                safe_fs_text(message),
                overflow="fold",
            ),
            title=Text(title, style=level),
            title_align="left",
            border_style=level,
            box=box.ROUNDED,
            padding=(1, 1),
        ),
        width=min(width, 112),
    )


# ==================================================
# 4. CREATE / UPDATE / DELETE RESULTS
# ==================================================

def build_file_operation_result(
    action,
    filename,
    inode,
    *,
    width=100,
):

    """Build a file operation result view."""

    if action not in ("create", "write", "delete"):
        raise ValueError("Unknown file operation.")

    width = min(width, 112)

    deleted = action == "delete"

    messages = {
        "create": "File created successfully.",
        "write": "File updated successfully.",
        "delete": "File deleted successfully.",
    }

    titles = {
        "create": "File Creation",
        "write": "File Update",
        "delete": "File Deletion",
    }

    metrics = [
        (
            "Released Inode" if deleted else "Assigned Inode",
            inode_label(inode.inode_number),
        ),
        ("File Size", _fs_bytes(inode.size)),
        (
            "Recovered Space" if deleted else "Allocated Space",
            _fs_bytes(inode.allocated_space),
        ),
        (
            "Released Blocks" if deleted else "Direct Blocks",
            str(inode.block_count),
        ),
    ]

    elements = [
        _fs_header(
            titles[action],
            "Completed file operation",
            titles[action],
        ),
        Text(""),
        status_message(
            messages[action],
            level="success",
        ),
        _fs_filename(filename),
        Text(""),
        metric_strip(
            metrics,
            width=width,
            accent="filesystem",
        ),
        Text(""),
        section_title(
            "01 / RELEASED BLOCKS"
            if deleted
            else "01 / DIRECT BLOCK ALLOCATION",
            style="filesystem",
        ),
    ]

    if inode.blocks:

        table = _fs_table(
            "Logical",
            "Physical Block",
            "Useful Data (B)",
            "Unused (B)",
        )

        for index, block in enumerate(inode.blocks):

            useful = min(
                BLOCK_SIZE,
                max(0, inode.size - index * BLOCK_SIZE),
            )

            unused = BLOCK_SIZE - useful

            table.add_row(
                Text(str(index)),
                Text(
                    block_label(block),
                    style="filesystem",
                ),
                Text(str(useful)),
                Text(
                    str(unused),
                    style="warning" if unused else "muted",
                ),
            )

        elements.append(table)

    else:

        elements.append(
            Text(
                "No data blocks associated with this file.",
                style="muted",
            )
        )

    elements.extend([
        Text(""),
        Text(
            (
                "Previous internal fragmentation: "
                if deleted
                else "Internal fragmentation: "
            ) + _fs_bytes(inode.internal_fragmentation),
            style="muted",
        ),
        Text(""),
        Text(
            "Released inode and data blocks are available for reuse."
            if deleted
            else "File metadata and content have been persisted.",
            style="success",
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 5. FILE CONTENT VIEWER
# ==================================================

def build_file_content_viewer(
    filename,
    content,
    *,
    width=100,
):

    """Build a file content viewer."""

    if not isinstance(content, bytes):
        raise TypeError("Expected file content as bytes.")

    width = min(width, 112)

    if not content:

        encoding = "Empty"

        preview = Text(
            "File is empty.",
            style="muted",
        )

    else:

        try:

            decoded = content.decode("utf-8")

        except UnicodeDecodeError:

            encoding = "Binary"

            preview = Text(
                "Binary file. See the hexadecimal representation.",
                style="muted",
            )

        else:

            encoding = "UTF-8"

            # No markup interpretation and no active control
            # characters in the displayed file content.

            preview = Text(
                repr(decoded),
                overflow="fold",
            )

    elements = [
        _fs_header(
            "File Content Viewer",
            "Read-only file inspection",
            "Read File",
        ),
        Text(""),
        _fs_filename(filename),
        Text(""),
        metric_strip(
            [
                ("File Size", _fs_bytes(len(content))),
                ("Encoding", encoding),
            ],
            width=width,
            accent="filesystem",
        ),
        Text(""),
        Panel(
            preview,
            title=Text(
                "01 / FILE CONTENT",
                style="filesystem",
            ),
            title_align="left",
            border_style="border",
            box=box.ROUNDED,
            padding=(1, 1),
        ),
    ]

    if content:

        elements.extend([
            Text(""),
            section_title(
                "02 / HEXADECIMAL REPRESENTATION",
                style="filesystem",
            ),
        ])

        per_row = 16 if width >= 72 else 8

        for start in range(0, len(content), per_row):

            chunk = content[start:start + per_row]

            line = Text()

            line.append(
                f"{start:04X}  ",
                style="muted",
            )

            line.append(
                chunk.hex(" ").upper(),
                style="filesystem",
            )

            elements.append(line)

        elements.append(
            Text(
                "Offsets are relative to the file, not the disk image.",
                style="muted",
            )
        )

    elements.extend([
        Text(""),
        status_message(
            "File read successfully.",
            level="success",
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# 6. CONSISTENCY ISSUE INVENTORY
# ==================================================

def build_consistency_issues(diagnostic):

    """Build the consistency issues view."""

    if not isinstance(diagnostic, ConsistencyReport):
        raise TypeError("Invalid consistency report.")

    if diagnostic.is_clean:

        return Text(
            "No inconsistencies detected.",
            style="success",
        )

    table = _fs_table(
        "#",
        "Detected Issue",
    )

    for index, issue in enumerate(
        diagnostic.issues,
        start=1,
    ):

        detail = Text(
            safe_fs_text(issue.code),
            style="error",
        )

        detail.append(
            "\n" + safe_fs_text(issue.message),
            style="",
        )

        table.add_row(
            Text(f"{index:02}", style="muted"),
            detail,
        )

    return table


# ==================================================
# 7. ULTIMATE INTEGRITY MONITOR
# ==================================================

def build_visual_consistency_report(
    diagnostic,
    *,
    width=100,
):

    """Build the visual consistency report."""

    if not isinstance(diagnostic, ConsistencyReport):
        raise TypeError("Invalid consistency report.")

    width = min(width, 112)

    status = diagnostic.status

    styles = {
        "CLEAN": "success",
        "CORRUPTED": "error",
        "UNREADABLE": "warning",
    }

    descriptions = {
        "CLEAN": "No inconsistencies detected.",
        "CORRUPTED": "File system inconsistencies detected.",
        "UNREADABLE": "Disk image could not be read.",
    }

    style = styles[status]

    elements = [
        _fs_header(
            "File System Integrity Monitor",
            "Independent disk consistency inspection",
            "Integrity",
        ),
        Text(""),
        Panel(
            Group(
                Text(
                    status,
                    style=style,
                    justify="center",
                ),
                Text(
                    descriptions[status],
                    justify="center",
                ),
            ),
            border_style=style,
            box=box.ROUNDED,
            padding=(1, 1),
        ),
        Text(""),
        metric_strip(
            [
                ("Detected Errors", str(diagnostic.error_count)),
                ("Inspection Mode", "READ ONLY"),
            ],
            width=width,
            accent=style,
        ),
        Text(""),
        section_title(
            "01 / DIAGNOSTIC RESULTS",
            style="filesystem",
        ),
        build_consistency_issues(diagnostic),
        Text(""),
    ]

    if diagnostic.is_clean:

        # A clean result means no issue was reported
        # by the complete checker.

        checks = _fs_table(
            "Validation Area",
            "Result",
        )

        areas = (
            "Disk size and superblock",
            "Inode records",
            "Directory references",
            "Block ownership",
            "Allocation bitmap",
            "Free block sanitization",
            "File padding",
        )

        for area in areas:

            checks.add_row(
                Text(area),
                Text("PASS", style="success"),
            )

        elements.extend([
            section_title(
                "02 / VALIDATION SUMMARY",
                style="filesystem",
            ),
            checks,
            Text(""),
        ])

    else:

        # The checker may stop early or skip dependent
        # checks when prerequisite records are invalid.

        elements.extend([
            Text(
                "Some checks may be skipped when prerequisite "
                "structures are invalid.",
                style="warning",
            ),
            Text(""),
        ])

        counts = {}

        for issue in diagnostic.issues:

            counts[issue.code] = (
                counts.get(issue.code, 0) + 1
            )

        summary = _fs_table(
            "Issue Code",
            "Occurrences",
        )

        for code, count in sorted(counts.items()):

            summary.add_row(
                Text(
                    safe_fs_text(code),
                    style="error",
                ),
                Text(str(count)),
            )

        elements.extend([
            section_title(
                "02 / ISSUE SUMMARY",
                style="filesystem",
            ),
            summary,
            Text(""),
        ])

    elements.extend([
        section_title(
            "03 / INSPECTION SAFETY",
            style="filesystem",
        ),
        Text(
            "Mode: READ ONLY",
            style="muted",
        ),
        Text(
            "No automatic repair performed.",
            style="muted",
        ),
        Text(""),
        status_message(
            "Consistency inspection completed.",
            level=style,
        ),
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )
