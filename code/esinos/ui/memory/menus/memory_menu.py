
"""Interactive contiguous memory allocation laboratory for ESINOS.

This module connects the contiguous memory allocation engine
to the terminal interface.

Supported allocation strategies:

    - First Fit: Select the first suitable free block.
    - Best Fit: Select the smallest suitable free block.
    - Worst Fit: Select the largest suitable free block.

Users can allocate memory, release process allocations,
and inspect the current physical memory layout.

Both Rich-based and plain-text interfaces are supported.
Allocation decisions and free-block coalescing remain
delegated to the memory management engine.
"""

from collections.abc import Callable

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.allocation.manager import MemoryManager
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.memory.reports.memory_map import render_memory_map


# ============================================================
# LABORATORY CONFIGURATION
# ============================================================


MAX_RENDER_WIDTH = 112

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], None]

ALLOCATION_STRATEGIES: dict[str, str] = {
    "1": "first_fit",
    "2": "best_fit",
    "3": "worst_fit",
}

MEMORY_OPERATIONS = (
    (1, "Allocate Memory"),
    (2, "Release Memory"),
    (3, "Show Memory Map"),
    (0, "Back to Main Menu"),
)


# ============================================================
# INPUT VALIDATION
# ============================================================


def _read_positive_integer(
    prompt: str,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> int:
    """Read a strictly positive integer.

    Invalid input is rejected without interrupting
    the current interaction.
    """
    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            prompt,
        ).strip()

        try:
            value = int(raw)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Invalid integer. Please try again.",
            )
            continue

        if value < 1:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Value must be >= 1.",
            )
            continue

        return value


def _read_pid(
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> str:
    """Read a non-empty process identifier.

    Surrounding whitespace is removed before returning
    the identifier.
    """
    while True:
        pid = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "Process PID: ",
        ).strip()

        if pid:
            return pid

        _esinos_feedback(
            input_fn,
            output_fn,
            "warning",
            "PID cannot be empty.",
        )


def _read_strategy(
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> str:
    """Read the contiguous memory allocation strategy.

    First Fit is selected by default when the user
    submits an empty response.
    """
    while True:
        choice = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "Strategy [1=First, 2=Best, 3=Worst] "
            "(default 1): ",
        ).strip()

        if choice == "":
            choice = "1"

        if choice in ALLOCATION_STRATEGIES:
            return ALLOCATION_STRATEGIES[choice]

        _esinos_feedback(
            input_fn,
            output_fn,
            "warning",
            "Invalid strategy. Choose 1, 2 or 3.",
        )


# ============================================================
# TERMINAL CAPABILITY DETECTION
# ============================================================


def interactive_memory_console(
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> Console | None:
    """Return a console for supported interactive sessions.

    Delegate terminal capability detection to the common
    console module while preserving the existing public
    memory console interface.
    """
    from esinos.ui.common.console import get_interactive_console

    return get_interactive_console(input_fn, output_fn)


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(output_fn: OutputCallback) -> None:
    """Display the plain-text memory management menu."""
    output_fn("\nESINOS - MEMORY MANAGEMENT")

    for number, label in MEMORY_OPERATIONS:
        output_fn(f"[{number}] {label}")


# ============================================================
# VISUAL NAVIGATION
# ============================================================


def build_memory_navigation() -> Panel:
    """Build the visual memory operation navigation panel.

    Operation numbers and labels are shared with the
    plain-text menu to keep both interfaces consistent.
    """
    table = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    table.add_column(width=4)
    table.add_column(ratio=1)

    for number, label in MEMORY_OPERATIONS:
        table.add_row(
            Text(
                f"[{number}]",
                style="memory" if number else "muted",
            ),
            Text(label),
        )

    return Panel(
        table,
        title=Text("MEMORY OPERATIONS", style="memory"),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# INTERACTIVE MEMORY MANAGEMENT SESSION
# ============================================================


def run_memory_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the contiguous physical memory laboratory.

    The session starts with a user-defined memory capacity.

    Memory allocations and releases modify a shared
    MemoryManager instance throughout the session.

    Process colors remain stable across successive memory
    maps, including after a process releases its allocation.

    Custom callbacks and unsupported terminals retain
    the plain-text interface.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from esinos.ui.common.layout import process_palette
    from esinos.ui.common.messages import status_message
    from esinos.ui.common.navigation import breadcrumb
    from esinos.ui.memory.reports.memory_map import (
        build_visual_memory_map,
    )

    console = interactive_memory_console(input_fn, output_fn)

    # Preserve process color assignments throughout the session.
    seen_pids: list[str] = []

    def width() -> int:
        """Return the current rendering width."""
        return min(console.width, MAX_RENDER_WIDTH)

    def notify(message: str, level: str = "info") -> None:
        """Display feedback using the active presentation mode."""
        if console is None:
            output_fn(message)

        else:
            console.print(
                status_message(message, level=level),
                width=width(),
            )

    def display_map() -> None:
        """Display the current physical memory layout."""
        if console is None:
            output_fn("\n" + render_memory_map(manager))
            return

        # Remember newly encountered processes without removing
        # previous identifiers when their allocations are released.
        for block in manager.blocks:
            pid = block.pid

            if pid is not None and pid not in seen_pids:
                seen_pids.append(pid)

        console.print()

        console.print(
            build_visual_memory_map(
                manager,
                width=width(),
                palette=process_palette(seen_pids),
            )
        )

        console.print()

    try:
        # ----------------------------------------------------
        # INITIAL MEMORY CONFIGURATION
        # ----------------------------------------------------

        if console is None:
            output_fn("\nESINOS - MEMORY MANAGEMENT")

        else:
            console.print()

            console.print(
                breadcrumb("Memory Management", "Setup")
            )

            console.print(
                Text(
                    "Physical Memory Configuration",
                    style="memory",
                )
            )

            console.print(
                Text(
                    "Define the capacity of the simulated RAM.",
                    style="muted",
                )
            )

            console.print()

        capacity = _read_positive_integer(
            "Memory capacity (bytes): ",
            input_fn,
            output_fn,
        )

        # A new session begins with one completely free block.
        manager = MemoryManager(capacity)

        display_map()

        while True:
            # ------------------------------------------------
            # NAVIGATION
            # ------------------------------------------------

            if console is None:
                _show_menu(output_fn)

            else:
                console.print(
                    build_memory_navigation(),
                    width=width(),
                )

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "memory",
                "Select an option: ",
            ).strip()

            # ------------------------------------------------
            # RETURN TO MAIN MENU
            # ------------------------------------------------

            if choice == "0":
                notify("Returning to main menu.")
                return

            # ------------------------------------------------
            # CONTIGUOUS MEMORY ALLOCATION
            # ------------------------------------------------

            elif choice == "1":
                pid = _read_pid(input_fn, output_fn)

                size = _read_positive_integer(
                    "Requested size (bytes): ",
                    input_fn,
                    output_fn,
                )

                strategy = _read_strategy(input_fn, output_fn)

                try:
                    # Allocation and block splitting are handled
                    # entirely by the memory management engine.
                    block = manager.allocate(
                        pid,
                        size,
                        strategy=strategy,
                    )

                except ValueError as error:
                    notify(
                        f"Allocation error: {error}",
                        "error",
                    )

                else:
                    if block is None:
                        # Sufficient total free memory does not
                        # guarantee a sufficiently large free block.
                        notify(
                            "Allocation failed: no contiguous "
                            "free block large enough.",
                            "warning",
                        )

                    else:
                        notify(
                            f"Allocated {pid}: "
                            f"[{block.start}, {block.end}) "
                            f"using {strategy}.",
                            "success",
                        )

                display_map()

            # ------------------------------------------------
            # MEMORY RELEASE
            # ------------------------------------------------

            elif choice == "2":
                pid = _read_pid(input_fn, output_fn)

                try:
                    # The engine releases the allocation and
                    # coalesces adjacent free memory blocks.
                    manager.release(pid)

                except KeyError:
                    notify(
                        f"No allocation found for PID {pid}.",
                        "error",
                    )

                else:
                    notify(
                        f"Released {pid}.",
                        "success",
                    )

                display_map()

            # ------------------------------------------------
            # MEMORY MAP INSPECTION
            # ------------------------------------------------

            elif choice == "3":
                display_map()

            # ------------------------------------------------
            # INVALID MENU OPTION
            # ------------------------------------------------

            else:
                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):
        # Preserve the existing interruption behavior
        # for both presentation modes.
        if console is None:
            _esinos_feedback(
                input_fn,
                output_fn,
                "info",
                "\nReturning to main menu.",
            )

        else:
            notify("Returning to main menu.")

        return
