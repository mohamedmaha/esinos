"""Validate the visual CPU comparison dashboard."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.summary import SchedulingSummary

from esinos.scheduling.algorithms.fcfs import schedule_fcfs
from esinos.scheduling.algorithms.sjf import schedule_sjf
from esinos.scheduling.algorithms.rr import schedule_rr
from esinos.scheduling.algorithms.priority import schedule_priority

from esinos.ui.common import console, layout
from esinos.ui.common.console import render_plain

from esinos.ui.scheduling.reports import comparison_four as comparison

from esinos.ui.scheduling.reports.gantt_visual import (
    timeline_palette,
)


@pytest.fixture
def summaries():

    processes = [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=2),
        Process("P3", 2, 4, priority=1),
        Process("P4", 4, 1, priority=4),
    ]

    runs = (
        schedule_fcfs(processes),
        schedule_sjf(processes),
        schedule_rr(processes, 2),
        schedule_priority(processes),
    )

    return tuple(
        SchedulingSummary(tuple(results), tuple(gantt))
        for results, gantt in runs
    )


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_comparison(summaries, width):

    output = render_plain(
        comparison.build_visual_comparison(
            *summaries, 2, width=width
        ),
        width=width,
    )

    assert "EXECUTION TIMELINES" in output
    assert "PERFORMANCE MATRIX" in output
    assert "PERFORMANCE INSIGHTS" in output

    for name in ("FCFS", "SJF", "RR", "PRIORITY"):
        assert name in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_real_metric_winners(summaries):

    mapping = dict(zip(
        ("FCFS", "SJF", "RR", "PRIORITY"),
        summaries,
    ))

    assert comparison.comparison_winners(
        mapping, "average_waiting_time"
    ) == ("SJF",)

    assert comparison.comparison_winners(
        mapping, "average_turnaround_time"
    ) == ("SJF",)

    assert comparison.comparison_winners(
        mapping, "average_response_time"
    ) == ("RR",)


def test_equal_results(summaries):

    mapping = {
        name: summaries[0]
        for name in ("FCFS", "SJF", "RR", "PRIORITY")
    }

    assert comparison.comparison_winners(
        mapping, "average_waiting_time"
    ) == ("FCFS", "SJF", "RR", "PRIORITY")


def test_invalid_quantum(summaries):

    with pytest.raises(ValueError):
        comparison.build_visual_comparison(
            *summaries, 0
        )


def test_different_workloads(summaries):

    results, gantt = schedule_fcfs([
        Process("P9", 0, 7),
    ])

    different = SchedulingSummary(
        tuple(results), tuple(gantt)
    )

    with pytest.raises(ValueError):
        comparison.build_visual_comparison(
            summaries[0],
            different,
            summaries[2],
            summaries[3],
            2,
        )


def test_shared_scale(summaries):

    palette = timeline_palette(summaries[0])

    total = max(s.makespan for s in summaries)

    for summary in summaries:

        bar = comparison.build_comparison_bar(
            summary,
            total,
            60,
            palette,
        )

        assert cell_len(bar.plain) == 61

    axis = comparison.build_shared_axis(total, 60)

    assert axis.plain.startswith("0")
    assert axis.plain.endswith(str(total))


def test_plain_fallback(summaries, monkeypatch):

    monkeypatch.setattr(
        layout, "supports_visuals", lambda: False
    )

    assert comparison.show_visual_comparison(
        *summaries, 2
    ) is False


def test_interactive_comparison(summaries, monkeypatch):

    buffer = StringIO()

    terminal = console.create_console(
        file=buffer,
        plain=True,
        width=112,
    )

    monkeypatch.setattr(
        layout, "supports_visuals", lambda: True
    )

    monkeypatch.setattr(
        console, "create_console", lambda: terminal
    )

    assert comparison.show_visual_comparison(
        *summaries, 2
    ) is True

    output = buffer.getvalue()

    assert "PERFORMANCE INSIGHTS" in output
    assert "Comparison completed successfully" in output
