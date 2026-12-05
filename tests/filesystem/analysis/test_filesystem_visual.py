"""Quality tests for the ultimate file system explorer."""

import re
from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.filesystem.core.filesystem import FileSystem

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.filesystem import filesystem_report as report
from esinos.ui.filesystem import filesystem_menu


@pytest.fixture
def populated_fs(tmp_path):

    fs = FileSystem.create(
        tmp_path / "test.disk"
    )

    fs.create_file("notes.txt", b"N" * 120)
    fs.create_file("config.txt", b"C" * 48)
    fs.create_file("report.txt", b"R" * 96)

    return fs


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_file_listing(populated_fs, width):

    output = render_plain(
        report.build_visual_file_listing(
            populated_fs,
            width=width,
        ),
        width=width,
    )

    assert "ROOT DIRECTORY" in output
    assert "STORAGE EFFICIENCY" in output
    assert "AVAILABLE CAPACITY" in output

    for filename in (
        "notes.txt",
        "config.txt",
        "report.txt",
    ):
        assert filename in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_empty_directory(tmp_path):

    fs = FileSystem.create(
        tmp_path / "empty.disk"
    )

    output = render_plain(
        report.build_visual_file_listing(fs)
    )

    assert "Directory is empty." in output
    assert "No data blocks are allocated." in output
    assert "Total Files: 0" in output


def test_exact_statistics_and_read_only(populated_fs):

    before = populated_fs.path.read_bytes()

    output = render_plain(
        report.build_visual_file_listing(populated_fs)
    )

    assert "264 B" in output
    assert "320 B" in output
    assert "56 B" in output
    assert "82.50%" in output
    assert "7,872 B" in output

    assert populated_fs.path.read_bytes() == before


def test_unicode_filename(tmp_path):

    fs = FileSystem.create(
        tmp_path / "unicode.disk"
    )

    fs.create_file(
        "révision [OS].txt",
        "Hello".encode("utf-8"),
    )

    output = render_plain(
        report.build_visual_file_listing(fs)
    )

    assert "révision [OS].txt" in output


@pytest.mark.parametrize("width", [48, 112])
def test_home_navigation(populated_fs, width):

    output = render_plain(
        report.build_filesystem_home(
            populated_fs.path,
            fs=populated_fs,
            width=width,
        ),
        width=width,
    )

    assert "FILE OPERATIONS" in output
    assert "DISK INSPECTION" in output
    assert "ACCESSIBLE" in output

    for number in range(12):

        assert re.search(
            rf"\[{number}\]",
            output,
        )

    assert "10,320 B" in output
    assert "8,192 B" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )


def test_full_disk_and_inodes(tmp_path):

    fs = FileSystem.create(
        tmp_path / "full.disk"
    )

    for index in range(16):

        fs.create_file(
            f"file{index}.txt",
            b"A" * 512,
        )

    output = render_plain(
        report.build_filesystem_home(
            fs.path,
            fs=fs,
        )
    )

    assert "Inode table is full." in output
    assert "Data area is full." in output
    assert "16 / 16" in output
    assert "128 / 128" in output


def test_unavailable_disk_navigation(tmp_path):

    path = tmp_path / "invalid.disk"

    path.write_bytes(b"invalid")

    before = path.read_bytes()

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    # Check the unavailable state directly.

    terminal.print(
        report.build_filesystem_home(
            path,
            error="Invalid file system disk size.",
        )
    )

    output = buffer.getvalue()

    assert "DISK UNAVAILABLE" in output
    assert "[10]" in output
    assert "diagnose" in output

    assert path.read_bytes() == before


def test_interactive_routes(tmp_path, monkeypatch):

    path = tmp_path / "session.disk"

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

    answers = iter([
        "1", "notes.txt", "Hello ESINOS",
        "5",
        "2", "notes.txt",
        "3", "notes.txt", "Updated content",
        "5",
        "4", "notes.txt", "y",
        "5",
        "0",
    ])

    messages = []

    filesystem_menu.run_filesystem_menu(
        disk_path=path,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = buffer.getvalue()
    legacy = "\n".join(messages)

    assert "File System Explorer" in output
    assert "File Explorer" in output
    assert "notes.txt" in output
    assert "Directory is empty." in output

    assert "File created successfully." in legacy
    assert "File updated successfully." in legacy
    assert "File deleted successfully." in legacy

    assert FileSystem.open(path).file_count == 0


def test_plain_mode_preserved(tmp_path):

    path = tmp_path / "plain.disk"

    answers = iter(["5", "0"])

    messages = []

    filesystem_menu.run_filesystem_menu(
        disk_path=path,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "INODE-BASED FILE SYSTEM LABORATORY" in output
    assert "ESINOS | ROOT DIRECTORY" in output
    assert "Directory is empty." in output
    assert "Returning to main menu." in output
