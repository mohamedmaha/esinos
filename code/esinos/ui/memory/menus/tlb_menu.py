
"""Interactive Translation Lookaside Buffer laboratory for ESINOS.

This module provides configuration, simulation, comparison,
and step-by-step exploration of TLB replacement policies.

RAM and TLB replacement policies are configured independently,
allowing users to analyze translation cache performance under
different memory workloads.

Both Rich-based and plain-text interfaces are supported.

The shared TLB configuration reader is also used by the
Effective Access Time laboratory.
"""

from collections.abc import Callable

from rich.console import RenderableType

from esinos.memory.tlb.tlb_simulation import (
    TLBSimulationResult,
    compare_tlb_policies,
    simulate_with_tlb,
)
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.memory.reports.tlb_report import (
    render_tlb_comparison,
    render_tlb_report,
)


# ============================================================
# SIMULATION CONFIGURATION
# ============================================================


MAX_PAGES = 256
MAX_FRAMES = 256
MAX_PAGE_SIZE = 65536
MAX_ADDRESSES = 128
MAX_TLB_CAPACITY = 64

TLB_STRATEGIES: dict[str, str] = {
    "1": "FIFO",
    "2": "LRU",
}

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]

TLBConfiguration = tuple[
    int,
    int,
    int,
    tuple[int, ...],
    str,
    int,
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

    Invalid input is rejected without interrupting the current
    configuration workflow.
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

    The original access order and repeated addresses are
    preserved because they directly affect memory and TLB
    replacement behavior.
    """
    maximum = logical_memory_size - 1

    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "Logical addresses (spaces or commas): ",
        ).strip()

        # Accept both whitespace-separated and comma-separated input.
        tokens = raw.replace(",", " ").split()

        if not tokens:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter at least one logical address.",
            )
            continue

        # Bound the workload size to keep simulations manageable.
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
# RAM REPLACEMENT POLICY
# ============================================================


def _read_ram_strategy(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> str:
    """Read the physical memory replacement policy.

    FIFO is selected by default when the user enters an empty
    response. The RAM policy is independent of the TLB policy.
    """
    while True:
        output_fn("[1] RAM FIFO (default)")
        output_fn("[2] RAM LRU")

        choice = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "RAM strategy: ",
        ).strip()

        if choice in ("", "1"):
            return "FIFO"

        if choice == "2":
            return "LRU"

        _esinos_feedback(
            input_fn,
            output_fn,
            "warning",
            "Invalid RAM strategy.",
        )


def _read_tlb_capacity(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> int:
    """Read the maximum number of cached TLB entries."""
    return _read_integer(
        "TLB capacity: ",
        minimum=1,
        maximum=MAX_TLB_CAPACITY,
        input_fn=input_fn,
        output_fn=output_fn,
    )


# ============================================================
# SHARED TLB CONFIGURATION
# ============================================================


def read_tlb_configuration(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> TLBConfiguration:
    """Read the complete configuration for a TLB simulation.

    This function is shared by the TLB and Effective Access
    Time laboratories.

    Returns:
        A tuple containing, in order:

        - Number of logical pages.
        - Number of physical frames.
        - Page size in bytes.
        - Logical address reference sequence.
        - RAM replacement policy.
        - TLB capacity.

    The tuple structure and field order are preserved for
    compatibility with existing callers.
    """
    output_fn("")
    output_fn("TLB SIMULATION CONFIGURATION")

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

    ram_strategy = _read_ram_strategy(
        input_fn=input_fn,
        output_fn=output_fn,
    )

    tlb_capacity = _read_tlb_capacity(
        input_fn=input_fn,
        output_fn=output_fn,
    )

    return (
        page_count,
        frame_count,
        page_size,
        addresses,
        ram_strategy,
        tlb_capacity,
    )


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(
    page_count: int,
    frame_count: int,
    page_size: int,
    addresses: tuple[int, ...],
    ram_strategy: str,
    tlb_capacity: int,
    output_fn: OutputCallback,
) -> None:
    """Display the current configuration and plain-text menu."""
    output_fn("")
    output_fn("TLB MANAGEMENT MENU")
    output_fn("=" * 60)

    output_fn(f"Logical Pages: {page_count}")
    output_fn(f"Physical Frames: {frame_count}")
    output_fn(f"Page Size: {page_size} B")
    output_fn(f"RAM Strategy: {ram_strategy}")
    output_fn(f"TLB Capacity: {tlb_capacity}")
    output_fn(f"Total Accesses: {len(addresses)}")

    output_fn(
        "Logical Addresses: "
        + ", ".join(map(str, addresses))
    )

    output_fn("")
    output_fn("[1] FIFO TLB Simulation")
    output_fn("[2] LRU TLB Simulation")
    output_fn("[3] Compare TLB Policies")
    output_fn("[4] Change RAM Strategy")
    output_fn("[5] Change TLB Capacity")
    output_fn("[6] Change Full Configuration")
    output_fn("[0] Back to Main Menu")


# ============================================================
# INTERACTIVE TLB LABORATORY
# ============================================================


def run_tlb_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive TLB management laboratory.

    Users can simulate FIFO and LRU TLB policies, compare
    their performance, modify memory configuration, and
    explore individual simulation results step by step.

    Each simulation starts with a new memory workload state.

    Rich rendering and step exploration are enabled only
    for supported interactive terminal sessions.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.common.feedback import build_feedback
    from esinos.ui.memory.reports.tlb_report import (
        build_tlb_navigation,
        build_visual_tlb_comparison,
        build_visual_tlb_report,
    )
    from esinos.ui.memory.step_explorer import (
        run_step_explorer as _explore_last_result,
    )

    # Share the interactive console between navigation,
    # simulation reports, and step exploration.
    console = get_interactive_console(input_fn, output_fn)

    # Only individual simulations provide an explorable result.
    last_result: TLBSimulationResult | None = None

    def width() -> int:
        """Return the current width capped at 112 columns."""
        return min(console.width, 112)

    def display(renderable: RenderableType) -> None:
        """Display a visual component with surrounding spacing."""
        console.print()
        console.print(renderable, width=width())
        console.print()

    try:
        output_fn("")
        output_fn("ESINOS | TLB LABORATORY")

        (
            page_count,
            frame_count,
            page_size,
            addresses,
            ram_strategy,
            tlb_capacity,
        ) = read_tlb_configuration(
            input_fn=input_fn,
            output_fn=output_fn,
        )

        while True:
            # ------------------------------------------------
            # Navigation and current configuration
            # ------------------------------------------------

            if console is not None:
                display(
                    build_tlb_navigation(
                        page_count,
                        frame_count,
                        page_size,
                        addresses,
                        ram_strategy,
                        tlb_capacity,
                        width=width(),
                    )
                )
            else:
                _show_menu(
                    page_count,
                    frame_count,
                    page_size,
                    addresses,
                    ram_strategy,
                    tlb_capacity,
                    output_fn,
                )

            # Step exploration is restricted to visual sessions.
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
            # Step-by-step exploration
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

            # Configuration changes invalidate previous traces.
            if choice in ("4", "5", "6"):
                last_result = None

            # Build the current shared simulation parameters.
            parameters = {
                "addresses": addresses,
                "page_count": page_count,
                "frame_count": frame_count,
                "page_size": page_size,
                "ram_strategy": ram_strategy,
                "tlb_capacity": tlb_capacity,
            }

            # ------------------------------------------------
            # Individual TLB simulation
            # ------------------------------------------------

            if choice in TLB_STRATEGIES:
                result = simulate_with_tlb(
                    **parameters,
                    tlb_strategy=TLB_STRATEGIES[choice],
                )

                # Retain the latest individual simulation for exploration.
                last_result = result

                if console is not None:
                    display(
                        build_visual_tlb_report(
                            result,
                            width=width(),
                        )
                    )
                else:
                    output_fn(render_tlb_report(result))

            # ------------------------------------------------
            # FIFO and LRU policy comparison
            # ------------------------------------------------

            elif choice == "3":
                # Both policies receive the same workload,
                # RAM strategy, and TLB capacity.
                fifo, lru = compare_tlb_policies(**parameters)

                if console is not None:
                    display(
                        build_visual_tlb_comparison(
                            fifo,
                            lru,
                            width=width(),
                        )
                    )
                else:
                    output_fn(render_tlb_comparison(fifo, lru))

            # ------------------------------------------------
            # RAM replacement policy configuration
            # ------------------------------------------------

            elif choice == "4":
                ram_strategy = _read_ram_strategy(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "success",
                    f"RAM strategy updated: {ram_strategy}",
                )

            # ------------------------------------------------
            # TLB capacity configuration
            # ------------------------------------------------

            elif choice == "5":
                tlb_capacity = _read_tlb_capacity(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "success",
                    f"TLB capacity updated: {tlb_capacity}",
                )

            # ------------------------------------------------
            # Complete memory configuration
            # ------------------------------------------------

            elif choice == "6":
                (
                    page_count,
                    frame_count,
                    page_size,
                    addresses,
                    ram_strategy,
                    tlb_capacity,
                ) = read_tlb_configuration(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "success",
                    "Configuration updated.",
                )

            # ------------------------------------------------
            # Exit and invalid options
            # ------------------------------------------------

            elif choice == "0":
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "info",
                    "Returning to main menu.",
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
