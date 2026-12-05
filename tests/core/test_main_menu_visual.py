"""Tests for ESINOS visual main navigation."""

from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock

from esinos.ui.common.console import render_plain
from esinos.ui.common import main_menu


class FakeTerminal(StringIO):

    def isatty(self):
        return True


def test_all_menu_options_are_present():
    output = render_plain(
        main_menu.build_main_menu(),
        width=100,
    )

    for number in range(14):
        assert f"[{number}]" in output


def test_menu_contains_all_subsystems():
    output = render_plain(
        main_menu.build_main_menu(),
        width=100,
    )

    assert "CPU SCHEDULING" in output
    assert "MEMORY MANAGEMENT" in output
    assert "FILE SYSTEM" in output


def test_narrow_terminal_menu():
    output = render_plain(
        main_menu.build_main_menu(width=48),
        width=48,
    )

    assert "E S I N O S" in output
    assert "[13]" in output
    assert "[0]" in output
    assert "\x1b" not in output


def test_non_interactive_terminal():
    assert not main_menu.supports_rich_menu(
        stdin=StringIO(),
        stdout=StringIO(),
        environ={},
    )


def test_no_color_environment():
    assert not main_menu.supports_rich_menu(
        stdin=FakeTerminal(),
        stdout=FakeTerminal(),
        environ={"NO_COLOR": "1"},
    )


def test_dumb_terminal():
    assert not main_menu.supports_rich_menu(
        stdin=FakeTerminal(),
        stdout=FakeTerminal(),
        environ={"TERM": "dumb"},
    )


def test_plain_menu_fallback(monkeypatch):
    monkeypatch.setattr(
        main_menu,
        "supports_rich_menu",
        lambda: False,
    )

    assert main_menu.show_main_menu() is False


def test_interactive_menu_rendering(monkeypatch):
    monkeypatch.setattr(
        main_menu,
        "supports_rich_menu",
        lambda: True,
    )

    console = SimpleNamespace(
        width=100,
        print=Mock(),
    )

    monkeypatch.setattr(
        main_menu,
        "create_console",
        lambda: console,
    )

    assert main_menu.show_main_menu() is True

    console.print.assert_called_once()
