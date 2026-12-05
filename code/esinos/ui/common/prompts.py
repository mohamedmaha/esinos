
"""Unified input prompt presentation for ESINOS.

This module provides semantic prompt styling across the terminal
interface while preserving native input behavior.

Prompt colors reflect the active subsystem or the severity
of the requested operation.

Rich prompt markers are restricted to genuine interactive
sessions. Custom callbacks and unsupported terminal configurations
retain the original plain-text interaction behavior.
"""

import builtins
from collections.abc import Callable

from rich.text import Text

from esinos.ui.common.console import get_interactive_console


# ============================================================
# PROMPT CONFIGURATION
# ============================================================


# Preserve the original built-in interaction functions.
_REAL_INPUT = builtins.input
_REAL_PRINT = builtins.print

# Supported semantic accents from the shared ESINOS theme.
PROMPT_ACCENTS = frozenset(
    {
        "brand",
        "cpu",
        "memory",
        "filesystem",
        "warning",
        "error",
    }
)


# ============================================================
# SEMANTIC PROMPT STYLE RESOLUTION
# ============================================================


def resolve_prompt_style(
    prompt: str,
    accent: str = "brand",
) -> str:
    """Resolve the semantic style of an input prompt.

    Destructive operation prompts override subsystem accents.

    Round Robin configuration prompts use the CPU scheduling
    accent when invoked with the default application accent.

    Args:
        prompt: Original input prompt.
        accent: Default semantic accent.

    Returns:
        The resolved Rich style name.

    Raises:
        ValueError: If the accent is unsupported.
        TypeError: If the prompt is not a string.
    """
    if accent not in PROMPT_ACCENTS:
        raise ValueError("Unknown prompt accent.")

    if not isinstance(prompt, str):
        raise TypeError("Prompt must be a string.")

    # Normalize only for style detection, not for actual input.
    normalized = prompt.strip()

    # Destructive formatting requires the error accent.
    if normalized == "Type FORMAT to confirm:":
        return "error"

    # File deletion confirmation requires the warning accent.
    if (
        normalized.startswith("Delete ")
        and normalized.endswith("[y/N]:")
    ):
        return "warning"

    # Round Robin configuration belongs to CPU scheduling,
    # even when the prompt originates from the main menu.
    if accent == "brand" and normalized.startswith(
        ("RR quantum", "Comparison RR quantum")
    ):
        return "cpu"

    return accent


# ============================================================
# VISUAL PROMPT MARKER
# ============================================================


def build_prompt_prefix(
    prompt: str,
    accent: str = "brand",
) -> Text:
    """Build a literal Rich prompt marker with a semantic accent.

    The marker is rendered separately from the original prompt,
    allowing native input handling to remain unchanged.
    """
    return Text(
        "❯ ",
        style=resolve_prompt_style(prompt, accent),
    )


# ============================================================
# INTERACTIVE INPUT AND PLAIN-TEXT FALLBACK
# ============================================================


def read_prompt(
    input_fn: Callable[[str], str],
    output_fn: Callable[..., object],
    accent: str,
    prompt: str = "",
) -> str:
    """Read raw user input while preserving native input semantics.

    Rich presentation is enabled only for supported interactive
    sessions using the original built-in interaction functions.

    Args:
        input_fn: Function responsible for reading user input.
        output_fn: Function responsible for displaying output.
        accent: Default semantic prompt accent.
        prompt: Original prompt passed to the input function.

    Returns:
        The unmodified value returned by the input function.

    Custom callbacks, redirected streams, narrow terminals, and
    NO_COLOR configurations retain the original input behavior.

    Input normalization, conversion, default values, and exception
    handling remain the responsibility of the calling component.
    """

    # Preserve custom input callbacks without additional rendering.
    if input_fn is not _REAL_INPUT:
        return input_fn(prompt)

    # Some internal presentation callbacks wrap the original
    # output function while retaining its interactive identity.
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

    # Fall back to native input when visual rendering is unavailable.
    if console is None:
        return input_fn(prompt)

    # Render only the semantic marker. The original prompt remains
    # handled by input(), preserving native terminal line editing.
    console.print(
        build_prompt_prefix(prompt, accent),
        end="",
        soft_wrap=True,
    )

    # Preserve raw input and allow EOFError and KeyboardInterrupt
    # to propagate to the appropriate application-level handlers.
    return input_fn(prompt)
