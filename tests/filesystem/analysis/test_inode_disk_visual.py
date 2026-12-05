"""Visual tests for inode and disk inspection."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.storage.superblock import (
    DATA_OFFSET,
    BLOCK_SIZE,
    DISK_SIZE,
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
            report.build_visual_inode_table,
            "INODE ALLOCATION MAP",
        ),
        (
            report.build_visual_disk_map,
            "BINARY DISK LAYOUT",
        ),
    ],
)
def test_responsive_inspection(
    populated_fs, width, builder, title
):

    output = render_plain(
        builder(populated_fs, width=width),
        width=width,
    )

    assert title in output
    assert "I00" in output
    assert "notes.txt" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_noncontiguous_file_mapping(tmp_path):

    fs = FileSystem.create(tmp_path / "fragmented.disk")

    fs.create_file("a.txt", b"A" * 64)
    fs.create_file("b.txt", b"B" * 64)

    inode = fs.write_file("a.txt", b"A" * 100)

    assert inode.blocks == (0, 2)

    output = render_plain(
        report.build_inode_mapping(inode, "a.txt")
    )

    assert "B000" in output
    assert "B002" in output

    assert "2128" in output
    assert "2256" in output

    assert inode.internal_fragmentation == 28


def test_empty_disk_and_empty_file(tmp_path):

    fs = FileSystem.create(tmp_path / "empty.disk")

    output = render_plain(
        report.build_visual_inode_table(fs)
    )

    assert "No allocated inodes." in output

    fs.create_file("empty.txt")

    output = render_plain(
        report.build_visual_inode_table(fs)
    )

    assert "empty.txt" in output
    assert "Empty file: inode allocated, no data blocks." in output

    assert fs.get_statistics().used_blocks == 0


def test_full_disk(tmp_path):

    fs = FileSystem.create(tmp_path / "full.disk")

    for index in range(16):

        fs.create_file(
            f"file{index}.txt",
            b"X" * 512,
        )

    output = render_plain(
        report.build_visual_disk_map(fs)
    )

    assert "B127" in output
    assert "I15" in output
    assert "128 / 128" in output

    assert fs.get_statistics().free_blocks == 0


def test_exact_regions_and_read_only(populated_fs):

    before = populated_fs.path.read_bytes()

    output = render_plain(
        report.build_visual_disk_map(populated_fs)
    )

    assert "ESINOSFS" in output
    assert "10320" in output
    assert "2128" in output
    assert "8192" in output

    assert report.block_disk_offset(0) == DATA_OFFSET

    assert report.block_disk_offset(127) == (
        DISK_SIZE - BLOCK_SIZE
    )

    boundaries = report.disk_region_boundaries(100)

    assert boundaries[0] == 0
    assert boundaries[-1] == 100
    assert list(boundaries) == sorted(boundaries)

    render_plain(
        report.build_visual_inode_table(populated_fs)
    )

    assert populated_fs.path.read_bytes() == before


def test_interactive_inspection_routes(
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

    answers = iter(["6", "8", "0"])

    filesystem_menu.run_filesystem_menu(
        disk_path=populated_fs.path,
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "Inode Inspector" in output
    assert "Physical Disk Structure" in output
    assert "DIRECT BLOCK MAPPING" in output
    assert "DATA BLOCK OWNERSHIP" in output


def test_plain_inspection_preserved(populated_fs):

    messages = []

    answers = iter(["6", "8", "0"])

    filesystem_menu.run_filesystem_menu(
        disk_path=populated_fs.path,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "ESINOS | INODE TABLE" in output
    assert "ESINOS | PHYSICAL DISK MAP" in output
    assert "Returning to main menu." in output
