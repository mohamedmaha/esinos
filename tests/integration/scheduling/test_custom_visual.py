"""Tests for the ultimate custom CPU laboratory."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.scheduling.models.process import Process

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.scheduling.menus import (
    custom_scheduling as custom,
    process_input,
)


@pytest.fixture
def processes():

    return [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=2),
        Process("P3", 2, 4, priority=1),
        Process("P4", 4, 1, priority=4),
    ]


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_custom_dashboard(processes, width):

    output = render_plain(
        custom.build_custom_dashboard(
            processes,
            width=width,
        ),
        width=width,
    )

    assert "CONFIGURED WORKLOAD" in output
    assert "CPU BURST DISTRIBUTION" in output
    assert "SELECT SCHEDULING ALGORITHM" in output

    for number in range(6):
        assert f"[{number}]" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_real_workload_metrics(processes):

    output = render_plain(
        custom.build_custom_dashboard(processes),
        width=100,
    )

    assert "13 u" in output
    assert "Last Arrival" in output
    assert "4 u" in output

    for process in processes:
        assert process.pid in output


def test_injected_callbacks_use_plain_mode():

    assert process_input.interactive_console(
        lambda prompt: "0",
        lambda message: None,
    ) is None


def test_all_visual_routes(processes, monkeypatch):

    terminal = create_console(
        file=StringIO(),
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        custom,
        "interactive_console",
        lambda *args: terminal,
    )

    monkeypatch.setattr(
        custom,
        "read_processes",
        lambda **kwargs: processes,
    )

    calls = []

    def individual(summary, algorithm, *, quantum=None):

        calls.append((algorithm, quantum))

        assert summary.process_count == 4

        return True

    def comparison(*summaries, quantum):

        assert len(summaries) == 4

        calls.append(("COMPARE", quantum))

        return True

    monkeypatch.setattr(
        custom,
        "show_visual_report",
        individual,
    )

    monkeypatch.setattr(
        custom,
        "show_visual_comparison",
        comparison,
    )

    answers = iter([
        "1",
        "2",
        "3", "",
        "4",
        "5", "",
        "0",
    ])

    custom.run_custom_scheduling(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    assert calls == [
        ("FCFS", None),
        ("SJF", None),
        ("RR", 3),
        ("PRIORITY", None),
        ("COMPARE", 2),
    ]


def test_visual_process_input(monkeypatch):

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        process_input,
        "interactive_console",
        lambda *args: terminal,
    )

    answers = iter(["1", "0", "5", ""])

    processes = process_input.read_processes(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    assert len(processes) == 1
    assert processes[0].pid == "P1"
    assert processes[0].burst_time == 5
    assert processes[0].priority == 1

    assert "Workload Configuration" in buffer.getvalue()
    assert "P1" in buffer.getvalue()
    assert "created successfully" in buffer.getvalue()
