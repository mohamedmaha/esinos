
from collections.abc import Callable

from esinos.memory.allocation.manager import MemoryManager
from esinos.ui.memory.reports.memory_map import render_memory_map

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


def _read_positive_integer(
    prompt: str,
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> int:
    """Read a strictly positive integer."""

    while True:
        raw = _esinos_prompt(input_fn, output_fn, 'memory', prompt).strip()

        try:
            value = int(raw)
        except ValueError:
            _esinos_feedback(input_fn, output_fn, 'warning', "Invalid integer. Please try again.")
            continue

        if value < 1:
            _esinos_feedback(input_fn, output_fn, 'warning', "Value must be >= 1.")
            continue

        return value


def _read_pid(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> str:
    """Read a non-empty process identifier."""

    while True:
        pid = _esinos_prompt(input_fn, output_fn, 'memory', "Process PID: ").strip()

        if pid:
            return pid

        _esinos_feedback(input_fn, output_fn, 'warning', "PID cannot be empty.")


def _read_strategy(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> str:
    """Select an allocation strategy."""

    strategies = {
        "1": "first_fit",
        "2": "best_fit",
        "3": "worst_fit",
    }

    while True:
        choice = _esinos_prompt(input_fn, output_fn, 'memory',
            "Strategy [1=First, 2=Best, 3=Worst] "
            "(default 1): "
        ).strip()

        if choice == "":
            choice = "1"

        if choice in strategies:
            return strategies[choice]

        _esinos_feedback(input_fn, output_fn, 'warning',
            "Invalid strategy. Choose 1, 2 or 3."
        )


def run_memory_menu(
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> None:
    """Run a contiguous-memory session."""

    from rich.text import Text

    from esinos.ui.common.layout import process_palette
    from esinos.ui.common.navigation import breadcrumb
    from esinos.ui.common.messages import status_message

    from esinos.ui.memory.reports.memory_map import (
        build_visual_memory_map,
    )

    console = interactive_memory_console(
        input_fn, output_fn
    )

    # Remember process colors throughout the session.

    seen_pids = []

    def notify(message, level="info"):

        if console is None:
            output_fn(message)
        else:
            console.print(
                status_message(message, level=level),
                width=min(console.width, 112),
            )

    def display_map():

        if console is None:

            output_fn("\n" + render_memory_map(manager))

        else:

            for block in manager.blocks:

                if (
                    not block.is_free
                    and block.pid not in seen_pids
                ):
                    seen_pids.append(block.pid)

            console.print()

            console.print(
                build_visual_memory_map(
                    manager,
                    width=min(console.width, 112),
                    palette=process_palette(seen_pids),
                )
            )

            console.print()

    try:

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

        manager = MemoryManager(capacity)

        display_map()

        while True:

            if console is None:

                output_fn("\nESINOS - MEMORY MANAGEMENT")
                output_fn("[1] Allocate Memory")
                output_fn("[2] Release Memory")
                output_fn("[3] Show Memory Map")
                output_fn("[0] Back to Main Menu")

            else:

                console.print(
                    build_memory_navigation(),
                    width=min(console.width, 112),
                )

            choice = _esinos_prompt(input_fn, output_fn, 'memory',
                "Select an option: "
            ).strip()

            if choice == "0":

                notify("Returning to main menu.")

                return

            elif choice == "1":

                pid = _read_pid(
                    input_fn, output_fn
                )

                size = _read_positive_integer(
                    "Requested size (bytes): ",
                    input_fn,
                    output_fn,
                )

                strategy = _read_strategy(
                    input_fn, output_fn
                )

                try:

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

            elif choice == "2":

                pid = _read_pid(
                    input_fn, output_fn
                )

                try:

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

            elif choice == "3":

                display_map()

            else:

                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):

        if console is None:
            _esinos_feedback(input_fn, output_fn, 'info', "\nReturning to main menu.")
        else:
            notify("Returning to main menu.")

        return



def interactive_memory_console(input_fn, output_fn):
    """Select Rich only for a genuine terminal session."""

    import builtins

    from esinos.ui.common.console import create_console
    from esinos.ui.common.layout import supports_visuals

    if input_fn is not builtins.input:
        return None

    if output_fn is not builtins.print:
        return None

    if not supports_visuals():
        return None

    console = create_console()

    if console.width < 48:
        return None

    return console


def build_memory_navigation():

    from rich import box
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    table = Table.grid(
        expand=True,
        padding=(0, 1),
        pad_edge=False,
    )

    table.add_column(width=4)
    table.add_column(ratio=1)

    operations = (
        (1, "Allocate Memory"),
        (2, "Release Memory"),
        (3, "Show Memory Map"),
        (0, "Back to Main Menu"),
    )

    for number, label in operations:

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
