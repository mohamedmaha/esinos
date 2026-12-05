
import subprocess
import sys

from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAIN_SCRIPT = PROJECT_ROOT / "code" / "main.py"


# ==========================================
# END-TO-END TEST HELPER
# ==========================================

def run_esinos(commands=(), *, arguments=()):

    input_data = "".join(
        f"{command}\n"
        for command in commands
    )

    process = subprocess.run(
        [
            sys.executable,
            str(MAIN_SCRIPT),
            *arguments,
        ],
        input=input_data,
        text=True,
        capture_output=True,
        cwd=PROJECT_ROOT,
        timeout=20,
    )

    assert process.returncode == 0, (
        f"ESINOS exited with code "
        f"{process.returncode}\n"
        f"STDOUT:\n{process.stdout}\n"
        f"STDERR:\n{process.stderr}"
    )

    assert "Traceback" not in process.stderr

    return process.stdout


# ==========================================
# MAIN MENU
# ==========================================

def test_unified_main_menu_options():

    output = run_esinos(["0"])

    expected_options = [
        "[1] FCFS Scheduling",
        "[2] SJF Scheduling",
        "[3] Round Robin Scheduling",
        "[4] Priority Scheduling",
        "[5] Compare All Algorithms",
        "[6] Custom CPU Scheduling",
        "[7] Memory Management",
        "[8] Paging & Address Translation",
        "[9] Page Replacement",
        "[10] Virtual Memory",
        "[11] TLB Management",
        "[12] Effective Access Time",
        "[13] Inode-Based File System",
        "[0] Exit",
    ]

    assert "EDUCATIONAL OPERATING SYSTEM SIMULATOR" in output

    assert "CPU SCHEDULING" in output

    assert "MEMORY MANAGEMENT" in output
    assert "FILE SYSTEM" in output
    assert "[3] Compare FCFS vs SJF" not in output
    assert "[5] Compare FCFS vs SJF vs RR" not in output

    for option in expected_options:

        assert option in output

    assert "Exiting ESINOS." in output


# ==========================================
# NEW LABORATORY ROUTING
# ==========================================

@pytest.mark.parametrize(
    "option,commands,expected",
    [
        (
            "8",
            [
                "8", "4", "128",
                "1", "2", "3",
                "4", "275",
                "0",
            ],
            [
                "ESINOS | PAGING & ADDRESS TRANSLATION",
                "Mapped Page 2 to Frame 3.",
                "Physical Address: 403",
            ],
        ),
        (
            "9",
            [
                "7 0 1 2 0 3 0 4 2 3 0 3 2",
                "3",
                "1",
                "0",
            ],
            [
                "ESINOS | PAGE REPLACEMENT LABORATORY",
                "Algorithm: FIFO",
                "Page Faults: 10",
                "Page Hits: 3",
            ],
        ),
        (
            "10",
            [
                "8", "3", "128",
                "915 10 130 275 15 400 20",
                "4",
                "0",
            ],
            [
                "ESINOS | VIRTUAL MEMORY LABORATORY",
                "ESINOS | VIRTUAL MEMORY COMPARISON",
                "Best strategy: LRU / OPT",
                "Minimum page faults: 5",
            ],
        ),
        (
            "11",
            [
                "8", "3", "128",
                "0 128 10 256 20",
                "1", "2",
                "3",
                "0",
            ],
            [
                "ESINOS | TLB LABORATORY",
                "ESINOS | TLB POLICY COMPARISON",
                "Best TLB strategy: LRU",
                "Maximum TLB hits: 2",
            ],
        ),
        (
            "12",
            [
                "1",
                "80", "0",
                "0",
            ],
            [
                "ESINOS | MEMORY PERFORMANCE LABORATORY",
                "ESINOS | EFFECTIVE ACCESS TIME REPORT",
                "EAT with TLB: 130.00 ns",
                "Saved Time: 70.00 ns",
            ],
        ),
    ],
)
def test_main_menu_routes_to_laboratory(
    option,
    commands,
    expected,
):

    output = run_esinos([
        option,
        *commands,
        "0",
    ])

    for text in expected:

        assert text in output

    assert "Returning to main menu." in output

    assert "Exiting ESINOS." in output

    # Main menu must be displayed again.
    assert output.count(
        "[12] Effective Access Time"
    ) == 2


# ==========================================
# MULTIPLE LABORATORIES
# ==========================================

def test_navigation_between_all_new_laboratories():

    output = run_esinos([
        # Paging
        "8",
        "8", "4", "128",
        "3",
        "0",

        # Page Replacement
        "9",
        "0 1 0",
        "2",
        "1",
        "0",

        # Virtual Memory
        "10",
        "8", "3", "128",
        "0 128 10",
        "1",
        "0",

        # TLB
        "11",
        "8", "3", "128",
        "0 128 10",
        "1", "2",
        "1",
        "0",

        # EAT
        "12",
        "1", "80", "0",
        "0",

        # Exit application
        "0",
    ])

    expected_sections = [
        "ESINOS | PAGING & ADDRESS TRANSLATION",
        "ESINOS | PAGE REPLACEMENT REPORT",
        "ESINOS | VIRTUAL MEMORY REPORT",
        "ESINOS | TLB SIMULATION REPORT",
        "ESINOS | EFFECTIVE ACCESS TIME REPORT",
    ]

    positions = [
        output.index(section)
        for section in expected_sections
    ]

    assert positions == sorted(positions)

    assert output.count(
        "Returning to main menu."
    ) == 5

    assert output.count(
        "[12] Effective Access Time"
    ) == 6

    assert "Exiting ESINOS." in output


# ==========================================
# INPUT VALIDATION AND EXIT
# ==========================================

def test_invalid_main_menu_options():

    output = run_esinos([
        "99",
        "abc",
        "-1",
        "",
        "0",
    ])

    assert output.count(
        "Invalid option"
    ) == 4

    assert "Exiting ESINOS." in output


def test_main_menu_handles_eof():

    output = run_esinos()

    assert "[0] Exit" in output


def test_laboratory_handles_eof():

    output = run_esinos([
        "12",
        "1",
        "80",
    ])

    assert (
        "ESINOS | MEMORY PERFORMANCE LABORATORY"
        in output
    )

    assert "Returning to main menu." in output


# ==========================================
# BACKWARD COMPATIBILITY
# ==========================================

def test_existing_fcfs_command_line_demo():

    output = run_esinos(
        arguments=["--demo-fcfs"]
    )

    assert "FCFS" in output

    assert "[12] Effective Access Time" not in output


def test_existing_contiguous_memory_menu():

    output = run_esinos([
        "7",
        "100",
        "3",
        "0",
        "0",
    ])

    assert "ESINOS | PHYSICAL MEMORY MAP" in output

    assert "Total Memory: 100 B" in output

    assert "Free Memory: 100 B" in output

    assert "Exiting ESINOS." in output
