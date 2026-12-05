
from math import isfinite

from esinos.memory.performance.effective_access_time import calculate_eat

from esinos.memory.performance.eat_integration import evaluate_tlb_eat

from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.eat_report import (
    render_eat_report,
    render_eat_comparison,
)

from esinos.ui.memory.menus.tlb_menu import (
    read_tlb_configuration,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


DEFAULT_MEMORY_ACCESS_NS = 100.0
DEFAULT_TLB_LOOKUP_NS = 10.0
DEFAULT_PAGE_FAULT_PENALTY_NS = 1000.0

MAX_LATENCY_NS = 1e12


# ==========================================
# NUMERIC INPUT VALIDATION
# ==========================================

def _read_number(
    prompt,
    *,
    minimum,
    maximum,
    input_fn,
    output_fn,
    default=None,
):
    """Read a finite number within the allowed range."""

    while True:

        raw = _esinos_prompt(input_fn, output_fn, 'memory', prompt).strip()

        if raw == "" and default is not None:

            return default

        try:

            value = float(raw)

        except ValueError:

            _esinos_feedback(input_fn, output_fn, 'warning', "Enter a valid number.")
            continue

        if not isfinite(value):

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Enter a finite number."
            )

            continue

        if not minimum <= value <= maximum:

            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Enter a value between "
                f"{minimum:g} and {maximum:g}."
            )

            continue

        return value


# ==========================================
# LATENCY CONFIGURATION
# ==========================================

def _read_latencies(
    current,
    *,
    input_fn,
    output_fn,
):

    output_fn("")
    output_fn("LATENCY CONFIGURATION")
    _esinos_feedback(input_fn, output_fn, 'info', "All latency values are in nanoseconds.")

    memory_access = _read_number(
        f"Memory access time "
        f"[{current['memory_access_ns']:g}]: ",
        minimum=0.001,
        maximum=MAX_LATENCY_NS,
        default=current["memory_access_ns"],
        input_fn=input_fn,
        output_fn=output_fn,
    )

    tlb_lookup = _read_number(
        f"TLB lookup time "
        f"[{current['tlb_lookup_ns']:g}]: ",
        minimum=0,
        maximum=MAX_LATENCY_NS,
        default=current["tlb_lookup_ns"],
        input_fn=input_fn,
        output_fn=output_fn,
    )

    fault_penalty = _read_number(
        f"Page fault penalty "
        f"[{current['page_fault_penalty_ns']:g}]: ",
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


# ==========================================
# THEORETICAL PROBABILITIES
# ==========================================

def _read_probabilities(
    *,
    input_fn,
    output_fn,
):

    output_fn("")
    output_fn("ACCESS PROBABILITIES")
    _esinos_feedback(input_fn, output_fn, 'info', "Enter rates as percentages.")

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

            _esinos_feedback(input_fn, output_fn, 'warning',
                "TLB hit rate and page fault rate "
                "cannot exceed 100% together."
            )

            continue

        hit_rate = hit_percentage / 100

        # Protect the probability boundary from
        # floating-point conversion errors.
        fault_rate = min(
            fault_percentage / 100,
            1 - hit_rate,
        )

        return hit_rate, fault_rate


# ==========================================
# MEMORY CONFIGURATION
# ==========================================

def _read_memory_configuration(
    *,
    input_fn,
    output_fn,
):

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
    memory,
    latencies,
    output_fn,
):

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

        output_fn(
            "Memory configuration not set."
        )

        return

    output_fn(
        f"Logical Pages: {memory['page_count']}"
    )

    output_fn(
        f"Physical Frames: {memory['frame_count']}"
    )

    output_fn(
        f"Page Size: {memory['page_size']} B"
    )

    output_fn(
        f"RAM Strategy: {memory['ram_strategy']}"
    )

    output_fn(
        f"TLB Capacity: {memory['tlb_capacity']}"
    )

    output_fn(
        f"Total Accesses: "
        f"{len(memory['addresses'])}"
    )

    output_fn(
        "Logical Addresses: "
        + ", ".join(
            map(str, memory["addresses"])
        )
    )


# ==========================================
# INTERACTIVE EAT MENU
# ==========================================

def run_eat_menu(
    *,
    input_fn=input,
    output_fn=print,
):
    """Run the memory performance laboratory."""

    from esinos.ui.common.console import (
        get_interactive_console,
    )

    from esinos.ui.memory.reports.eat_report import (
        build_visual_eat_report,
        build_visual_eat_comparison,
        build_eat_navigation,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width():
        return min(console.width, 112)

    def display(renderable):
        console.print()
        console.print(renderable, width=width())
        console.print()


    latencies = {
        "memory_access_ns": DEFAULT_MEMORY_ACCESS_NS,
        "tlb_lookup_ns": DEFAULT_TLB_LOOKUP_NS,
        "page_fault_penalty_ns": (
            DEFAULT_PAGE_FAULT_PENALTY_NS
        ),
    }

    memory = None

    try:

        output_fn("")
        if console is None:
            output_fn(
                "ESINOS | MEMORY PERFORMANCE LABORATORY"
            )

        while True:

            if console is not None:
                display(
                    build_eat_navigation(memory, latencies, width=width())
                )
            else:
                output_fn("")
                output_fn("EAT PERFORMANCE MENU")
                output_fn("=" * 60)

                _show_configuration(
                    memory,
                    latencies,
                    output_fn,
                )

                output_fn("")
                output_fn("[1] Theoretical EAT Calculator")
                output_fn("[2] FIFO TLB Performance")
                output_fn("[3] LRU TLB Performance")
                output_fn("[4] Compare Memory Performance")
                output_fn("[5] Change Latency Configuration")
                output_fn("[6] Change Memory Configuration")
                output_fn("[0] Back to Main Menu")

            choice = _esinos_prompt(input_fn, output_fn, 'memory',
                "Select an option: "
            ).strip()

            # ==================================
            # THEORETICAL EAT
            # ==================================

            if choice == "1":

                hit_rate, fault_rate = (
                    _read_probabilities(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                )

                result = calculate_eat(
                    tlb_hit_rate=hit_rate,
                    page_fault_rate=fault_rate,
                    **latencies,
                )

                if console is not None:
                    display(build_visual_eat_report(result, width=width()))
                else:
                    output_fn(
                        render_eat_report(result)
                    )

            # ==================================
            # SIMULATION-BASED PERFORMANCE
            # ==================================

            elif choice in ("2", "3", "4"):

                if memory is None:

                    memory = _read_memory_configuration(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )

                if choice in ("2", "3"):

                    strategy = (
                        "FIFO"
                        if choice == "2"
                        else "LRU"
                    )

                    simulation = simulate_with_tlb(
                        **memory,
                        tlb_strategy=strategy,
                    )

                    result = evaluate_tlb_eat(
                        simulation,
                        **latencies,
                    )

                    if console is not None:
                        display(build_visual_eat_report(result, width=width(), simulation=simulation))
                    else:
                        output_fn(
                            f"TLB Strategy: {strategy}"
                        )

                        output_fn(
                            f"Total Accesses: "
                            f"{simulation.total_accesses}"
                        )

                        output_fn(
                            f"TLB Hits: "
                            f"{simulation.tlb_hits}"
                        )

                        output_fn(
                            f"Page Faults: "
                            f"{simulation.memory.page_faults}"
                        )

                        output_fn(
                            render_eat_report(result)
                        )

                else:

                    fifo, lru = compare_tlb_policies(
                        **memory
                    )

                    if console is not None:
                        display(build_visual_eat_comparison(fifo, lru, width=width(), **latencies))
                    else:
                        output_fn(
                            render_eat_comparison(
                                fifo,
                                lru,
                                **latencies,
                            )
                        )

            # ==================================
            # CHANGE LATENCY CONFIGURATION
            # ==================================

            elif choice == "5":

                latencies = _read_latencies(
                    latencies,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(input_fn, output_fn, 'success',
                    "Latency configuration updated."
                )

            # ==================================
            # CHANGE MEMORY CONFIGURATION
            # ==================================

            elif choice == "6":

                memory = _read_memory_configuration(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                _esinos_feedback(input_fn, output_fn, 'success',
                    "Memory configuration updated."
                )

            # ==================================
            # EXIT AND INVALID OPTIONS
            # ==================================

            elif choice == "0":

                _esinos_feedback(input_fn, output_fn, 'info',
                    "Returning to main menu."
                )

                return

            else:

                _esinos_feedback(input_fn, output_fn, 'warning',
                    "Invalid option. Please try again."
                )

    except (EOFError, KeyboardInterrupt):

        _esinos_feedback(input_fn, output_fn, 'info',
            "\nReturning to main menu."
        )
