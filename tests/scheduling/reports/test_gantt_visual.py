"""Tests for the visual CPU execution timeline."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.scheduling.algorithms.fcfs import schedule_fcfs

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.scheduling.reports.report import (
    render_scheduling_report,
)

from esinos.ui.scheduling.reports import gantt_visual


@pytest.fixture
def summary():

    processes = [
        Process("P1", 2, 5),
        Process("P2", 7, 1),
    ]

    results, gantt = schedule_fcfs(processes)

    return SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )


def test_proportional_boundaries(summary):

    assert gantt_visual.timeline_boundaries(
        summary, 40
    ) == [0, 10, 35, 40]


def test_bar_exact_width(summary):

    bar = gantt_visual.build_timeline_bar(
        summary, 40
    )

    assert cell_len(bar.plain) == 40


def test_bar_process_identifiers(summary):

    bar = gantt_visual.build_timeline_bar(
        summary, 40
    )

    assert "P1" in bar.plain
    assert "P2" in bar.plain
    assert "IDLE" in bar.plain


def test_axis_endpoints(summary):

    axis = gantt_visual.build_time_axis(
        summary, 40
    )

    assert axis.plain.startswith("0")
    assert axis.plain.endswith("8")
    assert len(axis.plain) == 40


def test_idle_legend(summary):

    legend = gantt_visual.build_legend(summary)

    assert "IDLE" in legend.plain


def test_interval_table(summary):

    output = render_plain(
        gantt_visual.build_interval_table(summary)
    )

    assert "Process" in output
    assert "Duration" in output
    assert "P1" in output
    assert "P2" in output
    assert "IDLE" in output


def test_invalid_scaling():

    with pytest.raises(ValueError):
        gantt_visual.scaled_position(0, 0, 40)

    with pytest.raises(ValueError):
        gantt_visual.scaled_position(11, 10, 40)


def test_narrow_timeline(summary):

    output = render_plain(
        gantt_visual.build_execution_timeline(
            summary,
            width=42,
        ),
        width=42,
    )

    assert "EXECUTION INTERVALS" in output
    assert "P1" in output
    assert "P2" in output


def test_short_interval_resolution():

    results, gantt = schedule_fcfs([
        Process("P1", 0, 10000),
        Process("P2", 10000, 1),
    ])

    summary = SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )

    output = render_plain(
        gantt_visual.build_execution_timeline(
            summary,
            width=100,
        ),
        width=100,
    )

    assert "display resolution" in output
    assert "P2" in output
    assert "10001" in output


def test_plain_mode_fallback(summary, monkeypatch):

    monkeypatch.setattr(
        gantt_visual,
        "supports_visuals",
        lambda: False,
    )

    report = render_scheduling_report(
        summary,
        "FCFS",
    )

    assert gantt_visual.show_execution_timeline(
        summary,
        report,
    ) is False


def test_visual_report_integration(
    summary,
    monkeypatch,
):

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        gantt_visual,
        "supports_visuals",
        lambda: True,
    )

    monkeypatch.setattr(
        gantt_visual,
        "create_console",
        lambda: console,
    )

    report = render_scheduling_report(
        summary,
        "FCFS",
    )

    assert gantt_visual.show_execution_timeline(
        summary,
        report,
    ) is True

    output = buffer.getvalue()

    assert "CPU EXECUTION TIMELINE" in output
    assert "EXECUTION INTERVALS" in output
    assert "SCHEDULING SUMMARY" in output
    assert "Average Waiting Time" in output
    assert "\x1b" not in output
