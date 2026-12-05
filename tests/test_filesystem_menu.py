
import pytest

from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.filesystem.storage.superblock import BITMAP_OFFSET

from esinos.ui.filesystem.filesystem_menu import run_filesystem_menu


# ==================================================
# TEST HELPER
# ==================================================

def run_menu(path, answers):
    """Run a scripted CLI session."""

    responses = iter(answers)
    output = []

    def fake_input(prompt):
        output.append(prompt)

        try:
            return next(responses)

        except StopIteration:
            pytest.fail("Unexpected additional input request.")

    run_filesystem_menu(
        disk_path=path,
        input_fn=fake_input,
        output_fn=output.append,
    )

    return "\n".join(output)


# ==================================================
# INITIALIZATION
# ==================================================

def test_default_disk_initialization(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    output = []

    run_filesystem_menu(
        input_fn=lambda prompt: "0",
        output_fn=output.append,
    )

    path = tmp_path / "esinos.disk"
    text = "\n".join(output)

    assert path.exists()
    assert FileSystem.open(path).file_count == 0

    assert "New virtual disk created." in text
    assert "INODE-BASED FILE SYSTEM LABORATORY" in text
    assert "Returning to main menu." in text

    assert check_filesystem(path).is_clean


# ==================================================
# CREATE AND READ
# ==================================================

def test_create_and_read_file(tmp_path):
    path = tmp_path / "esinos.disk"

    text = run_menu(path, [
        "1", "résumé.txt", "Bonjour ESINOS é",
        "2", "résumé.txt",
        "1", "empty.txt", "",
        "2", "empty.txt",
        "0",
    ])

    assert "File created successfully." in text
    assert "File content (UTF-8):" in text
    assert "Bonjour ESINOS é" in text
    assert "File is empty." in text

    fs = FileSystem.open(path)

    assert fs.read_file("résumé.txt") == (
        "Bonjour ESINOS é".encode("utf-8")
    )

    assert fs.read_file("empty.txt") == b""
    assert fs.file_count == 2


# ==================================================
# WRITE FILE
# ==================================================

def test_write_file_from_menu(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    original = fs.create_file("notes.txt", b"Original")

    text = run_menu(path, [
        "3", "notes.txt", "A" * 150,
        "2", "notes.txt",
        "0",
    ])

    assert "File updated successfully." in text
    assert "File Size: 150 B" in text
    assert "Blocks: (0, 1, 2)" in text

    updated = fs.get_inode("notes.txt")

    assert updated.inode_number == original.inode_number
    assert updated.size == 150

    assert fs.read_file("notes.txt") == b"A" * 150


# ==================================================
# DELETE CONFIRMATION
# ==================================================

def test_delete_confirmation_and_resource_release(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"A" * 150)

    before = path.read_bytes()

    cancelled = run_menu(path, [
        "4", "notes.txt", "n",
        "0",
    ])

    assert "Deletion cancelled." in cancelled
    assert path.read_bytes() == before

    confirmed = run_menu(path, [
        "4", "notes.txt", "y",
        "0",
    ])

    assert "File deleted successfully." in confirmed
    assert "Released Inode: 0" in confirmed
    assert "Recovered Space: 192 B" in confirmed

    assert not fs.exists("notes.txt")
    assert fs.get_statistics().used_blocks == 0


# ==================================================
# REPORTS AND BINARY READING
# ==================================================

def test_all_reports_and_binary_reading(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("binary.dat", b"\xff\x00\x80")

    before = path.read_bytes()

    text = run_menu(path, [
        "2", "binary.dat",
        "5",
        "6",
        "7",
        "8",
        "9",
        "10",
        "0",
    ])

    expected_headers = (
        "ESINOS | ROOT DIRECTORY",
        "ESINOS | INODE TABLE",
        "ESINOS | BLOCK BITMAP",
        "ESINOS | PHYSICAL DISK MAP",
        "ESINOS | FILE SYSTEM STATISTICS",
        "ESINOS | FILE SYSTEM CHECKER",
    )

    for header in expected_headers:
        assert header in text

    assert "Binary content (hexadecimal):" in text
    assert "ff 00 80" in text
    assert "Status: CLEAN" in text

    assert path.read_bytes() == before


# ==================================================
# INVALID REQUESTS
# ==================================================

def test_invalid_operations_keep_menu_running(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    text = run_menu(path, [
        "99",
        "invalid",
        "",
        "1", "notes.txt", "Duplicate",
        "1", "../bad.txt", "Invalid",
        "1", "oversized.bin", "X" * 513,
        "2", "missing.txt",
        "3", "missing.txt", "Content",
        "4", "missing.txt",
        "5",
        "0",
    ])

    assert text.count(
        "Invalid option. Please try again."
    ) == 3

    assert text.count("Error: ") == 6

    assert "Total Files: 1" in text
    assert "Returning to main menu." in text

    assert path.read_bytes() == before

    assert fs.read_file("notes.txt") == b"Original"


# ==================================================
# FORMAT PROTECTION
# ==================================================

def test_format_requires_exact_confirmation(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    text = run_menu(path, [
        "11", "",
        "11", "yes",
        "11", "format",
        "0",
    ])

    assert text.count("Formatting cancelled.") == 3

    assert "Virtual disk formatted successfully." not in text

    assert path.read_bytes() == before


def test_confirmed_format_restores_empty_image(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    initial = path.read_bytes()

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("program.py", b"B" * 90)
    fs.create_file("empty.txt")

    text = run_menu(path, [
        "11", "FORMAT",
        "5",
        "9",
        "10",
        "0",
    ])

    assert "Virtual disk formatted successfully." in text
    assert "Total Files: 0" in text
    assert "Free Blocks: 128" in text
    assert "Free Inodes: 16" in text
    assert "Status: CLEAN" in text

    assert path.read_bytes() == initial
    assert fs.file_count == 0


# ==================================================
# SESSION PERSISTENCE
# ==================================================

def test_files_persist_across_menu_sessions(tmp_path):
    path = tmp_path / "esinos.disk"

    first = run_menu(path, [
        "1", "notes.txt", "Persistent content",
        "0",
    ])

    assert "New virtual disk created." in first

    before = path.read_bytes()

    second = run_menu(path, [
        "2", "notes.txt",
        "5",
        "0",
    ])

    assert "Existing virtual disk opened." in second
    assert "Persistent content" in second
    assert "Total Files: 1" in second

    assert path.read_bytes() == before


# ==================================================
# CORRUPTION DIAGNOSTICS
# ==================================================

def test_corrupted_disk_remains_unchanged(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"A" * 64)

    disk = VirtualDisk.open(path)

    # Make the allocation bitmap inconsistent.
    disk.write(BITMAP_OFFSET, b"\x02")

    before = path.read_bytes()

    text = run_menu(path, [
        "10",
        "5",
        "1",
        "11",
        "0",
    ])

    assert "Disk initialization error:" in text
    assert "Status: CORRUPTED" in text
    assert "[REFERENCED_BLOCK_FREE]" in text
    assert "[ORPHAN_BLOCK]" in text

    assert "Virtual disk formatted successfully." not in text

    # Corrupted disks must never be overwritten.
    assert path.read_bytes() == before


# ==================================================
# EOF AND KEYBOARD INTERRUPTION
# ==================================================

def test_eof_during_file_creation(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("original.txt", b"Preserved")

    before = path.read_bytes()

    answers = iter(["1", "new.txt"])
    output = []

    def fake_input(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError

    run_filesystem_menu(
        disk_path=path,
        input_fn=fake_input,
        output_fn=output.append,
    )

    assert "Returning to main menu." in "\n".join(output)

    assert not fs.exists("new.txt")
    assert path.read_bytes() == before


def test_keyboard_interrupt_during_format(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Preserved")

    before = path.read_bytes()

    answers = iter(["11"])
    output = []

    def fake_input(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise KeyboardInterrupt

    run_filesystem_menu(
        disk_path=path,
        input_fn=fake_input,
        output_fn=output.append,
    )

    assert "Returning to main menu." in "\n".join(output)

    assert path.read_bytes() == before
    assert fs.read_file("notes.txt") == b"Preserved"
