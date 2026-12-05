
from esinos.memory.virtual.virtual_memory_simulation import simulate_virtual_memory

from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


MAX_PAGES = 256
MAX_FRAMES = 256
MAX_PAGE_SIZE = 65536
MAX_ADDRESSES = 128


STRATEGIES = {
    "1": "FIFO",
    "2": "LRU",
    "3": "OPT",
}


# ==========================================
# INPUT VALIDATION
# ==========================================

def _read_integer(
    prompt,
    *,
    minimum,
    maximum,
    input_fn,
    output_fn,
):

    while True:

        raw = _esinos_prompt(input_fn, output_fn, 'memory', prompt).strip()

        try:
            value = int(raw)

        except ValueError:

            _esinos_feedback(input_fn, output_fn, 'warning', "Enter a valid integer.")
            continue

        if not minimum <= value <= maximum:

            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Enter a value between "
                f"{minimum} and {maximum}."
            )

            continue

        return value


def _read_addresses(
    *,
    logical_memory_size,
    input_fn,
    output_fn,
):
    """Read and validate logical addresses."""

    maximum = logical_memory_size - 1

    while True:

        raw = _esinos_prompt(input_fn, output_fn, 'memory',
            "Logical addresses (spaces or commas): "
        ).strip()

        tokens = raw.replace(",", " ").split()

        if not tokens:

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Enter at least one logical address."
            )

            continue

        if len(tokens) > MAX_ADDRESSES:

            output_fn(
                f"Maximum {MAX_ADDRESSES} addresses."
            )

            continue

        try:

            addresses = tuple(
                int(token)
                for token in tokens
            )

        except ValueError:

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Logical addresses must be integers."
            )

            continue

        if any(
            address < 0 or address > maximum
            for address in addresses
        ):

            _esinos_feedback(input_fn, output_fn, 'warning',
                f"Logical addresses must be "
                f"between 0 and {maximum}."
            )

            continue

        return addresses


def _read_configuration(
    *,
    input_fn,
    output_fn,
):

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
        logical_memory_size=(
            page_count * page_size
        ),
        input_fn=input_fn,
        output_fn=output_fn,
    )

    return (
        page_count,
        frame_count,
        page_size,
        addresses,
    )


# ==========================================
# COMPARISON REPORT
# ==========================================

def _render_comparison(results):
    """Compare simulations of the same workload."""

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

    best = " / ".join(
        result.strategy
        for result in results
        if result.page_faults == minimum_faults
    )

    lines.extend([
        "",
        f"Best strategy: {best}",
        f"Minimum page faults: {minimum_faults}",
        "",
        "OPT uses future knowledge of the workload.",
        "All simulations start with empty memory.",
    ])

    return "\n".join(lines)


# ==========================================
# INTERACTIVE MENU
# ==========================================

def run_virtual_memory_menu(
    *,
    input_fn=input,
    output_fn=print,
):
    """Run the virtual memory laboratory."""

    from esinos.ui.common.console import (
        get_interactive_console as _explorer_console_factory,
    )

    from esinos.ui.memory.step_explorer import (
        run_step_explorer as _explore_last_result,
    )

    from esinos.ui.common.feedback import build_feedback

    explorer_console = _explorer_console_factory(
        input_fn,
        output_fn,
    )

    last_result = None


    from rich.text import Text

    from esinos.ui.common.console import (
        get_interactive_console,
    )

    from esinos.ui.common.messages import status_message

    from esinos.ui.memory.reports.virtual_memory_report import (
        build_visual_virtual_memory,
        build_visual_vm_comparison,
        build_vm_navigation,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width():
        return min(console.width, 112)

    def display(renderable):
        console.print()
        console.print(renderable, width=width())
        console.print()

    def config_output(message):
        if console is None:
            output_fn(message)
        elif not message:
            console.print()
        elif message == "VIRTUAL MEMORY CONFIGURATION":
            console.print(
                Text("Virtual Memory Configuration", style="memory"),
                width=width(),
            )
        else:
            console.print(
                status_message(message, level="warning"),
                width=width(),
            )

    config_output._esinos_prompt_output = output_fn


    try:

        if console is None:
            output_fn("")
            output_fn(
                "ESINOS | VIRTUAL MEMORY LABORATORY"
            )
        else:
            console.print()
            console.print(
                Text("ESINOS / Memory Management / Virtual Memory",
                     style="memory"),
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

            if console is not None:
                display(
                    build_vm_navigation(
                        page_count, frame_count,
                        page_size, addresses,
                        width=width(),
                    )
                )
            else:
                output_fn("")
                output_fn("VIRTUAL MEMORY MENU")
                output_fn("=" * 50)

                output_fn(
                    f"Logical Pages: {page_count}"
                )

                output_fn(
                    f"Physical Frames: {frame_count}"
                )

                output_fn(
                    f"Page Size: {page_size} B"
                )

                output_fn(
                    f"Virtual Memory: "
                    f"{page_count * page_size} B"
                )

                output_fn(
                    f"Physical Memory: "
                    f"{frame_count * page_size} B"
                )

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


            if explorer_console is not None:
                if last_result is not None:
                    explorer_console.print(
                        "[S] Explore Last Simulation",
                        style="memory", markup=False,
                    )
                else:
                    explorer_console.print(
                        "Run an individual simulation to unlock step exploration.",
                        style="muted", markup=False,
                    )
            choice = _esinos_prompt(input_fn, output_fn, 'memory',
                "Select an option: "
            ).strip()

            if explorer_console is not None and choice.lower() == "s":
                if last_result is None:
                    explorer_console.print(
                        build_feedback(
                            "Run an individual simulation first.",
                            level="warning",
                        )
                    )
                else:
                    _explore_last_result(
                        last_result,
                        console=explorer_console,
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                continue

            if choice in ('5',):
                last_result = None


            # ==================================
            # INDIVIDUAL SIMULATION
            # ==================================

            if choice in STRATEGIES:

                result = simulate_virtual_memory(
                    addresses=addresses,
                    page_count=page_count,
                    frame_count=frame_count,
                    page_size=page_size,
                    strategy=STRATEGIES[choice],
                )
                last_result = result

                if console is not None:
                    display(build_visual_virtual_memory(result, width=width()))
                else:
                    output_fn(
                        render_virtual_memory_report(
                            result
                        )
                    )

            # ==================================
            # STRATEGY COMPARISON
            # ==================================

            elif choice == "4":

                results = tuple(
                    simulate_virtual_memory(
                        addresses=addresses,
                        page_count=page_count,
                        frame_count=frame_count,
                        page_size=page_size,
                        strategy=strategy,
                    )
                    for strategy in (
                        "FIFO", "LRU", "OPT"
                    )
                )

                if console is not None:
                    display(build_visual_vm_comparison(results, width=width()))
                else:
                    output_fn(
                        _render_comparison(results)
                    )

            # ==================================
            # CHANGE CONFIGURATION
            # ==================================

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
                    _esinos_feedback(input_fn, output_fn, 'success', "Configuration updated.")
                else:
                    console.print(
                        status_message("Configuration updated.", level="success"),
                        width=width(),
                    )

            # ==================================
            # EXIT AND INVALID OPTIONS
            # ==================================

            elif choice == "0":

                if console is None:
                    _esinos_feedback(input_fn, output_fn, 'info', "Returning to main menu.")
                else:
                    console.print(
                        status_message("Returning to main menu.", level="info"),
                        width=width(),
                    )

                return

            else:

                _esinos_feedback(input_fn, output_fn, 'warning',
                    "Invalid option. "
                    "Please try again."
                )

    except (EOFError, KeyboardInterrupt):

        _esinos_feedback(input_fn, output_fn, 'info',
            "\nReturning to main menu."
        )
