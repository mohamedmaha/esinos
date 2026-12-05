
import subprocess
import sys

from pathlib import Path

from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.filesystem.storage.superblock import BITMAP_OFFSET


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAIN_SCRIPT = PROJECT_ROOT / "code" / "main.py"


def run_esinos(directory, answers):
    """Execute the complete ESINOS application."""

    result = subprocess.run(
        [sys.executable, str(MAIN_SCRIPT)],
        input="\n".join(answers) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=directory,
        timeout=60,
    )

    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )

    assert "Traceback" not in result.stderr

    return result.stdout


# ==================================================
# MAIN MENU INTEGRATION
# ==================================================

def test_main_menu_contains_filesystem_option(tmp_path):
    output = run_esinos(tmp_path, ["0"])

    assert "MAIN MENU" in output
    assert "CPU SCHEDULING" in output
    assert "MEMORY MANAGEMENT" in output
    assert "FILE SYSTEM" in output

    assert "[13] Inode-Based File System" in output

    for number in range(1, 14):
        assert f"[{number}]" in output

    assert "Exiting ESINOS." in output

    # Merely displaying the main menu must not create a disk.
    assert not (tmp_path / "esinos.disk").exists()


def test_enter_and_leave_filesystem(tmp_path):
    output = run_esinos(tmp_path, [
        "13",
        "0",
        "0",
    ])

    assert "INODE-BASED FILE SYSTEM LABORATORY" in output
    assert "New virtual disk created." in output
    assert "Returning to main menu." in output
    assert "Exiting ESINOS." in output

    path = tmp_path / "esinos.disk"

    assert path.exists()
    assert FileSystem.open(path).file_count == 0
    assert check_filesystem(path).is_clean


# ==================================================
# COMPLETE USER WORKFLOW
# ==================================================

def test_create_and_read_from_main_menu(tmp_path):
    output = run_esinos(tmp_path, [
        "13",
        "1", "notes.txt", "Hello ESINOS!",
        "2", "notes.txt",
        "5",
        "0",
        "0",
    ])

    assert "File created successfully." in output
    assert "Hello ESINOS!" in output
    assert "Total Files: 1" in output

    fs = FileSystem.open(tmp_path / "esinos.disk")

    assert fs.read_file("notes.txt") == b"Hello ESINOS!"
    assert fs.get_inode("notes.txt").inode_number == 0
    assert fs.get_inode("notes.txt").blocks == (0,)


def test_complete_crud_workflow(tmp_path):
    output = run_esinos(tmp_path, [
        "13",
        "1", "notes.txt", "Original content",
        "2", "notes.txt",
        "3", "notes.txt", "A" * 150,
        "2", "notes.txt",
        "4", "notes.txt", "y",
        "5",
        "10",
        "0",
        "0",
    ])

    assert "File created successfully." in output
    assert "Original content" in output
    assert "File updated successfully." in output
    assert "File Size: 150 B" in output
    assert "File deleted successfully." in output
    assert "Recovered Space: 192 B" in output
    assert "Total Files: 0" in output
    assert "Status: CLEAN" in output

    fs = FileSystem.open(tmp_path / "esinos.disk")

    assert fs.file_count == 0
    assert fs.get_statistics().free_blocks == 128
    assert fs.get_statistics().free_inodes == 16


# ==================================================
# APPLICATION PERSISTENCE
# ==================================================

def test_persistence_across_application_restarts(tmp_path):
    first = run_esinos(tmp_path, [
        "13",
        "1", "persistent.txt", "Persistent content",
        "0",
        "0",
    ])

    assert "New virtual disk created." in first

    path = tmp_path / "esinos.disk"

    before = path.read_bytes()

    second = run_esinos(tmp_path, [
        "13",
        "2", "persistent.txt",
        "5",
        "0",
        "0",
    ])

    assert "Existing virtual disk opened." in second
    assert "Persistent content" in second
    assert "Total Files: 1" in second

    assert path.read_bytes() == before


# ==================================================
# ALL REPORTS
# ==================================================

def test_all_reports_from_main_menu(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("program.py", b"B" * 90)

    before = path.read_bytes()

    output = run_esinos(tmp_path, [
        "13",
        "5", "6", "7", "8", "9", "10",
        "0",
        "0",
    ])

    expected = (
        "ESINOS | ROOT DIRECTORY",
        "ESINOS | INODE TABLE",
        "ESINOS | BLOCK BITMAP",
        "ESINOS | PHYSICAL DISK MAP",
        "ESINOS | FILE SYSTEM STATISTICS",
        "ESINOS | FILE SYSTEM CHECKER",
    )

    for header in expected:
        assert header in output

    assert "Useful Data: 240 B" in output
    assert "Used Blocks: 5" in output
    assert "Internal Fragmentation: 80 B" in output
    assert "Storage Efficiency: 75.00%" in output
    assert "Status: CLEAN" in output

    assert path.read_bytes() == before


# ==================================================
# INVALID INPUT RECOVERY
# ==================================================

def test_invalid_options_and_requests(tmp_path):
    output = run_esinos(tmp_path, [
        "99",
        "13",
        "99",
        "1", "../invalid.txt", "Invalid",
        "2", "missing.txt",
        "5",
        "0",
        "0",
    ])

    assert output.count(
        "Invalid option. Please try again."
    ) == 2

    assert output.count("Error: ") == 2

    assert "Total Files: 0" in output
    assert "Exiting ESINOS." in output

    fs = FileSystem.open(tmp_path / "esinos.disk")

    assert fs.file_count == 0


# ==================================================
# EOF HANDLING
# ==================================================

def test_eof_inside_filesystem_menu(tmp_path):
    output = run_esinos(tmp_path, ["13"])

    assert "Returning to main menu." in output
    assert "Exiting ESINOS." in output

    path = tmp_path / "esinos.disk"

    assert check_filesystem(path).is_clean


def test_eof_during_incomplete_creation(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("original.txt", b"Preserved")

    before = path.read_bytes()

    output = run_esinos(tmp_path, [
        "13",
        "1", "incomplete.txt",
    ])

    assert "Returning to main menu." in output
    assert "Exiting ESINOS." in output

    assert path.read_bytes() == before
    assert not fs.exists("incomplete.txt")

    assert fs.read_file("original.txt") == b"Preserved"


# ==================================================
# FORMAT PROTECTION
# ==================================================

def test_format_confirmation_from_main_menu(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    empty_image = path.read_bytes()

    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    cancelled = run_esinos(tmp_path, [
        "13",
        "11", "format",
        "0",
        "0",
    ])

    assert "Formatting cancelled." in cancelled
    assert path.read_bytes() == before

    confirmed = run_esinos(tmp_path, [
        "13",
        "11", "FORMAT",
        "10",
        "0",
        "0",
    ])

    assert "Virtual disk formatted successfully." in confirmed
    assert "Status: CLEAN" in confirmed

    assert path.read_bytes() == empty_image
    assert fs.file_count == 0


# ==================================================
# CORRUPTION PROTECTION
# ==================================================

def test_corrupted_disk_diagnostic_from_main_menu(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"A" * 64)

    disk = VirtualDisk.open(path)
    disk.write(BITMAP_OFFSET, b"\x02")

    before = path.read_bytes()

    output = run_esinos(tmp_path, [
        "13",
        "10",
        "5",
        "11",
        "0",
        "0",
    ])

    assert "Status: CORRUPTED" in output
    assert "[REFERENCED_BLOCK_FREE]" in output
    assert "[ORPHAN_BLOCK]" in output

    assert "Virtual disk formatted successfully." not in output

    assert "Exiting ESINOS." in output
    assert path.read_bytes() == before


# ==================================================
# CROSS-MODULE REGRESSION
# ==================================================

def test_filesystem_and_memory_module_coexistence(tmp_path):
    output = run_esinos(tmp_path, [
        "13",
        "1", "notes.txt", "Preserved",
        "0",
        "12",
        "1", "80", "0",
        "0",
        "13",
        "2", "notes.txt",
        "0",
        "0",
    ])

    assert "File created successfully." in output
    assert "Preserved" in output
    assert "130" in output
    assert "Exiting ESINOS." in output

    assert output.count(
        "INODE-BASED FILE SYSTEM LABORATORY"
    ) >= 2

    fs = FileSystem.open(tmp_path / "esinos.disk")

    assert fs.read_file("notes.txt") == b"Preserved"
    assert check_filesystem(fs.path).is_clean
