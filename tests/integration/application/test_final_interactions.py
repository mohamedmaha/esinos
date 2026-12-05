"""End-to-end interaction tests for the ESINOS application."""

import os
import subprocess
import sys

from io import StringIO
from pathlib import Path

import pytest

from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.analysis.consistency import (
    check_filesystem,
)

from esinos.ui.common import console as console_api

from esinos.ui.common.console import create_console

from esinos.ui.scheduling.menus.custom_scheduling import (
    run_custom_scheduling,
)

from esinos.ui.memory.menus.memory_menu import (
    run_memory_menu,
)

from esinos.ui.memory.menus.paging_menu import (
    run_paging_menu,
)

from esinos.ui.memory.menus.replacement_menu import (
    run_replacement_menu,
)

from esinos.ui.memory.menus.virtual_memory_menu import (
    run_virtual_memory_menu,
)

from esinos.ui.memory.menus.tlb_menu import (
    run_tlb_menu,
)

from esinos.ui.memory.menus.eat_menu import (
    run_eat_menu,
)

from esinos.ui.filesystem.filesystem_menu import (
    run_filesystem_menu,
)


ROOT = Path(__file__).resolve().parents[3]

MAIN = ROOT / "code" / "main.py"

REFERENCES = "7 0 1 2 0 3 0 4 2 3 0 3 2"

VM_ADDRESSES = "915 10 130 275 15 400 20"

TLB_ADDRESSES = "0 128 10 256 20"


# ==================================================
# 1. REAL APPLICATION EXECUTION
# ==================================================

def run_application(directory, answers):

    environment = os.environ.copy()

    environment["NO_COLOR"] = "1"
    environment["TERM"] = "dumb"
    environment["PYTHONIOENCODING"] = "utf-8"

    completed = subprocess.run(
        [sys.executable, str(MAIN)],
        input="\n".join(answers) + "\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        cwd=directory,
        env=environment,
        timeout=30,
    )

    assert completed.returncode == 0, (
        completed.stdout + "\n" + completed.stderr
    )

    assert "Traceback" not in completed.stderr

    assert "\x1b" not in completed.stdout

    assert "Exiting ESINOS." in completed.stdout

    return completed.stdout


# ==================================================
# 2. ALL THIRTEEN MAIN APPLICATION ROUTES
# ==================================================

SCENARIOS = [
    (
        "FCFS",
        ["1"],
        ["ESINOS | CPU SCHEDULING | FCFS"],
    ),
    (
        "SJF",
        ["2"],
        ["ESINOS | CPU SCHEDULING | SJF"],
    ),
    (
        "Round Robin",
        ["3", "2"],
        [
            "ESINOS | CPU SCHEDULING | RR",
            "Time quantum: 2",
        ],
    ),
    (
        "Priority",
        ["4"],
        ["ESINOS | CPU SCHEDULING | PRIORITY"],
    ),
    (
        "CPU Comparison",
        ["5", "2"],
        ["FOUR-WAY SCHEDULING COMPARISON"],
    ),
    (
        "Custom CPU",
        [
            "6",
            "1",
            "0",
            "-5",
            "5",
            "",
            "1",
            "0",
        ],
        [
            "Value must be >= 1.",
            "1 processes created successfully.",
            "ESINOS | CPU SCHEDULING | FCFS",
        ],
    ),
    (
        "Physical Memory",
        [
            "7", "1024",
            "1", "P1", "256", "1",
            "1", "P2", "2048", "1",
            "2", "P1",
            "3",
            "0",
        ],
        [
            "PHYSICAL MEMORY MAP",
            "Allocated P1:",
            "Allocation failed:",
            "Released P1.",
        ],
    ),
    (
        "Paging",
        [
            "8", "8", "4", "128",
            "1", "2", "3",
            "4", "275",
            "2", "2",
            "4", "275",
            "0",
        ],
        [
            "Mapped Page 2 to Frame 3.",
            "Physical Address: 403",
            "Unmapped Page 2.",
            "Page fault: page 2 is not present.",
        ],
    ),
    (
        "Page Replacement",
        [
            "9", REFERENCES, "3",
            "1", "2", "3", "4",
            "0",
        ],
        [
            "PAGE REPLACEMENT REPORT",
            "Page Faults: 10",
            "Page Faults: 9",
            "Page Faults: 7",
            "PAGE REPLACEMENT COMPARISON",
        ],
    ),
    (
        "Virtual Memory",
        [
            "10", "8", "3", "128",
            VM_ADDRESSES,
            "1", "2", "3", "4",
            "0",
        ],
        [
            "VIRTUAL MEMORY REPORT",
            "Page Faults: 6",
            "Page Faults: 5",
        ],
    ),
    (
        "TLB",
        [
            "11", "8", "3", "128",
            TLB_ADDRESSES, "1", "2",
            "1", "2", "3",
            "0",
        ],
        [
            "TLB SIMULATION REPORT",
            "TLB Hits: 1",
            "TLB Hits: 2",
            "TLB POLICY COMPARISON",
        ],
    ),
    (
        "EAT",
        [
            "12",
            "5", "100", "10", "1000",
            "1", "40", "0",
            "6", "8", "3", "128",
            TLB_ADDRESSES, "1", "2",
            "4",
            "0",
        ],
        [
            "EFFECTIVE ACCESS TIME REPORT",
            "EAT without TLB: 200.00 ns",
            "EAT with TLB: 170.00 ns",
            "EAT PERFORMANCE COMPARISON",
            "770.00 ns",
        ],
    ),
    (
        "File System",
        [
            "13",
            "1", "notes.txt", "Hello ESINOS",
            "2", "notes.txt",
            "3", "notes.txt", "Updated content",
            "5", "6", "7", "8", "9", "10",
            "4", "notes.txt", "n",
            "11", "format",
            "0",
        ],
        [
            "File created successfully.",
            "Hello ESINOS",
            "File updated successfully.",
            "ROOT DIRECTORY",
            "INODE TABLE",
            "BLOCK BITMAP",
            "Status: CLEAN",
            "Deletion cancelled.",
            "Formatting cancelled.",
        ],
    ),
]


@pytest.mark.parametrize(
    "name,answers,expected",
    SCENARIOS,
    ids=[case[0] for case in SCENARIOS],
)
def test_main_application_routes(
    tmp_path, name, answers, expected
):

    # The final invalid option verifies that the
    # session has actually returned to the main menu.

    output = run_application(
        tmp_path,
        answers + ["99", "0"],
    )

    for token in expected:

        assert token in output, (
            f"{name}: missing expected output {token!r}"
        )

    before, marker, after = output.rpartition(
        "Invalid option. Please try again."
    )

    assert marker

    # Require the main menu after the final expected
    # report and before the invalid-option sentinel.

    last_result = max(
        before.rfind(token)
        for token in expected
    )

    assert last_result >= 0

    assert "\nMAIN MENU\n" in before[last_result:]

    assert "Exiting ESINOS." in after


# ==================================================
# 3. EOF HANDLING
# ==================================================

def test_main_menu_eof(tmp_path):

    run_application(tmp_path, [])


# ==================================================
# 4. PERSISTENCE AND DESTRUCTIVE CONFIRMATIONS
# ==================================================

def test_filesystem_persistence(tmp_path):

    run_application(
        tmp_path,
        [
            "13",
            "1", "notes.txt", "Original content",
            "3", "notes.txt", "  Updated content  ",
            "0", "0",
        ],
    )

    path = tmp_path / "esinos.disk"

    fs = FileSystem.open(path)

    assert fs.read_file("notes.txt") == (
        b"  Updated content  "
    )

    before = path.read_bytes()

    # Start an entirely new application process.

    output = run_application(
        tmp_path,
        [
            "13",
            "2", "notes.txt",
            "4", "notes.txt", "n",
            "11", "format",
            "10",
            "0", "0",
        ],
    )

    assert "  Updated content  " in output
    assert "Deletion cancelled." in output
    assert "Formatting cancelled." in output
    assert "Status: CLEAN" in output

    assert path.read_bytes() == before

    # Confirm deletion explicitly.

    output = run_application(
        tmp_path,
        [
            "13",
            "4", "notes.txt", "y",
            "1", "temporary.txt", "Temporary",
            "11", "FORMAT",
            "10",
            "0", "0",
        ],
    )

    assert "File deleted successfully." in output
    assert "Virtual disk formatted successfully." in output

    reopened = FileSystem.open(path)

    assert reopened.get_statistics().file_count == 0

    assert check_filesystem(path).is_clean


# ==================================================
# 5. CORRUPTED DISK PROTECTION
# ==================================================

def test_corrupted_disk_is_not_overwritten(tmp_path):

    path = tmp_path / "esinos.disk"

    original = b"Invalid ESINOS disk"

    path.write_bytes(original)

    output = run_application(
        tmp_path,
        [
            "13",
            "10",
            "11",
            "0",
            "0",
        ],
    )

    assert "INVALID_DISK_SIZE" in output

    assert "Status: CORRUPTED" in output

    assert path.read_bytes() == original


# ==================================================
# 6. INTERRUPTION HANDLING IN ALL LABORATORIES
# ==================================================

LABORATORIES = [
    run_custom_scheduling,
    run_memory_menu,
    run_paging_menu,
    run_replacement_menu,
    run_virtual_memory_menu,
    run_tlb_menu,
    run_eat_menu,
    run_filesystem_menu,
]


@pytest.mark.parametrize(
    "laboratory",
    LABORATORIES,
    ids=[lab.__name__ for lab in LABORATORIES],
)
@pytest.mark.parametrize(
    "exception",
    [EOFError, KeyboardInterrupt],
)
def test_laboratory_interruptions(
    tmp_path, laboratory, exception
):

    messages = []

    def interrupted(prompt):

        raise exception()

    kwargs = {}

    if laboratory is run_filesystem_menu:

        kwargs["disk_path"] = (
            tmp_path / "interrupted.disk"
        )

    laboratory(
        input_fn=interrupted,
        output_fn=messages.append,
        **kwargs,
    )

    assert "Returning to main menu." in (
        "\n".join(messages)
    )


# ==================================================
# 7. REAL MENU-TO-EXPLORER INTEGRATION
# ==================================================

EXPLORER_SCENARIOS = [
    (
        run_replacement_menu,
        [REFERENCES, "3"],
        ["6", "0 1", "2"],
    ),
    (
        run_virtual_memory_menu,
        ["8", "3", "128", VM_ADDRESSES],
        ["5", "4", "2", "64", "0 64 128"],
    ),
    (
        run_tlb_menu,
        ["8", "3", "128", TLB_ADDRESSES, "1", "2"],
        ["5", "1"],
    ),
]


@pytest.mark.parametrize(
    "laboratory,configuration,reconfiguration",
    EXPLORER_SCENARIOS,
    ids=[
        case[0].__name__
        for case in EXPLORER_SCENARIOS
    ],
)
def test_step_explorer_menu_integration(
    monkeypatch,
    laboratory,
    configuration,
    reconfiguration,
):

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        console_api,
        "get_interactive_console",
        lambda *args: terminal,
    )

    answers = iter(
        configuration
        + [
            "s",       # No previous simulation
            "1",       # Run FIFO
            "s",       # Open step explorer
            "g 4",
            "p",
            "a",
            "0",       # Back to laboratory
        ]
        + reconfiguration
        + [
            "s",       # Previous result must be cleared
            "0",
        ]
    )

    messages = []

    laboratory(
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = buffer.getvalue()

    assert "STEP 04 /" in output
    assert "STEP 03 /" in output

    assert "COMPLETE TRACE" in output

    assert "Returning to laboratory." in output

    assert output.count(
        "Run an individual simulation first."
    ) == 2

    # No unconsumed answers: the entire navigation
    # sequence must actually have been executed.

    assert next(answers, None) is None
