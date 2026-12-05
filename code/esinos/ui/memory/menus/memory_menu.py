
from collections.abc import Callable

from esinos.memory.allocation.manager import MemoryManager
from esinos.ui.memory.reports.memory_map import render_memory_map


def _read_positive_integer(
    prompt: str,
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> int:
    """Read a strictly positive integer."""

    while True:
        raw = input_fn(prompt).strip()

        try:
            value = int(raw)
        except ValueError:
            output_fn("Invalid integer. Please try again.")
            continue

        if value < 1:
            output_fn("Value must be >= 1.")
            continue

        return value


def _read_pid(
    input_fn: Callable[[str], str],
    output_fn: Callable[[str], None],
) -> str:
    """Read a non-empty process identifier."""

    while True:
        pid = input_fn("Process PID: ").strip()

        if pid:
            return pid

        output_fn("PID cannot be empty.")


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
        choice = input_fn(
            "Strategy [1=First, 2=Best, 3=Worst] "
            "(default 1): "
        ).strip()

        if choice == "":
            choice = "1"

        if choice in strategies:
            return strategies[choice]

        output_fn(
            "Invalid strategy. Choose 1, 2 or 3."
        )


def run_memory_menu(
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> None:
    """
    Run an interactive contiguous-memory session.

    Allocations are preserved until the user
    returns to the main menu.
    """

    try:
        output_fn("\nESINOS - MEMORY MANAGEMENT")

        capacity = _read_positive_integer(
            "Memory capacity (bytes): ",
            input_fn,
            output_fn,
        )

        manager = MemoryManager(capacity)

        output_fn("\n" + render_memory_map(manager))

        while True:
            output_fn("\nESINOS - MEMORY MANAGEMENT")
            output_fn("[1] Allocate Memory")
            output_fn("[2] Release Memory")
            output_fn("[3] Show Memory Map")
            output_fn("[0] Back to Main Menu")

            choice = input_fn(
                "Select an option: "
            ).strip()

            if choice == "0":
                output_fn("Returning to main menu.")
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
                    output_fn(
                        f"Allocation error: {error}"
                    )

                else:
                    if block is None:
                        output_fn(
                            "Allocation failed: no contiguous "
                            "free block large enough."
                        )
                    else:
                        output_fn(
                            f"Allocated {pid}: "
                            f"[{block.start}, {block.end}) "
                            f"using {strategy}."
                        )

                output_fn(
                    "\n" + render_memory_map(manager)
                )

            elif choice == "2":
                pid = _read_pid(
                    input_fn, output_fn
                )

                try:
                    manager.release(pid)

                except KeyError:
                    output_fn(
                        f"No allocation found for PID {pid}."
                    )

                else:
                    output_fn(f"Released {pid}.")

                output_fn(
                    "\n" + render_memory_map(manager)
                )

            elif choice == "3":
                output_fn(
                    "\n" + render_memory_map(manager)
                )

            else:
                output_fn(
                    "Invalid option. Please try again."
                )

    except (EOFError, KeyboardInterrupt):
        output_fn("\nReturning to main menu.")
        return
