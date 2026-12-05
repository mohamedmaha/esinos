"""Tests for the shared ESINOS presentation layer."""

from io import StringIO

import pytest

from esinos.ui.common.console import (
    create_console,
    render_plain,
)
from esinos.ui.common.components import (
    make_panel,
    make_metrics,
)
from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)
from esinos.ui.common.messages import status_message
from esinos.ui.common.theme import COLORS


def test_plain_console_has_no_ansi_codes():
    buffer = StringIO()
    console = create_console(file=buffer, plain=True)

    console.print("ESINOS", style="brand")

    assert "ESINOS" in buffer.getvalue()
    assert "\x1b" not in buffer.getvalue()


def test_literal_markup_is_preserved():
    assert "[example]" in render_plain("[example]")


def test_panel_contains_title_and_content():
    output = render_plain(
        make_panel("CPU", "Simulation ready")
    )

    assert "CPU" in output
    assert "Simulation ready" in output


def test_metrics_contains_labels_and_values():
    output = render_plain(
        make_metrics([("Waiting Time", "3.33")])
    )

    assert "Waiting Time" in output
    assert "3.33" in output


def test_breadcrumb():
    output = breadcrumb("Memory", "Paging")

    assert output.plain == "ESINOS / Memory / Paging"


def test_section_title():
    assert "CPU" in render_plain(section_title("CPU"))


def test_status_messages():
    result = status_message(
        "Simulation complete",
        level="success",
    )

    assert result.plain == "[SUCCESS] Simulation complete"

    with pytest.raises(ValueError):
        status_message("Invalid", level="unknown")


def test_required_theme_colors():
    required = {
        "brand",
        "cpu",
        "memory",
        "filesystem",
        "success",
        "warning",
        "error",
        "muted",
    }

    assert required <= COLORS.keys()
