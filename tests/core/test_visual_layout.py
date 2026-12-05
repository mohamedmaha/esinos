"""Tests for the premium ESINOS layout."""

import pytest

from esinos.ui.common.console import render_plain

from esinos.ui.common.layout import (
    wordmark,
    screen_header,
    metric_strip,
    ratio_bar,
    process_palette,
)


def test_logo_fixed_dimensions():

    lines = wordmark().splitlines()

    assert len(lines) == 5
    assert all(len(line) == 35 for line in lines)


def test_logo_uniform_letter_spacing():

    for line in wordmark().splitlines():

        for position in (5, 11, 17, 23, 29):
            assert line[position] == " "


def test_compact_header():

    output = render_plain(
        screen_header(
            "OS SIMULATOR",
            width=48,
            branded=True,
        ),
        width=48,
    )

    assert "E S I N O S" in output


def test_metric_strip():

    output = render_plain(
        metric_strip([
            ("Waiting", "3.33"),
            ("Turnaround", "6.33"),
        ])
    )

    assert "Waiting" in output
    assert "3.33" in output
    assert "6.33" in output


def test_ratio_bar():

    bar = ratio_bar(25, 100, width=20)

    assert bar.plain.count("█") == 5
    assert bar.plain.count("░") == 15
    assert "25.00%" in bar.plain

    with pytest.raises(ValueError):
        ratio_bar(101, 100)


def test_process_colors():

    first = process_palette(["P1", "P2", "P1"])

    second = process_palette(["P1", "P2"])

    assert first == second
    assert first["P1"] != first["P2"]
