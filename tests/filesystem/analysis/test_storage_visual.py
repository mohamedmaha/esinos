"""Visual quality tests for storage analytics."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
    BITMAP_SIZE,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.filesystem import filesystem_report as report
from esinos.ui.filesystem import filesystem_menu


@pytest.fixture
def populated_fs(tmp_path):

    fs = FileSystem.create(tmp_path / "visual.disk")

    fs.create_file("notes.txt", b"N" * 120)
    fs.create_file("config.txt", b"C" * 48)
    fs.create_file("report.txt", b"R" * 96)

    return fs


@pytest.mark.parametrize("width", [48, 80, 112])
@pytest.mark.parametrize(
    "builder,title",
    [
        (
            report.build_visual_block_bitmap,
            "BINARY ENCODING",
        ),
        (
            report.build_visual_filesystem_statistics,
            "DISK CAPACITY BREAKDOWN",
        ),
    ],
)
def test_responsive_reports(
    populated_fs, width, builder, title
):

    output = render_plain(
        builder(populated_fs, width=width),
        width=width,
    )

    assert title in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_bitmap_matches_disk_bytes(populated_fs):

    expected = bytes([0x1F] + [0] * 15)

    actual = report.bitmap_bytes(
        populated_fs.get_block_bitmap()
    )

    raw = populated_fs.path.read_bytes()

    assert actual == expected

    assert actual == raw[
        BITMAP_OFFSET:BITMAP_OFFSET + BITMAP_SIZE
    ]

    output = render_plain(
        report.build_visual_block_bitmap(populated_fs)
    )

    assert "0x1F" in output
    assert "120-127" in output
    assert "3.91%" in output


def test_sparse_bitmap_across_byte_boundary(tmp_path):

    fs = FileSystem.create(tmp_path / "sparse.disk")

    fs.create_file("large.txt", b"A" * 512)
    fs.create_file("small.txt", b"B")

    fs.delete_file("large.txt")

    encoded = report.bitmap_bytes(
        fs.get_block_bitmap()
    )

    assert encoded == bytes([0, 1] + [0] * 14)


def test_exact_statistics_and_read_only(populated_fs):

    before = populated_fs.path.read_bytes()

    stats = populated_fs.get_statistics()

    components = report.storage_capacity_components(
        stats
    )

    assert [size for _, size, _ in components] == [
        2128, 264, 56, 7872
    ]

    assert sum(
        size for _, size, _ in components
    ) == stats.disk_size

    output = render_plain(
        report.build_visual_filesystem_statistics(
            populated_fs
        )
    )

    for expected in (
        "264 B",
        "320 B",
        "56 B",
        "82.50%",
        "17.50%",
        "7,872 B",
        "3.22%",
    ):
        assert expected in output

    render_plain(
        report.build_visual_block_bitmap(populated_fs)
    )

    assert populated_fs.path.read_bytes() == before


def test_empty_disk(tmp_path):

    fs = FileSystem.create(tmp_path / "empty.disk")

    assert report.bitmap_bytes(
        fs.get_block_bitmap()
    ) == bytes(16)

    output = render_plain(
        report.build_visual_filesystem_statistics(fs)
    )

    assert "No allocated data space." in output
    assert "0.00%" in output


def test_full_disk(tmp_path):

    fs = FileSystem.create(tmp_path / "full.disk")

    for index in range(16):

        fs.create_file(
            f"file{index}.txt",
            b"A" * 512,
        )

    assert report.bitmap_bytes(
        fs.get_block_bitmap()
    ) == bytes([255] * 16)

    output = render_plain(
        report.build_visual_filesystem_statistics(fs)
    )

    assert "100.00%" in output
    assert "No additional data blocks" in output
    assert "all inode slots are occupied" in output


def test_full_inode_table_with_free_data(tmp_path):

    fs = FileSystem.create(tmp_path / "inodes.disk")

    for index in range(16):
        fs.create_file(f"empty{index}.txt", b"")

    stats = fs.get_statistics()

    assert stats.inode_table_full
    assert not stats.data_area_full
    assert stats.free_blocks == 128

    output = render_plain(
        report.build_capacity_status(stats)
    )

    assert "FULL" in output
    assert "AVAILABLE" in output
    assert "8,192 B" in output


def test_visual_and_plain_menu_routes(
    populated_fs, monkeypatch
):

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        console,
        "get_interactive_console",
        lambda *args: terminal,
    )

    answers = iter(["7", "9", "0"])

    filesystem_menu.run_filesystem_menu(
        disk_path=populated_fs.path,
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "Block Allocation Monitor" in output
    assert "Storage Analytics" in output

    # Verify historical mode as well.

    monkeypatch.setattr(
        console,
        "get_interactive_console",
        lambda *args: None,
    )

    messages = []

    answers = iter(["7", "9", "0"])

    filesystem_menu.run_filesystem_menu(
        disk_path=populated_fs.path,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "ESINOS | BLOCK BITMAP" in output
    assert "ESINOS | FILE SYSTEM STATISTICS" in output
