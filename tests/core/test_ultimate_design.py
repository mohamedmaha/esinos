"""Tests for the ultimate ESINOS design engine."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.scheduling.algorithms.fcfs import schedule_fcfs

from esinos.ui.common import console, layout
from esinos.ui.common.console import render_plain

from esinos.ui.scheduling.reports.report import (
    build_visual_report,
    show_visual_report,
)


def simulate(processes):
    results, gantt = schedule_fcfs(processes)
    return SchedulingSummary(tuple(results), tuple(gantt))


@pytest.fixture
def summary():
    return simulate([
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ])


@pytest.mark.parametrize("width", [48, 80, 112])
def test_report_width(summary, width):

    output = render_plain(
        build_visual_report(summary, "FCFS", width=width),
        width=width,
    )

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "First Come First Served" in output
    assert "PROCESS ANALYSIS" in output
    assert "CPU ACTIVITY" in output
    assert "\x1b" not in output


def test_real_metrics(summary):

    output = render_plain(
        build_visual_report(summary, "FCFS"),
        width=100,
    )

    assert "3.33" in output
    assert "6.33" in output
    assert "100.00%" in output

    for pid in ("P1", "P2", "P3"):
        assert pid in output


def test_idle_and_short_intervals():

    summary = simulate([
        Process("P1", 2, 10000),
        Process("P2", 10002, 1),
    ])

    output = render_plain(
        build_visual_report(summary, "FCFS"),
        width=100,
    )

    assert "IDLE" in output
    assert "10003" in output
    assert "chart resolution" in output


def test_plain_fallback(summary, monkeypatch):

    monkeypatch.setattr(
        layout, "supports_visuals", lambda: False
    )

    assert show_visual_report(summary, "FCFS") is False


def test_interactive_report(summary, monkeypatch):

    buffer = StringIO()

    terminal = console.create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        layout, "supports_visuals", lambda: True
    )

    monkeypatch.setattr(
        console, "create_console", lambda: terminal
    )

    assert show_visual_report(summary, "FCFS") is True

    output = buffer.getvalue()

    assert "CPU EXECUTION TIMELINE" in output
    assert "Simulation completed" in output
    assert "SCHEDULING SUMMARY" not in output
