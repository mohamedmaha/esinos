
"""Interactive virtual memory laboratory for ESINOS.

This module provides configuration, simulation, comparison,
and step-by-step exploration of demand paging algorithms.

Supported replacement strategies:

    - FIFO: First In, First Out.
    - LRU: Least Recently Used.
    - OPT: Optimal page replacement.

Address translation and page replacement remain delegated
to the virtual memory engine.

Both Rich-based and plain-text interfaces are supported.
"""

from collections.abc import Callable, Sequence

from rich.console import RenderableType
from rich.text import Text

from esinos.memory.virtual.virtual_memory_simulation import (
    VirtualMemorySimulation,
    simulate_virtual_memory,
)
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)


# ============================================================
# SIMULATION CONFIGURATION
# ============================================================


MAX_PAGES = 256
MAX_FRAMES = 256
MAX_PAGE_SIZE = 65536
MAX_ADDRESSES = 128

STRATEGIES: dict[str, str] = {
    "1": "FIFO",
    "2": "LRU",
    "3": "OPT",
}

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]

MemoryConfiguration = tuple[
    int,
    int,
    int,
    tuple[int, ...],
]


# ============================================================
# INTEGER INPUT VALIDATION
# ============================================================


def _read_integer(
    prompt: str,
    *,
    minimum: int,
    maximum: int,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> int:
    """Read an integer within the specified inclusive range.

    Invalid values are rejected without interrupting
    the configuration workflow.
    """
    while True:
        raw = _esinos_prompt(
            input_fn, output_fn, "memory", prompt
        ).strip()

        try:
            value = int(raw)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter a valid integer.",
            )
            continue

        if not minimum <= value <= maximum:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Enter a value between {minimum} and {maximum}.",
            )
            continue

        return value


# ============================================================
# LOGICAL ADDRESS VALIDATION
# ============================================================


def _read_addresses(
    *,
    logical_memory_size: int,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> tuple[int, ...]:
    """Read a non-empty sequence of valid logical addresses.

    Addresses may be separated by spaces or commas.

    Access order and repeated addresses are preserved because
    both directly influence page replacement behavior.
    """
    maximum = logical_memory_size - 1

    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "Logical addresses (spaces or commas): ",
        ).strip()

        tokens = raw.replace(",", " ").split()

        if not tokens:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter at least one logical address.",
            )
            continue

        # Limit workload size to keep simulations manageable.
        if len(tokens) > MAX_ADDRESSES:
            output_fn(f"Maximum {MAX_ADDRESSES} addresses.")
            continue

        try:
            addresses = tuple(int(token) for token in tokens)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Logical addresses must be integers.",
            )
            continue

        # Every address must belong to the logical address space.
        if any(
            address < 0 or address > maximum
            for address in addresses
        ):
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Logical addresses must be between 0 and {maximum}.",
            )
            continue

        return addresses


# ============================================================
# MEMORY CONFIGURATION
# ============================================================


def _read_configuration(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> MemoryConfiguration:
    """Read the complete virtual memory configuration.

    Returns:
        A tuple containing the logical page count, physical
        frame count, page size in bytes, and logical addresses.

    All addresses are validated against the configured logical
    address space before the configuration is returned.
    """
    output_fn("")
    output_fn("VIRTUAL MEMORY CONFIGURATION")

    page_count = _read_integer(
        "Number of logical pages: ",
        minimum=1,
        maximum=MAX_PAGES,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    frame_count = _read_integer(
        "Number of physical frames: ",
        minimum=1,
        maximum=MAX_FRAMES,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    page_size = _read_integer(
        "Page size in bytes: ",
        minimum=1,
        maximum=MAX_PAGE_SIZE,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    addresses = _read_addresses(
        logical_memory_size=page_count * page_size,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    return (
        page_count,
        frame_count,
        page_size,
        addresses,
    )


# ============================================================
# PLAIN-TEXT COMPARISON REPORT
# ============================================================


def _render_comparison(
    results: Sequence[VirtualMemorySimulation],
) -> str:
    """Compare FIFO, LRU, and OPT on the same memory workload.

    Results must be provided in FIFO, LRU, and OPT order.

    The report includes page faults, page hits, replacements,
    access rates, and all strategies tied for the minimum
    number of page faults.
    """
    fifo, lru, optimal = results

    lines = [
        "ESINOS | VIRTUAL MEMORY COMPARISON",
        "=" * 72,
        "",
        f"Logical Pages: {fifo.page_count}",
        f"Physical Frames: {fifo.frame_count}",
        f"Page Size: {fifo.page_size} B",
        f"Total Accesses: {fifo.total_accesses}",
        "",
        f"{'Metric':<24} | "
        f"{'FIFO':>12} | "
        f"{'LRU':>12} | "
        f"{'OPT':>12}",
        "-" * 72,
    ]

    metrics = [
        (
            "Page Faults",
            fifo.page_faults,
            lru.page_faults,
            optimal.page_faults,
        ),
        (
            "Page Hits",
            fifo.page_hits,
            lru.page_hits,
            optimal.page_hits,
        ),
        (
            "Replacements",
            fifo.replacements,
            lru.replacements,
            optimal.replacements,
        ),
        (
            "Fault Rate",
            f"{fifo.fault_rate:.2f}%",
            f"{lru.fault_rate:.2f}%",
            f"{optimal.fault_rate:.2f}%",
        ),
        (
            "Hit Rate",
            f"{fifo.hit_rate:.2f}%",
            f"{lru.hit_rate:.2f}%",
            f"{optimal.hit_rate:.2f}%",
        ),
    ]

    # Preserve the fixed-width plain-text report format.
    for name, first, second, third in metrics:
        lines.append(
            f"{name:<24} | "
            f"{str(first):>12} | "
            f"{str(second):>12} | "
            f"{str(third):>12}"
        )

    minimum_faults = min(
        result.page_faults
        for result in results
    )

    # Include every strategy tied for the minimum fault count.
    best = " / ".join(
        result.strategy
        for result in results
        if result.page_faults == minimum_faults
    )

    lines.extend(
        [
            "",
            f"Best strategy: {best}",
            f"Minimum page faults: {minimum_faults}",
            "",
            "OPT uses future knowledge of the workload.",
            "All simulations start with empty memory.",
        ]
    )

    return "\n".join(lines)


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(
    page_count: int,
    frame_count: int,
    page_size: int,
    addresses: tuple[int, ...],
    output_fn: OutputCallback,
) -> None:
    """Display the current configuration and plain-text menu."""
    output_fn("")
    output_fn("VIRTUAL MEMORY MENU")
    output_fn("=" * 50)

    output_fn(f"Logical Pages: {page_count}")
    output_fn(f"Physical Frames: {frame_count}")
    output_fn(f"Page Size: {page_size} B")
    output_fn(f"Virtual Memory: {page_count * page_size} B")
    output_fn(f"Physical Memory: {frame_count * page_size} B")

    output_fn(
        "Logical Addresses: "
        + ", ".join(map(str, addresses))
    )

    output_fn("")
    output_fn("[1] FIFO Virtual Memory")
    output_fn("[2] LRU Virtual Memory")
    output_fn("[3] Optimal Virtual Memory")
    output_fn("[4] Compare All Strategies")
    output_fn("[5] Change Configuration")
    output_fn("[0] Back to Main Menu")


# ============================================================
# INTERACTIVE VIRTUAL MEMORY LABORATORY
# ============================================================


def run_virtual_memory_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive virtual memory laboratory.

    Users can configure memory, simulate individual replacement
    strategies, compare their performance, and explore the latest
    individual simulation step by step.

    Every simulation starts with empty physical memory.

    Configuration changes invalidate the previous exploration
    trace. Comparisons preserve the latest individual result.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.common.feedback import build_feedback
    from esinos.ui.common.messages import status_message
    from esinos.ui.memory.reports.virtual_memory_report import (
        build_visual_virtual_memory,
        build_visual_vm_comparison,
        build_vm_navigation,
    )
    from esinos.ui.memory.step_explorer import (
        run_step_explorer as _explore_last_result,
    )

    # Share one interactive console across all visual components.
    console = get_interactive_console(input_fn, output_fn)

    last_result: VirtualMemorySimulation | None = None

    def width() -> int:
        """Return the current visual width capped at 112 columns."""
        return min(console.width, 112)

    def display(renderable: RenderableType) -> None:
        """Display a visual component with surrounding spacing."""
        console.print()
        console.print(renderable, width=width())
        console.print()

    def config_output(message: str) -> None:
        """Adapt configuration messages to the active display mode."""
        if console is None:
            output_fn(message)

        elif not message:
            console.print()

        elif message == "VIRTUAL MEMORY CONFIGURATION":
            console.print(
                Text(
                    "Virtual Memory Configuration",
                    style="memory",
                ),
                width=width(),
            )

        else:
            console.print(
                status_message(message, level="warning"),
                width=width(),
            )

    # Preserve the original output identity so read_prompt()
    # can enable semantic prompt markers through this wrapper.
    config_output._esinos_prompt_output = output_fn

    try:
        # Display the laboratory introduction.
        if console is None:
            output_fn("")
            output_fn("ESINOS | VIRTUAL MEMORY LABORATORY")

        else:
            console.print()
            console.print(
                Text(
                    "ESINOS / Memory Management / Virtual Memory",
                    style="memory",
                ),
                width=width(),
            )

        (
            page_count,
            frame_count,
            page_size,
            addresses,
        ) = _read_configuration(
            input_fn=input_fn,
            output_fn=config_output,
        )

        while True:
            # ------------------------------------------------
            # Navigation and current configuration
            # ------------------------------------------------

            if console is not None:
                display(
                    build_vm_navigation(
                        page_count,
                        frame_count,
                        page_size,
                        addresses,
                        width=width(),
                    )
                )
            else:
                _show_menu(
                    page_count,
                    frame_count,
                    page_size,
                    addresses,
                    output_fn,
                )

            # Step exploration is available only in visual mode.
            if console is not None:
                if last_result is not None:
                    console.print(
                        "[S] Explore Last Simulation",
                        style="memory",
                        markup=False,
                    )
                else:
                    console.print(
                        "Run an individual simulation to unlock "
                        "step exploration.",
                        style="muted",
                        markup=False,
                    )

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "memory",
                "Select an option: ",
            ).strip()

            # ------------------------------------------------
            # Step-by-step simulation exploration
            # ------------------------------------------------

            if console is not None and choice.lower() == "s":
                if last_result is None:
                    console.print(
                        build_feedback(
                            "Run an individual simulation first.",
                            level="warning",
                        )
                    )
                else:
                    _explore_last_result(
                        last_result,
                        console=console,
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )

                continue

            # A new configuration invalidates the previous trace.
            if choice == "5":
                last_result = None

            # ------------------------------------------------
            # Individual virtual memory simulation
            # ------------------------------------------------

            if choice in STRATEGIES:
                result = simulate_virtual_memory(
                    addresses=addresses,
                    page_count=page_count,
                    frame_count=frame_count,
                    page_size=page_size,
                    strategy=STRATEGIES[choice],
                )

                # Retain the latest individual simulation.
                last_result = result

                if console is not None:
                    display(
                        build_visual_virtual_memory(
                            result,
                            width=width(),
                        )
                    )
                else:
                    output_fn(
                        render_virtual_memory_report(result)
                    )

            # ------------------------------------------------
            # FIFO, LRU, and OPT comparison
            # ------------------------------------------------

            elif choice == "4":
                # All strategies receive identical memory parameters
                # and logical address sequences.
                results = tuple(
                    simulate_virtual_memory(
                        addresses=addresses,
                        page_count=page_count,
                        frame_count=frame_count,
                        page_size=page_size,
                        strategy=strategy,
                    )
                    for strategy in ("FIFO", "LRU", "OPT")
                )

                if console is not None:
                    display(
                        build_visual_vm_comparison(
                            results,
                            width=width(),
                        )
                    )
                else:
                    output_fn(_render_comparison(results))

            # ------------------------------------------------
            # Memory configuration update
            # ------------------------------------------------

            elif choice == "5":
                (
                    page_count,
                    frame_count,
                    page_size,
                    addresses,
                ) = _read_configuration(
                    input_fn=input_fn,
                    output_fn=config_output,
                )

                if console is None:
                    _esinos_feedback(
                        input_fn,
                        output_fn,
                        "success",
                        "Configuration updated.",
                    )
                else:
                    console.print(
                        status_message(
                            "Configuration updated.",
                            level="success",
                        ),
                        width=width(),
                    )

            # ------------------------------------------------
            # Exit and invalid options
            # ------------------------------------------------

            elif choice == "0":
                if console is None:
                    _esinos_feedback(
                        input_fn,
                        output_fn,
                        "info",
                        "Returning to main menu.",
                    )
                else:
                    console.print(
                        status_message(
                            "Returning to main menu.",
                            level="info",
                        ),
                        width=width(),
                    )

                return

            else:
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "warning",
                    "Invalid option. Please try again.",
                )

    except (EOFError, KeyboardInterrupt):
        _esinos_feedback(
            input_fn,
            output_fn,
            "info",
            "\nReturning to main menu.",
        )
