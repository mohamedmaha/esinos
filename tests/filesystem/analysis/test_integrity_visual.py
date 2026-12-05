"""Quality and safety tests for the Integrity Monitor."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.analysis.consistency import (
    check_filesystem,
)

from esinos.filesystem.storage.superblock import (
    BITMAP_OFFSET,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.filesystem import filesystem_report as report
from esinos.ui.filesystem import filesystem_menu


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_clean_monitor(tmp_path, width):

    fs = FileSystem.create(tmp_path / "clean.disk")

    fs.create_file("notes.txt", b"Hello ESINOS")

    before = fs.path.read_bytes()

    diagnostic = check_filesystem(fs.path)

    output = render_plain(
        report.build_visual_consistency_report(
            diagnostic,
            width=width,
        ),
        width=width,
    )

    assert diagnostic.is_clean
    assert "CLEAN" in output
    assert "No inconsistencies detected." in output
    assert "PASS" in output
    assert "READ ONLY" in output
    assert "No automatic repair performed." in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert fs.path.read_bytes() == before
    assert "\x1b" not in output


@pytest.mark.parametrize(
    "kind,expected_status,expected_code",
    [
        ("size", "CORRUPTED", "INVALID_DISK_SIZE"),
        ("magic", "CORRUPTED", "INVALID_SUPERBLOCK"),
        ("orphan", "CORRUPTED", "ORPHAN_BLOCK"),
        ("missing", "UNREADABLE", "DISK_IO_ERROR"),
    ],
)
def test_diagnostic_states(
    tmp_path, kind, expected_status, expected_code
):

    path = tmp_path / "diagnostic.disk"

    if kind != "missing":

        FileSystem.create(path)

        raw = bytearray(path.read_bytes())

        if kind == "size":

            raw = raw[:-1]

        elif kind == "magic":

            raw[0] ^= 0xFF

        elif kind == "orphan":

            raw[BITMAP_OFFSET] |= 1

        path.write_bytes(raw)

    before = (
        path.read_bytes()
        if path.exists()
        else None
    )

    diagnostic = check_filesystem(path)

    output = render_plain(
        report.build_visual_consistency_report(
            diagnostic
        )
    )

    assert diagnostic.status == expected_status
    assert expected_code in diagnostic.error_codes

    assert expected_status in output
    assert expected_code in output
    assert "PASS" not in output
    assert "No automatic repair performed." in output

    after = (
        path.read_bytes()
        if path.exists()
        else None
    )

    assert before == after


@pytest.mark.parametrize(
    "content,expected",
    [
        (b"", "File is empty."),
        (b"Hello\x1b[31m", "UTF-8"),
        (b"\xff\x00\x80", "Binary"),
    ],
)
def test_content_viewer(content, expected):

    output = render_plain(
        report.build_file_content_viewer(
            "example.dat",
            content,
        )
    )

    assert expected in output
    assert "File read successfully." in output
    assert "\x1b" not in output

    if content:

        assert "HEXADECIMAL REPRESENTATION" in output
        assert content.hex(" ").upper() in output

    if b"\x1b" in content:

        assert "\\x1b" in output


def test_cancelled_operations_preserve_disk(tmp_path):

    fs = FileSystem.create(tmp_path / "cancel.disk")

    fs.create_file("notes.txt", b"Keep this content")

    before = fs.path.read_bytes()

    outputs = []

    def visual(builder, *args):

        outputs.append(
            render_plain(builder(*args))
        )

    answers = iter(["notes.txt", "n"])

    filesystem_menu._delete_file(
        fs,
        lambda prompt: next(answers),
        lambda message: None,
        visual=visual,
    )

    filesystem_menu._format_disk(
        fs,
        lambda prompt: "format",
        lambda message: None,
        visual=visual,
    )

    output = "\n".join(outputs)

    assert "Deletion cancelled." in output
    assert "Formatting cancelled." in output

    assert fs.path.read_bytes() == before


def test_all_visual_operation_routes(
    tmp_path, monkeypatch
):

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
        "2", "notes.txt",
        "3", "notes.txt", "Updated content",
        "4", "notes.txt", "n",
        "4", "notes.txt", "y",
        "1", "temp.txt", "Temporary content",
        "11", "FORMAT",
        "10",
        "0",
    ])

    filesystem_menu.run_filesystem_menu(
        disk_path=path,
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    for expected in (
        "File created successfully.",
        "File Content Viewer",
        "File updated successfully.",
        "Deletion cancelled.",
        "File deleted successfully.",
        "Virtual disk formatted successfully.",
        "File System Integrity Monitor",
        "CLEAN",
    ):

        assert expected in output

    assert FileSystem.open(path).get_statistics().file_count == 0
    assert check_filesystem(path).is_clean


def test_corrupted_disk_menu_remains_accessible(
    tmp_path, monkeypatch
):

    path = tmp_path / "broken.disk"

    path.write_bytes(b"invalid")

    before = path.read_bytes()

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

    answers = iter(["10", "11", "0"])

    filesystem_menu.run_filesystem_menu(
        disk_path=path,
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "DISK UNAVAILABLE" in output
    assert "INVALID_DISK_SIZE" in output
    assert "OPERATION FAILED" in output
    assert path.read_bytes() == before


def test_plain_mode_preserved(tmp_path):

    path = tmp_path / "plain.disk"

    messages = []

    answers = iter([
        "1", "notes.txt", "Hello",
        "2", "notes.txt",
        "3", "notes.txt", "Updated",
        "4", "notes.txt", "y",
        "10",
        "0",
    ])

    filesystem_menu.run_filesystem_menu(
        disk_path=path,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "File created successfully." in output
    assert "File content (UTF-8):" in output
    assert "File updated successfully." in output
    assert "File deleted successfully." in output
    assert "ESINOS | FILE SYSTEM CHECKER" in output
    assert "Status: CLEAN" in output
    assert "Returning to main menu." in output
