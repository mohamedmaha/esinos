"""Tests for unified semantic feedback."""

from io import StringIO

import pytest

from esinos.ui.common import feedback

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.scheduling.menus.process_input import (
    read_integer,
)


@pytest.mark.parametrize(
    "level",
    ["success", "info", "warning", "error"],
)
def test_semantic_feedback(level):

    output = render_plain(
        feedback.build_feedback(
            "Example message.",
            level=level,
        )
    )

    assert "Example message." in output
    assert level.upper() in output
    assert "\x1b" not in output


@pytest.mark.parametrize(
    "message,expected",
    [
        ("Hello\x1b[31m", r"Hello\x1b[31m"),
        ("Hello\nWorld", r"Hello\nWorld"),
        ("révision [CPU]", "révision [CPU]"),
    ],
)
def test_safe_feedback_text(message, expected):

    assert feedback.safe_feedback_text(message) == expected


def test_custom_input_preserves_output(monkeypatch, capsys):

    def unexpected(*args):
        pytest.fail("Custom input must not use Rich.")

    monkeypatch.setattr(
        feedback.console_api,
        "get_interactive_console",
        unexpected,
    )

    feedback.emit_feedback(
        lambda prompt: "0",
        print,
        "info",
        "Returning to main menu.",
    )

    assert capsys.readouterr().out == "Returning to main menu.\n"


def test_custom_output_preserves_exact_message():

    messages = []

    original = "\nInvalid option. Please try again."

    feedback.emit_feedback(
        input,
        messages.append,
        "warning",
        original,
    )

    assert messages == [original]


def test_plain_terminal_fallback(monkeypatch, capsys):

    monkeypatch.setattr(
        feedback.console_api,
        "get_interactive_console",
        lambda *args: None,
    )

    feedback.emit_feedback(
        input,
        print,
        "warning",
        "Invalid option.",
    )

    assert capsys.readouterr().out == "Invalid option.\n"


def test_interactive_feedback(monkeypatch):

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=80,
    )

    monkeypatch.setattr(
        feedback.console_api,
        "get_interactive_console",
        lambda *args: console,
    )

    feedback.emit_feedback(
        input,
        print,
        "warning",
        "Invalid value.",
    )

    output = buffer.getvalue()

    assert "WARNING" in output
    assert "Invalid value." in output


def test_integer_validation_is_unchanged():

    answers = iter(["invalid", "-2", "5"])
    messages = []

    value = read_integer(
        "Burst time: ",
        minimum=1,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    assert value == 5
    assert "Invalid value. Enter an integer." in messages
    assert "Value must be >= 1." in messages


@pytest.mark.parametrize(
    "exception",
    [EOFError, KeyboardInterrupt],
)
def test_output_exceptions_propagate(exception):

    def fail(message):
        raise exception()

    with pytest.raises(exception):

        feedback.emit_feedback(
            input,
            fail,
            "info",
            "Example.",
        )
