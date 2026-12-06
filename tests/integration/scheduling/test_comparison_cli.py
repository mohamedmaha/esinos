
"""Integration tests for the unified CPU scheduling comparison."""

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
MAIN = ROOT / "code" / "main.py"

COMPARISON_TITLE = "ESINOS - FOUR-WAY SCHEDULING COMPARISON"


# ============================================================
# TEST UTILITIES
# ============================================================


def run_esinos(*arguments, user_input=None):
    """Execute ESINOS and capture its output and exit status."""
    return subprocess.run(
        [sys.executable, "-B", str(MAIN), *arguments],
        input=user_input,
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )


# ============================================================
# DIRECT COMMAND-LINE COMPARISON
# ============================================================


@pytest.mark.parametrize(
    ("arguments", "expected_quantum"),
    [
        ((), 2),
        (("--quantum", "3"), 3),
    ],
    ids=["default-quantum", "custom-quantum"],
)
def test_direct_comparison(arguments, expected_quantum):
    result = run_esinos("--compare-all", *arguments)

    assert result.returncode == 0
    assert COMPARISON_TITLE in result.stdout
    assert "FCFS" in result.stdout
    assert "SJF" in result.stdout
    assert f"RR(q={expected_quantum})" in result.stdout
    assert "PRIORITY" in result.stdout
    assert "Best average WT:" in result.stdout
    assert "Best average RT:" in result.stdout
    assert "MAIN MENU" not in result.stdout


# ============================================================
# INTERACTIVE COMPARISON
# ============================================================


@pytest.mark.parametrize(
    ("user_input", "expected_quantum"),
    [
        ("5\n\n0\n", 2),
        ("5\n3\n0\n", 3),
    ],
    ids=["default-quantum", "custom-quantum"],
)
def test_interactive_comparison(user_input, expected_quantum):
    result = run_esinos(user_input=user_input)

    assert result.returncode == 0
    assert "[5] Compare All Algorithms" in result.stdout
    assert COMPARISON_TITLE in result.stdout
    assert f"RR(q={expected_quantum})" in result.stdout
    assert "PRIORITY" in result.stdout
    assert "Exiting ESINOS." in result.stdout


def test_interactive_rejects_invalid_quantum():
    result = run_esinos(
        user_input="5\n0\n5\nabc\n0\n"
    )

    assert result.returncode == 0
    assert result.stdout.count("Invalid quantum") == 2
    assert COMPARISON_TITLE not in result.stdout
    assert "Exiting ESINOS." in result.stdout


# ============================================================
# COMMAND-LINE VALIDATION
# ============================================================


@pytest.mark.parametrize("quantum", ["0", "-2", "abc"])
def test_cli_rejects_invalid_quantum(quantum):
    result = run_esinos(
        "--compare-all",
        "--quantum",
        quantum,
    )

    assert result.returncode != 0
    assert "error:" in result.stderr.lower()
    assert COMPARISON_TITLE not in result.stdout


@pytest.mark.parametrize(
    "arguments",
    [
        ("--quantum", "2"),
        ("--demo-fcfs", "--quantum", "2"),
    ],
    ids=["missing-mode", "unsupported-mode"],
)
def test_cli_rejects_invalid_quantum_usage(arguments):
    result = run_esinos(*arguments)

    assert result.returncode != 0
    assert (
        "--quantum requires --demo-rr or --compare-all"
        in result.stderr
    )


# ============================================================
# APPLICATION REGRESSION
# ============================================================


def test_individual_demonstrations_still_work():
    result = run_esinos(
        user_input="1\n2\n3\n2\n4\n5\n2\n0\n"
    )

    assert result.returncode == 0

    assert "CPU SCHEDULING | FCFS" in result.stdout
    assert "CPU SCHEDULING | SJF" in result.stdout
    assert "CPU SCHEDULING | RR" in result.stdout
    assert "CPU SCHEDULING | PRIORITY" in result.stdout

    assert COMPARISON_TITLE in result.stdout
    assert "Exiting ESINOS." in result.stdout


# ============================================================
# HELP AND MUTUALLY EXCLUSIVE MODES
# ============================================================


def test_help_includes_supported_comparison_options():
    result = run_esinos("--help")

    assert result.returncode == 0

    assert "--demo-fcfs" in result.stdout
    assert "--demo-sjf" in result.stdout
    assert "--demo-rr" in result.stdout
    assert "--demo-priority" in result.stdout
    assert "--compare-all" in result.stdout
    assert "--quantum" in result.stdout

    assert "--compare-fcfs-sjf" not in result.stdout


@pytest.mark.parametrize(
    "demo_flag",
    [
        "--demo-fcfs",
        "--demo-sjf",
        "--demo-rr",
        "--demo-priority",
    ],
)
def test_comparison_conflicts_with_other_demos(demo_flag):
    result = run_esinos("--compare-all", demo_flag)

    assert result.returncode != 0
    assert "error:" in result.stderr.lower()


def test_removed_comparison_option_is_rejected():
    result = run_esinos("--compare-fcfs-sjf")

    assert result.returncode != 0
    assert "unrecognized arguments" in result.stderr.lower()
