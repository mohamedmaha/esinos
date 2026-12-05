"""Tests for the unified ESINOS prompt engine."""

from io import StringIO

import pytest

from esinos.ui.common import prompts
from esinos.ui.common.console import create_console

from esinos.ui.scheduling.menus.process_input import (
    read_integer,
)


@pytest.mark.parametrize(
    "prompt,accent,expected",
    [
        ("Select an option: ", "brand", "brand"),
        ("RR quantum [default 3]: ", "brand", "cpu"),
        ("Arrival time: ", "cpu", "cpu"),
        ("Page number: ", "memory", "memory"),
        ("Filename: ", "filesystem", "filesystem"),
        ("Delete 'a.txt'? [y/N]: ", "filesystem", "warning"),
        ("Type FORMAT to confirm: ", "filesystem", "error"),
    ],
)
def test_semantic_prompt_colors(prompt, accent, expected):

    prefix = prompts.build_prompt_prefix(prompt, accent)

    assert prefix.plain == "❯ "
    assert prefix.style == expected


@pytest.mark.parametrize(
    "value",
    ["", "  content with spaces  ", "[bold]literal[/bold]"],
)
def test_interactive_input_is_not_modified(
    monkeypatch, value
):

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    received = []

    def fake_input(prompt):

        received.append(prompt)

        return value

    monkeypatch.setattr(
        prompts, "_REAL_INPUT", fake_input
    )

    monkeypatch.setattr(
        prompts,
        "get_interactive_console",
        lambda *args: console,
    )

    result = prompts.read_prompt(
        fake_input,
        print,
        "filesystem",
        "File content: ",
    )

    assert result == value
    assert received == ["File content: "]
    assert "❯" in buffer.getvalue()


def test_injected_input_callback_is_preserved(monkeypatch):

    def unexpected(*args):

        pytest.fail("Custom input must not use Rich.")

    monkeypatch.setattr(
        prompts,
        "get_interactive_console",
        unexpected,
    )

    received = []

    def fake_input(prompt):

        received.append(prompt)

        return " 42 "

    result = prompts.read_prompt(
        fake_input, print, "cpu", "Burst time: "
    )

    assert result == " 42 "
    assert received == ["Burst time: "]


def test_custom_output_callback_is_preserved(monkeypatch):

    def fake_input(prompt):
        return "7"

    def unexpected(*args):
        pytest.fail("Custom output must not use Rich.")

    monkeypatch.setattr(
        prompts, "_REAL_INPUT", fake_input
    )

    monkeypatch.setattr(
        prompts,
        "get_interactive_console",
        unexpected,
    )

    assert prompts.read_prompt(
        fake_input,
        lambda message: None,
        "memory",
        "Page number: ",
    ) == "7"


def test_plain_terminal_fallback(monkeypatch):

    received = []

    def fake_input(prompt):

        received.append(prompt)
        return "0"

    monkeypatch.setattr(
        prompts, "_REAL_INPUT", fake_input
    )

    monkeypatch.setattr(
        prompts,
        "get_interactive_console",
        lambda *args: None,
    )

    assert prompts.read_prompt(
        fake_input, print, "brand", "Select an option: "
    ) == "0"

    assert received == ["Select an option: "]


@pytest.mark.parametrize(
    "exception",
    [EOFError, KeyboardInterrupt],
)
def test_interrupts_propagate(exception):

    def fake_input(prompt):

        raise exception()

    with pytest.raises(exception):

        prompts.read_prompt(
            fake_input,
            print,
            "brand",
            "Select an option: ",
        )


def test_internal_output_adapter(monkeypatch):

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    def fake_input(prompt):
        return "128"

    def adapter(message):
        pass

    adapter._esinos_prompt_output = print

    monkeypatch.setattr(
        prompts, "_REAL_INPUT", fake_input
    )

    monkeypatch.setattr(
        prompts,
        "get_interactive_console",
        lambda *args: console,
    )

    assert prompts.read_prompt(
        fake_input,
        adapter,
        "memory",
        "Page size: ",
    ) == "128"

    assert "❯" in buffer.getvalue()


def test_existing_integer_validation():

    answers = iter(["invalid", "-1", ""])

    messages = []

    value = read_integer(
        "Quantum [default 3]: ",
        minimum=1,
        default=3,
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    assert value == 3
    assert len(messages) >= 2
