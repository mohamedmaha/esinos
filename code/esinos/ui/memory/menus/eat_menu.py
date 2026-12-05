
"""Interactive Effective Access Time laboratory for ESINOS.

This module provides an interface for theoretical memory access
calculations and simulation-based TLB performance analysis.

Users can configure memory access latencies, define access
probabilities, evaluate FIFO and LRU TLB policies, and compare
their performance on the same memory workload.

All mathematical calculations remain delegated to the memory
performance engine. Both Rich and plain-text interfaces are supported.
"""

from collections.abc import Callable, Sequence
from math import isfinite
from typing import TypedDict

from rich.console import RenderableType

from esinos.memory.performance.eat_integration import evaluate_tlb_eat
from esinos.memory.performance.effective_access_time import calculate_eat
from esinos.memory.tlb.tlb_simulation import (
    compare_tlb_policies,
    simulate_with_tlb,
)
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.memory.menus.tlb_menu import read_tlb_configuration
from esinos.ui.memory.reports.eat_report import (
    render_eat_comparison,
    render_eat_report,
)


# ============================================================
# LABORATORY CONFIGURATION
# ============================================================


DEFAULT_MEMORY_ACCESS_NS = 100.0
DEFAULT_TLB_LOOKUP_NS = 10.0
DEFAULT_PAGE_FAULT_PENALTY_NS = 1000.0

MAX_LATENCY_NS = 1e12

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]


class LatencyConfiguration(TypedDict):
    """Latency parameters expressed in nanoseconds."""

    memory_access_ns: float
    tlb_lookup_ns: float
    page_fault_penalty_ns: float


class MemoryConfiguration(TypedDict):
    """Memory workload and TLB simulation parameters."""

    page_count: int
    frame_count: int
    page_size: int
    addresses: Sequence[int]
    ram_strategy: str
    tlb_capacity: int


# ============================================================
# NUMERIC INPUT VALIDATION
# ============================================================


def _read_number(
    prompt: str,
    *,
    minimum: float,
    maximum: float,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    default: float | None = None,
) -> float:
    """Read a finite number within an inclusive range.

    An empty input selects the provided default value.
    Invalid numeric values are rejected without leaving
    the current configuration workflow.
    """
    while True:
        raw = _esinos_prompt(
            input_fn, output_fn, "memory", prompt
        ).strip()

        if raw == "" and default is not None:
            return default

        try:
            value = float(raw)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter a valid number.",
            )
            continue

        # Reject NaN and positive or negative infinity.
        if not isfinite(value):
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter a finite number.",
            )
            continue

        if not minimum <= value <= maximum:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                f"Enter a value between {minimum:g} and {maximum:g}.",
            )
            continue

        return value


# ============================================================
# LATENCY CONFIGURATION
# ============================================================


def _read_latencies(
    current: LatencyConfiguration,
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> LatencyConfiguration:
    """Read memory, TLB, and page fault latency parameters.

    Existing values are presented as defaults. Memory access
    time must be strictly positive, while TLB lookup time
    and page fault penalties may be zero.
    """
    output_fn("")
    output_fn("LATENCY CONFIGURATION")

    _esinos_feedback(
        input_fn,
        output_fn,
        "info",
        "All latency values are in nanoseconds.",
    )

    memory_access = _read_number(
        f"Memory access time [{current['memory_access_ns']:g}]: ",
        minimum=0.001,
        maximum=MAX_LATENCY_NS,
        default=current["memory_access_ns"],
        input_fn=input_fn,
        output_fn=output_fn,
    )

    tlb_lookup = _read_number(
        f"TLB lookup time [{current['tlb_lookup_ns']:g}]: ",
        minimum=0,
        maximum=MAX_LATENCY_NS,
        default=current["tlb_lookup_ns"],
        input_fn=input_fn,
        output_fn=output_fn,
    )

    fault_penalty = _read_number(
        f"Page fault penalty [{current['page_fault_penalty_ns']:g}]: ",
        minimum=0,
        maximum=MAX_LATENCY_NS,
        default=current["page_fault_penalty_ns"],
        input_fn=input_fn,
        output_fn=output_fn,
    )

    return {
        "memory_access_ns": memory_access,
        "tlb_lookup_ns": tlb_lookup,
        "page_fault_penalty_ns": fault_penalty,
    }


# ============================================================
# THEORETICAL ACCESS PROBABILITIES
# ============================================================


def _read_probabilities(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> tuple[float, float]:
    """Read TLB hit and page fault probabilities.

    Users enter percentages between 0 and 100. The returned
    values are normalized probabilities between 0 and 1.

    A page fault cannot occur on a TLB hit, so the combined
    probability must not exceed one.
    """
    output_fn("")
    output_fn("ACCESS PROBABILITIES")

    _esinos_feedback(
        input_fn,
        output_fn,
        "info",
        "Enter rates as percentages.",
    )

    while True:
        hit_percentage = _read_number(
            "TLB hit rate (%): ",
            minimum=0,
            maximum=100,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        fault_percentage = _read_number(
            "Page fault rate (%): ",
            minimum=0,
            maximum=100,
            input_fn=input_fn,
            output_fn=output_fn,
        )

        if hit_percentage + fault_percentage > 100:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "TLB hit rate and page fault rate "
                "cannot exceed 100% together.",
            )
            continue

        hit_rate = hit_percentage / 100

        # Prevent floating-point rounding from exceeding
        # the valid combined probability boundary.
        fault_rate = min(
            fault_percentage / 100,
            1 - hit_rate,
        )

        return hit_rate, fault_rate


# ============================================================
# MEMORY WORKLOAD CONFIGURATION
# ============================================================


def _read_memory_configuration(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> MemoryConfiguration:
    """Read a workload using the shared TLB configuration helper.

    Reusing the TLB menu's configuration logic keeps memory
    parameters consistent across both laboratories.
    """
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

    return {
        "page_count": page_count,
        "frame_count": frame_count,
        "page_size": page_size,
        "addresses": addresses,
        "ram_strategy": ram_strategy,
        "tlb_capacity": tlb_capacity,
    }


def _show_configuration(
    memory: MemoryConfiguration | None,
    latencies: LatencyConfiguration,
    output_fn: OutputCallback,
) -> None:
    """Display the current latency and memory configuration."""
    output_fn("")
    output_fn("CURRENT LATENCY CONFIGURATION")

    output_fn(
        f"Memory Access Time: "
        f"{latencies['memory_access_ns']:.2f} ns"
    )

    output_fn(
        f"TLB Lookup Time: "
        f"{latencies['tlb_lookup_ns']:.2f} ns"
    )

    output_fn(
        f"Page Fault Penalty: "
        f"{latencies['page_fault_penalty_ns']:.2f} ns"
    )

    output_fn("")
    output_fn("CURRENT MEMORY CONFIGURATION")

    if memory is None:
        output_fn("Memory configuration not set.")
        return

    output_fn(f"Logical Pages: {memory['page_count']}")
    output_fn(f"Physical Frames: {memory['frame_count']}")
    output_fn(f"Page Size: {memory['page_size']} B")
    output_fn(f"RAM Strategy: {memory['ram_strategy']}")
    output_fn(f"TLB Capacity: {memory['tlb_capacity']}")
    output_fn(f"Total Accesses: {len(memory['addresses'])}")

    output_fn(
        "Logical Addresses: "
        + ", ".join(map(str, memory["addresses"]))
    )


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(
    memory: MemoryConfiguration | None,
    latencies: LatencyConfiguration,
    output_fn: OutputCallback,
) -> None:
    """Display the plain-text EAT laboratory menu."""
    output_fn("")
    output_fn("EAT PERFORMANCE MENU")
    output_fn("=" * 60)

    _show_configuration(memory, latencies, output_fn)

    output_fn("")
    output_fn("[1] Theoretical EAT Calculator")
    output_fn("[2] FIFO TLB Performance")
    output_fn("[3] LRU TLB Performance")
    output_fn("[4] Compare Memory Performance")
    output_fn("[5] Change Latency Configuration")
    output_fn("[6] Change Memory Configuration")
    output_fn("[0] Back to Main Menu")


# ============================================================
# INTERACTIVE EAT LABORATORY
# ============================================================


def run_eat_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive memory performance laboratory.

    Latency configuration is initialized with default values.
    Memory configuration is requested only when a simulation
    requires it and is retained for subsequent operations.

    Rich rendering is enabled for supported interactive terminals.
    Custom callbacks retain the original plain-text interface.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.memory.reports.eat_report import (
        build_eat_navigation,
        build_visual_eat_comparison,
        build_visual_eat_report,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width() -> int:
        """Return the current visual layout width."""
        return min(console.width, 112)

    def display(renderable: RenderableType) -> None:
        """Display a Rich component with surrounding spacing."""
        console.print()
        console.print(renderable, width=width())
        console.print()

    latencies: LatencyConfiguration = {
        "memory_access_ns": DEFAULT_MEMORY_ACCESS_NS,
        "tlb_lookup_ns": DEFAULT_TLB_LOOKUP_NS,
        "page_fault_penalty_ns": DEFAULT_PAGE_FAULT_PENALTY_NS,
    }

    memory: MemoryConfiguration | None = None

    try:
        output_fn("")

        if console is None:
            output_fn("ESINOS | MEMORY PERFORMANCE LABORATORY")

        while True:
            # Select the appropriate presentation mode.
            if console is not None:
                display(
                    build_eat_navigation(
                        memory,
                        latencies,
                        width=width(),
                    )
                )
            else:
                _show_menu(memory, latencies, output_fn)

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "memory",
                "Select an option: ",
            ).strip()

            # Theoretical EAT calculation using user-defined rates.
            if choice == "1":
                hit_rate, fault_rate = _read_probabilities(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                result = calculate_eat(
                    tlb_hit_rate=hit_rate,
                    page_fault_rate=fault_rate,
                    **latencies,
                )

                if console is not None:
                    display(
                        build_visual_eat_report(
                            result,
                            width=width(),
                        )
                    )
                else:
                    output_fn(render_eat_report(result))

            # Simulation-based performance analysis.
            elif choice in ("2", "3", "4"):
                if memory is None:
                    memory = _read_memory_configuration(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )

                if choice in ("2", "3"):
                    strategy = "FIFO" if choice == "2" else "LRU"

                    simulation = simulate_with_tlb(
                        **memory,
                        tlb_strategy=strategy,
                    )

                    # Derive access probabilities from observed
                    # simulation statistics instead of manual input.
                    result = evaluate_tlb_eat(
                        simulation,
                        **latencies,
                    )

                    if console is not None:
                        display(
                            build_visual_eat_report(
                                result,
                                width=width(),
                                simulation=simulation,
                            )
                        )
                    else:
                        output_fn(f"TLB Strategy: {strategy}")
                        output_fn(
                            f"Total Accesses: {simulation.total_accesses}"
                        )
                        output_fn(f"TLB Hits: {simulation.tlb_hits}")
                        output_fn(
                            f"Page Faults: {simulation.memory.page_faults}"
                        )
                        output_fn(render_eat_report(result))

                else:
                    # Compare both TLB policies using identical
                    # memory workloads and latency parameters.
                    fifo, lru = compare_tlb_policies(**memory)

                    if console is not None:
                        display(
                            build_visual_eat_comparison(
                                fifo,
                                lru,
                                width=width(),
                                **latencies,
                            )
                        )
                    else:
                        output_fn(
                            render_eat_comparison(
                                fifo,
                                lru,
                                **latencies,
                            )
                        )

            # Update latency parameters for subsequent calculations.
            elif choice == "5":
                latencies = _read_latencies(
                    latencies,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "success",
                    "Latency configuration updated.",
                )

            # Replace the current simulation workload.
            elif choice == "6":
                memory = _read_memory_configuration(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "success",
                    "Memory configuration updated.",
                )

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
