
from pathlib import Path
import subprocess
import sys

import pytest

from esinos.ui.memory.menus.memory_menu import run_memory_menu


ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "code" / "main.py"


def run_session(*answers):
    """Execute a scripted interactive memory session."""

    inputs = iter(answers)
    output = []

    def scripted_input(_prompt):
        try:
            return next(inputs)
        except StopIteration:
            raise EOFError from None

    run_memory_menu(
        input_fn=scripted_input,
        output_fn=output.append,
    )

    return "\n".join(output)


def test_initial_memory_map():
    output = run_session("100", "3", "0")

    assert "ESINOS | PHYSICAL MEMORY MAP" in output
    assert "Total Memory: 100 B" in output
    assert "[FREE:100B]" in output
    assert "Used Memory: 0 B" in output


def test_invalid_capacity_retries():
    output = run_session(
        "abc", "0", "100", "0"
    )

    assert "Invalid integer. Please try again." in output
    assert "Value must be >= 1." in output
    assert "Total Memory: 100 B" in output


def test_allocate_with_default_first_fit():
    output = run_session(
        "100",
        "1", "P1", "20", "",
        "0",
    )

    assert (
        "Allocated P1: [0, 20) using first_fit."
        in output
    )
    assert "[P1:20B]" in output
    assert "Used Memory: 20 B" in output


def fragmented_session(strategy_choice):
    """Prepare free holes of 40, 20 and 60 bytes."""

    answers = ["150"]

    for pid, size in (
        ("A", 40),
        ("SEP1", 10),
        ("B", 20),
        ("SEP2", 10),
        ("C", 60),
        ("SEP3", 10),
    ):
        answers.extend([
            "1", pid, str(size), "1"
        ])

    for pid in ("A", "B", "C"):
        answers.extend(["2", pid])

    answers.extend([
        "1", "P4", "18", strategy_choice,
        "0",
    ])

    return run_session(*answers)


@pytest.mark.parametrize(
    "choice,start,strategy",
    [
        ("1", 0, "first_fit"),
        ("2", 50, "best_fit"),
        ("3", 80, "worst_fit"),
    ],
)
def test_interactive_strategy_selection(
    choice, start, strategy
):
    output = fragmented_session(choice)

    assert (
        f"Allocated P4: [{start}, {start + 18}) "
        f"using {strategy}."
    ) in output


def test_release_and_coalesce():
    output = run_session(
        "100",
        "1", "P1", "30", "",
        "1", "P2", "20", "",
        "2", "P1",
        "2", "P2",
        "2", "UNKNOWN",
        "0",
    )

    assert "Released P1." in output
    assert "Released P2." in output
    assert "[FREE:100B]" in output
    assert "Memory Utilization: 0.00%" in output
    assert (
        "No allocation found for PID UNKNOWN."
        in output
    )


def test_duplicate_pid_preserves_memory():
    output = run_session(
        "100",
        "1", "P1", "20", "1",
        "1", "P1", "30", "2",
        "0",
    )

    assert "Allocation error:" in output
    assert "already owns memory" in output
    assert "[P1:20B]" in output
    assert "[P1:30B]" not in output


def test_fragmentation_prevents_allocation():
    output = run_session(
        "100",
        "1", "A", "30", "1",
        "1", "B", "30", "1",
        "1", "C", "30", "1",
        "2", "A",
        "2", "C",
        "1", "D", "50", "3",
        "0",
    )

    assert "Allocation failed:" in output
    assert "Free Memory: 70 B" in output
    assert "Largest Free Block: 40 B" in output
    assert "External Fragmentation: 30 B" in output


def test_invalid_inputs_retry():
    output = run_session(
        "100",
        "1", "", "P1",
        "abc", "0", "10",
        "9", "2",
        "0",
    )

    assert "PID cannot be empty." in output
    assert "Invalid integer. Please try again." in output
    assert "Value must be >= 1." in output
    assert "Invalid strategy." in output
    assert (
        "Allocated P1: [0, 10) using best_fit."
        in output
    )


def test_eof_returns_to_main_menu():
    output = run_session(
        "100", "1"
    )

    assert "Returning to main menu." in output


def test_main_menu_memory_integration():
    result = subprocess.run(
        [sys.executable, str(MAIN)],
        input=(
            "7\n100\n"
            "1\nP1\n30\n1\n"
            "3\n0\n0\n"
        ),
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )

    assert result.returncode == 0
    assert "ESINOS | PHYSICAL MEMORY MAP" in result.stdout
    assert (
        "Allocated P1: [0, 30) using first_fit."
        in result.stdout
    )
    assert "Exiting ESINOS." in result.stdout
