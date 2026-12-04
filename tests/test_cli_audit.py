
import subprocess
import sys

from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAIN_SCRIPT = PROJECT_ROOT / "code" / "main.py"

MAIN_MENU_MARKER = "[13] Effective Access Time"


# ==================================================
# END-TO-END EXECUTION HELPER
# ==================================================

def run_esinos(
    commands=(),
    *,
    arguments=(),
    expected_code=0,
):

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
        timeout=30,
    )

    assert process.returncode == expected_code, (
        f"Expected exit code: {expected_code}\n"
        f"Actual exit code: {process.returncode}\n"
        f"STDOUT:\n{process.stdout}\n"
        f"STDERR:\n{process.stderr}"
    )

    assert "Traceback" not in process.stderr

    return process


# ==================================================
# PART A — EOF ROBUSTNESS
# 8 TEST CASES
# ==================================================

@pytest.mark.parametrize(
    "commands",
    [
        [],
        ["7"],
        ["8"],
        ["9", "8"],
        ["10", "0 1 2"],
        ["11", "8", "3", "128"],
        ["12", "8", "3", "128", "0 128"],
        ["13", "1", "80"],
    ],
    ids=[
        "main-menu",
        "custom-scheduling",
        "contiguous-memory",
        "paging",
        "page-replacement",
        "virtual-memory",
        "tlb",
        "eat",
    ],
)
def test_eof_never_crashes_application(commands):

    process = run_esinos(commands)

    assert MAIN_MENU_MARKER in process.stdout

    assert "Exiting ESINOS." in process.stdout

    assert process.stderr == ""


# ==================================================
# PART B — SESSION ISOLATION
# 6 TEST CASES
# ==================================================

def test_paging_sessions_are_isolated():

    process = run_esinos([
        # First session
        "9",
        "8", "4", "128",
        "1", "2", "3",
        "4", "275",
        "0",

        # Second session
        "9",
        "8", "4", "128",
        "4", "275",
        "3",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    first_session = sections[1]
    second_session = sections[2]

    assert (
        "Physical Address: 403"
        in first_session
    )

    assert (
        "Page fault: page 2 is not present."
        in second_session
    )

    assert "Mapped Pages: 0" in second_session

    assert (
        "Physical Address: 403"
        not in second_session
    )


def test_contiguous_memory_sessions_are_isolated():

    process = run_esinos([
        # First session
        "8",
        "100",
        "1", "P1", "20", "1",
        "3",
        "0",

        # Second session
        "8",
        "100",
        "3",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    first_session = sections[1]
    second_session = sections[2]

    assert "Used Memory: 20 B" in first_session

    assert "Free Memory: 80 B" in first_session

    assert "Used Memory: 0 B" in second_session

    assert "Free Memory: 100 B" in second_session

    assert "Used Memory: 20 B" not in second_session


def test_page_replacement_sessions_are_isolated():

    process = run_esinos([
        # First session
        "10",
        "0 1 0",
        "2",
        "1",
        "0",

        # Second session
        "10",
        "0 1 0",
        "2",
        "1",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    for session in sections[1:3]:

        assert "Algorithm: FIFO" in session

        assert "Total References: 3" in session

        assert "Page Faults: 2" in session

        assert "Page Hits: 1" in session

        assert "Replacements: 0" in session


def test_virtual_memory_sessions_are_isolated():

    process = run_esinos([
        # First session
        "11",
        "8", "3", "128",
        "0 128 10",
        "1",
        "0",

        # Second session
        "11",
        "8", "3", "128",
        "0 128 10",
        "1",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    for session in sections[1:3]:

        assert (
            "ESINOS | VIRTUAL MEMORY REPORT"
            in session
        )

        assert "Total Accesses: 3" in session

        assert "Page Faults: 2" in session

        assert "Page Hits: 1" in session

        assert "Replacements: 0" in session


def test_tlb_sessions_are_isolated():

    process = run_esinos([
        # First session
        "12",
        "8", "3", "128",
        "0 128 10 256 20",
        "1", "2",
        "2",
        "0",

        # Second session
        "12",
        "8", "3", "128",
        "0 128 10 256 20",
        "1", "2",
        "2",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    for session in sections[1:3]:

        assert "TLB Strategy: LRU" in session

        assert "TLB Hits: 2" in session

        assert "TLB Misses: 3" in session

        assert "Page Faults: 3" in session

        assert "TLB Evictions: 1" in session

        assert "TLB Invalidations: 0" in session


def test_eat_sessions_restore_default_latencies():

    process = run_esinos([
        # First session
        "13",

        # Change latency configuration
        "5",
        "200", "20", "0",

        # Theoretical EAT
        "1", "80", "0",
        "0",

        # Second session
        "13",
        "1", "80", "0",
        "0",

        # Exit
        "0",
    ])

    sections = process.stdout.split(
        MAIN_MENU_MARKER
    )

    assert len(sections) == 4

    first_session = sections[1]
    second_session = sections[2]

    assert (
        "EAT with TLB: 260.00 ns"
        in first_session
    )

    assert (
        "EAT without TLB: 400.00 ns"
        in first_session
    )

    assert (
        "EAT with TLB: 130.00 ns"
        in second_session
    )

    assert (
        "EAT without TLB: 200.00 ns"
        in second_session
    )

    assert (
        "Memory configuration not set."
        in second_session
    )


# ==================================================
# PART C — BACKWARD COMPATIBILITY
# 6 TEST CASES
# ==================================================

@pytest.mark.parametrize(
    "arguments,expected",
    [
        (
            ["--demo-fcfs"],
            ["FCFS"],
        ),
        (
            ["--demo-sjf"],
            ["SJF"],
        ),
        (
            ["--compare-fcfs-sjf"],
            ["FCFS", "SJF"],
        ),
        (
            ["--demo-rr", "--quantum", "4"],
            ["RR", "Time quantum: 4"],
        ),
        (
            ["--compare-all", "--quantum", "2"],
            ["FCFS", "SJF", "RR"],
        ),
        (
            ["--demo-priority"],
            [
                "PRIORITY",
                "Priority Scheduling (Non-Preemptive)",
                "lower number = higher priority",
            ],
        ),
    ],
    ids=[
        "fcfs-demo",
        "sjf-demo",
        "fcfs-sjf-comparison",
        "round-robin-demo",
        "three-way-comparison",
        "priority-demo",
    ],
)
def test_legacy_cli_commands(arguments, expected):

    process = run_esinos(
        arguments=arguments,
    )

    for text in expected:

        assert text in process.stdout

    assert MAIN_MENU_MARKER not in process.stdout

    assert process.stderr == ""


# ==================================================
# PART D — ARGPARSE VALIDATION
# 3 TEST CASES
# ==================================================

@pytest.mark.parametrize(
    "arguments,expected_error",
    [
        (
            ["--quantum", "2"],
            "--quantum requires --demo-rr or --compare-all",
        ),
        (
            ["--demo-rr", "--quantum", "0"],
            "--quantum must be a positive integer",
        ),
        (
            ["--demo-fcfs", "--demo-sjf"],
            "not allowed with argument",
        ),
    ],
    ids=[
        "quantum-without-compatible-mode",
        "non-positive-quantum",
        "conflicting-demo-modes",
    ],
)
def test_invalid_cli_arguments(arguments, expected_error):

    process = run_esinos(
        arguments=arguments,
        expected_code=2,
    )

    assert expected_error in process.stderr

    assert MAIN_MENU_MARKER not in process.stdout


# ==================================================
# PART E — REPEATED NAVIGATION STRESS TEST
# 1 TEST CASE
# ==================================================

def test_repeated_navigation_stress():

    repetitions = 40

    commands = []

    for _ in range(repetitions):

        commands.extend([
            # Invalid main menu option
            "99",

            # Open EAT laboratory
            "13",

            # Theoretical EAT calculator
            "1",

            # Invalid hit rate, then valid rate
            "101",
            "80",

            # Page fault rate
            "0",

            # Return to main menu
            "0",
        ])

    # Exit application
    commands.append("0")

    process = run_esinos(commands)

    output = process.stdout

    assert output.count(
        "ESINOS | EFFECTIVE ACCESS TIME REPORT"
    ) == repetitions

    assert output.count(
        "EAT with TLB: 130.00 ns"
    ) == repetitions

    assert output.count(
        "Saved Time: 70.00 ns"
    ) == repetitions

    assert output.count(
        "Returning to main menu."
    ) == repetitions

    assert output.count(
        "Invalid option."
    ) == repetitions

    assert output.count(
        "Enter a value between 0 and 100."
    ) == repetitions

    # One initial menu, one after each invalid option,
    # and one after each completed laboratory session.
    assert output.count(
        MAIN_MENU_MARKER
    ) == 1 + repetitions * 2

    assert output.count(
        "Exiting ESINOS."
    ) == 1

    assert process.stderr == ""
