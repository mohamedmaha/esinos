"""Quality tests for the ultimate home dashboard."""

import re

import pytest

from rich.cells import cell_len

from esinos.ui.common.console import render_plain

from esinos.ui.common.main_menu import build_main_menu


def render_home(width):
    """Render a home screen at a specified terminal width."""

    return render_plain(
        build_main_menu(width=width),
        width=width,
    )


@pytest.mark.parametrize("width", [48, 80, 112, 160])
def test_home_responsive_layout(width):

    output = render_home(width)

    for number in range(14):

        pattern = rf"\[{number}\]"

        assert len(re.findall(pattern, output)) == 1

    assert "CPU SCHEDULING" in output
    assert "MEMORY MANAGEMENT" in output
    assert "FILE SYSTEM" in output
    assert "NAVIGATION" in output

    assert all(
        cell_len(line.rstrip()) <= min(width, 112)
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_wide_dashboard_alignment():

    output = render_home(112)

    assert any(
        "CPU SCHEDULING" in line
        and "MEMORY MANAGEMENT" in line
        for line in output.splitlines()
    )

    assert any(
        "FILE SYSTEM" in line
        and "NAVIGATION" in line
        for line in output.splitlines()
    )


def test_compact_dashboard_stacks_panels():

    output = render_home(64)

    assert not any(
        "CPU SCHEDULING" in line
        and "MEMORY MANAGEMENT" in line
        for line in output.splitlines()
    )


def test_navigation_is_not_duplicated():

    output = render_home(112)

    assert output.count("Exit Simulator") == 1
    assert output.count("13 operations") == 1

    assert "Select an option:" not in output
