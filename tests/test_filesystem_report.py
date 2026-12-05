
import pytest

from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.filesystem.storage.superblock import BITMAP_OFFSET

from esinos.ui.filesystem.filesystem_report import (
    render_file_listing,
    render_inode_table,
    render_block_bitmap,
    render_disk_map,
    render_filesystem_statistics,
    render_consistency_report,
)


# ==================================================
# FIXTURES
# ==================================================

@pytest.fixture
def fs(tmp_path):
    return FileSystem.create(
        tmp_path / "esinos.disk"
    )


@pytest.fixture
def populated_fs(fs):
    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("program.py", b"B" * 90)
    fs.create_file("empty.txt")

    return fs


# ==================================================
# FILE LISTING
# ==================================================

def test_empty_file_listing(fs):
    report = render_file_listing(fs)

    assert isinstance(report, str)
    assert "ESINOS | ROOT DIRECTORY" in report
    assert "Directory is empty." in report
    assert "Total Files: 0" in report


def test_populated_file_listing(populated_fs):
    report = render_file_listing(populated_fs)

    rows = [
        line.split(maxsplit=3)
        for line in report.splitlines()
        if line and line[0].isdigit()
    ]

    assert rows == [
        ["0", "150", "3", "'notes.txt'"],
        ["1", "90", "2", "'program.py'"],
        ["2", "0", "0", "'empty.txt'"],
    ]

    assert "Total Files: 3" in report

    # UTF-8 filenames must remain readable.
    populated_fs.create_file("résumé.txt", b"Test")

    assert "résumé.txt" in render_file_listing(
        populated_fs
    )


# ==================================================
# INODE TABLE
# ==================================================

def test_inode_table_report(populated_fs):
    report = render_inode_table(populated_fs)

    assert "ESINOS | INODE TABLE" in report
    assert "Total Inodes: 16" in report
    assert "Used Inodes: 3" in report
    assert "Free Inodes: 13" in report

    rows = [
        line
        for line in report.splitlines()
        if line and line[0].isdigit()
    ]

    assert len(rows) == 16

    assert rows[0].split()[:4] == [
        "0", "USED", "150", "3"
    ]

    assert "0, 1, 2" in rows[0]
    assert "'notes.txt'" in rows[0]

    assert rows[2].split()[:4] == [
        "2", "USED", "0", "0"
    ]

    assert rows[15].split()[:4] == [
        "15", "FREE", "0", "0"
    ]


def test_inode_table_after_deletion(populated_fs):
    populated_fs.delete_file("notes.txt")

    report = render_inode_table(populated_fs)

    assert "notes.txt" not in report
    assert "program.py" in report
    assert "empty.txt" in report

    assert "Used Inodes: 2" in report
    assert "Free Inodes: 14" in report

    rows = [
        line
        for line in report.splitlines()
        if line and line[0].isdigit()
    ]

    assert rows[0].split()[:4] == [
        "0", "FREE", "0", "0"
    ]


# ==================================================
# BLOCK BITMAP
# ==================================================

def test_empty_block_bitmap_report(fs):
    report = render_block_bitmap(fs)

    assert "ESINOS | BLOCK BITMAP" in report

    assert "Total Blocks: 128" in report
    assert "Used Blocks: 0" in report
    assert "Free Blocks: 128" in report
    assert "Utilization: 0.00%" in report

    rows = [
        line for line in report.splitlines()
        if line.startswith("B") and ": " in line
        and line[1:4].isdigit()
    ]

    assert len(rows) == 8

    bits = [
        int(bit)
        for row in rows
        for bit in row.split(": ", 1)[1].split()
    ]

    assert bits == [0] * 128


def test_fragmented_bitmap_report(populated_fs):
    populated_fs.write_file("notes.txt", b"A" * 64)

    report = render_block_bitmap(populated_fs)

    rows = [
        line for line in report.splitlines()
        if line.startswith("B") and ": " in line
        and line[1:4].isdigit()
    ]

    bits = [
        int(bit)
        for row in rows
        for bit in row.split(": ", 1)[1].split()
    ]

    assert len(bits) == 128
    assert bits[:5] == [1, 0, 0, 1, 1]
    assert bits[5:] == [0] * 123

    assert "Used Blocks: 3" in report
    assert "Free Blocks: 125" in report
    assert "Utilization: 2.34%" in report


# ==================================================
# PHYSICAL DISK MAP
# ==================================================

def test_disk_regions_and_block_ownership(populated_fs):
    report = render_disk_map(populated_fs)

    assert "ESINOS | PHYSICAL DISK MAP" in report

    expected_regions = {
        "Superblock": (0, 63, 64),
        "Block Bitmap": (64, 79, 16),
        "Inode Table": (80, 1103, 1024),
        "Root Directory": (1104, 2127, 1024),
        "Data Area": (2128, 10319, 8192),
    }

    for name, expected in expected_regions.items():
        row = next(
            line
            for line in report.splitlines()
            if line.startswith(name)
        )

        values = tuple(
            int(value)
            for value in row[len(name):].split()
        )

        assert values == expected

    rows = [
        line for line in report.splitlines()
        if line.startswith("B") and ": " in line
        and line[1:4].isdigit()
    ]

    owners = [
        cell
        for row in rows
        for cell in row.split(": ", 1)[1].split()
    ]

    assert len(owners) == 128

    assert owners[:5] == [
        "I00", "I00", "I00", "I01", "I01"
    ]

    assert owners[5:] == ["---"] * 123

    assert "I00: 'notes.txt'" in report
    assert "I01: 'program.py'" in report
    assert "I02: 'empty.txt'" in report


def test_full_disk_map(fs):
    for number in range(16):
        fs.create_file(
            f"file{number}.bin",
            bytes([number]) * 512,
        )

    report = render_disk_map(fs)

    rows = [
        line for line in report.splitlines()
        if line.startswith("B") and ": " in line
        and line[1:4].isdigit()
    ]

    owners = [
        cell
        for row in rows
        for cell in row.split(": ", 1)[1].split()
    ]

    expected = [
        f"I{number:02d}"
        for number in range(16)
        for _ in range(8)
    ]

    assert owners == expected

    assert "I15: 'file15.bin'" in report


# ==================================================
# STORAGE STATISTICS
# ==================================================

def test_empty_statistics_report(fs):
    report = render_filesystem_statistics(fs)

    assert "ESINOS | FILE SYSTEM STATISTICS" in report

    assert "Disk Image Size: 10320 B" in report
    assert "Metadata Size: 2128 B" in report
    assert "Data Capacity: 8192 B" in report

    assert "Useful Data: 0 B" in report
    assert "Allocated Space: 0 B" in report
    assert "Free Space: 8192 B" in report
    assert "Storage Efficiency: 0.00%" in report

    assert "Inode Table: AVAILABLE" in report
    assert "Data Area: AVAILABLE" in report

    assert "Note: No data blocks are allocated." in report

    assert "[" + "." * 30 + "]" in report


def test_populated_statistics_report(populated_fs):
    report = render_filesystem_statistics(populated_fs)

    expected = [
        "Used Inodes: 3",
        "Free Inodes: 13",
        "Inode Utilization: 18.75%",
        "Used Blocks: 5",
        "Free Blocks: 123",
        "Block Utilization: 3.91%",
        "Useful Data: 240 B",
        "Allocated Space: 320 B",
        "Free Space: 7872 B",
        "Internal Fragmentation: 80 B",
        "Fragmentation Rate: 25.00%",
        "Storage Efficiency: 75.00%",
        "Data Utilization: 2.93%",
    ]

    for line in expected:
        assert line in report

    # Capacity status after filling the remaining inodes.
    for number in range(13):
        populated_fs.create_file(
            f"extra{number}.bin"
        )

    report = render_filesystem_statistics(populated_fs)

    assert "Inode Table: FULL" in report
    assert "Data Area: AVAILABLE" in report


# ==================================================
# CONSISTENCY REPORTS
# ==================================================

def test_clean_consistency_report_and_read_only_access(
    populated_fs,
):
    before = populated_fs.path.read_bytes()

    renderers = (
        render_file_listing,
        render_inode_table,
        render_block_bitmap,
        render_disk_map,
        render_filesystem_statistics,
    )

    for renderer in renderers:
        first = renderer(populated_fs)
        second = renderer(populated_fs)

        assert isinstance(first, str)
        assert first == second

        assert populated_fs.path.read_bytes() == before

        with pytest.raises(TypeError):
            renderer(None)

    report = render_consistency_report(
        check_filesystem(populated_fs.path)
    )

    assert "Status: CLEAN" in report
    assert "Detected Errors: 0" in report
    assert "No inconsistencies detected." in report
    assert "Mode: READ ONLY" in report

    assert populated_fs.path.read_bytes() == before

    with pytest.raises(TypeError):
        render_consistency_report(None)


def test_corrupted_and_unreadable_consistency_reports(
    fs,
    tmp_path,
):
    fs.create_file("notes.txt", b"A" * 64)

    disk = VirtualDisk.open(fs.path)

    # Block 0 is wrongly free; block 1 is orphaned.
    disk.write(BITMAP_OFFSET, b"\x02")

    before = fs.path.read_bytes()

    diagnostic = check_filesystem(fs.path)

    report = render_consistency_report(diagnostic)

    assert "Status: CORRUPTED" in report
    assert "Detected Errors: 2" in report

    assert "[REFERENCED_BLOCK_FREE]" in report
    assert "[ORPHAN_BLOCK]" in report

    assert "No automatic repair performed." in report

    assert fs.path.read_bytes() == before

    # Normal reports must reject invalid metadata.
    for renderer in (
        render_file_listing,
        render_inode_table,
        render_block_bitmap,
        render_disk_map,
        render_filesystem_statistics,
    ):
        with pytest.raises(ValueError):
            renderer(fs)

    missing_report = render_consistency_report(
        check_filesystem(tmp_path / "missing.disk")
    )

    assert "Status: UNREADABLE" in missing_report
    assert "[DISK_IO_ERROR]" in missing_report

    assert fs.path.read_bytes() == before
