"""Unified presentation of ESINOS input prompts."""

import builtins

from rich.text import Text

from esinos.ui.common.console import (
    get_interactive_console,
)


_REAL_INPUT = builtins.input
_REAL_PRINT = builtins.print


PROMPT_ACCENTS = frozenset({
    "brand",
    "cpu",
    "memory",
    "filesystem",
    "warning",
    "error",
})


def resolve_prompt_style(prompt, accent="brand"):
    """Resolve the semantic accent of an input prompt."""

    if accent not in PROMPT_ACCENTS:

        raise ValueError("Unknown prompt accent.")

    if not isinstance(prompt, str):

        raise TypeError("Prompt must be a string.")

    normalized = prompt.strip()

    # Destructive operations override module colors.

    if normalized == "Type FORMAT to confirm:":

        return "error"

    if (
        normalized.startswith("Delete ")
        and normalized.endswith("[y/N]:")
    ):

        return "warning"

    # RR configuration is part of CPU scheduling,
    # including prompts originating from the main menu.

    if accent == "brand" and normalized.startswith(
        ("RR quantum", "Comparison RR quantum")
    ):

        return "cpu"

    return accent


def build_prompt_prefix(prompt, accent="brand"):
    """Build a semantic, literal Rich prompt marker."""

    return Text(
        "❯ ",
        style=resolve_prompt_style(prompt, accent),
    )


def read_prompt(input_fn, output_fn, accent, prompt=""):
    """Read raw user input without altering input semantics.

    Rich mode is restricted to genuine interactive sessions.

    Custom callbacks, redirected streams and NO_COLOR
    retain the historical input behavior.
    """

    # Preserve custom input callbacks exactly.

    if input_fn is not _REAL_INPUT:

        return input_fn(prompt)

    # A small number of internal UI helpers forward
    # output through a presentation-only callback.

    original_output = getattr(
        output_fn,
        "_esinos_prompt_output",
        output_fn,
    )

    if original_output is not _REAL_PRINT:

        return input_fn(prompt)

    console = get_interactive_console(
        input_fn,
        original_output,
    )

    if console is None:

        return input_fn(prompt)

    # Print the semantic marker only.
    #
    # The original prompt is still handled by input(),
    # preserving native line editing and prompt text.

    console.print(
        build_prompt_prefix(prompt, accent),
        end="",
        soft_wrap=True,
    )

    # Do not strip input, convert values, apply defaults,
    # catch EOFError or catch KeyboardInterrupt here.

    return input_fn(prompt)
