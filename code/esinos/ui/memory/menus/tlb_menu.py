
from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.tlb_report import (
    render_tlb_report,
    render_tlb_comparison,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


MAX_PAGES = 256
MAX_FRAMES = 256
MAX_PAGE_SIZE = 65536
MAX_ADDRESSES = 128
MAX_TLB_CAPACITY = 64


TLB_STRATEGIES = {
    "1": "FIFO",
    "2": "LRU",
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


def _read_ram_strategy(
    *,
    input_fn,
    output_fn,
):

    while True:

        output_fn("[1] RAM FIFO (default)")
        output_fn("[2] RAM LRU")

        choice = _esinos_prompt(input_fn, output_fn, 'memory',
            "RAM strategy: "
        ).strip()

        if choice in ("", "1"):

            return "FIFO"

        if choice == "2":

            return "LRU"

        _esinos_feedback(input_fn, output_fn, 'warning',
            "Invalid RAM strategy."
        )


def _read_tlb_capacity(
    *,
    input_fn,
    output_fn,
):

    return _read_integer(
        "TLB capacity: ",
        minimum=1,
        maximum=MAX_TLB_CAPACITY,
        input_fn=input_fn,
        output_fn=output_fn,
    )


def read_tlb_configuration(
    *,
    input_fn,
    output_fn,
):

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
        logical_memory_size=(
            page_count * page_size
        ),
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


# ==========================================
# INTERACTIVE MENU
# ==========================================

def run_tlb_menu(
    *,
    input_fn=input,
    output_fn=print,
):
    """Run the interactive TLB laboratory."""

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


    from esinos.ui.common.console import (
        get_interactive_console,
    )

    from esinos.ui.memory.reports.tlb_report import (
        build_visual_tlb_report,
        build_visual_tlb_comparison,
        build_tlb_navigation,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width():
        return min(console.width, 112)

    def display(renderable):
        console.print()
        console.print(renderable, width=width())
        console.print()


    try:

        output_fn("")
        output_fn(
            "ESINOS | TLB LABORATORY"
        )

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

            if console is not None:
                display(
                    build_tlb_navigation(
                        page_count, frame_count,
                        page_size, addresses,
                        ram_strategy, tlb_capacity,
                        width=width(),
                    )
                )
            else:
                output_fn("")
                output_fn("TLB MANAGEMENT MENU")
                output_fn("=" * 60)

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
                    f"RAM Strategy: {ram_strategy}"
                )

                output_fn(
                    f"TLB Capacity: {tlb_capacity}"
                )

                output_fn(
                    f"Total Accesses: {len(addresses)}"
                )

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

            if choice in ('4', '5', '6'):
                last_result = None


            # Common simulation configuration
            parameters = {
                "addresses": addresses,
                "page_count": page_count,
                "frame_count": frame_count,
                "page_size": page_size,
                "ram_strategy": ram_strategy,
                "tlb_capacity": tlb_capacity,
            }

            # ==================================
            # INDIVIDUAL TLB SIMULATION
            # ==================================

            if choice in TLB_STRATEGIES:

                result = simulate_with_tlb(
                    **parameters,
                    tlb_strategy=(
                        TLB_STRATEGIES[choice]
                    ),
                )
                last_result = result

                if console is not None:
                    display(build_visual_tlb_report(result, width=width()))
                else:
                    output_fn(
                        render_tlb_report(result)
                    )

            # ==================================
            # POLICY COMPARISON
            # ==================================

            elif choice == "3":

                fifo, lru = compare_tlb_policies(
                    **parameters
                )

                if console is not None:
                    display(build_visual_tlb_comparison(fifo, lru, width=width()))
                else:
                    output_fn(
                        render_tlb_comparison(
                            fifo,
                            lru,
                        )
                    )

            # ==================================
            # CHANGE RAM STRATEGY
            # ==================================

            elif choice == "4":

                ram_strategy = (
                    _read_ram_strategy(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                )

                _esinos_feedback(input_fn, output_fn, 'success',
                    f"RAM strategy updated: "
                    f"{ram_strategy}"
                )

            # ==================================
            # CHANGE TLB CAPACITY
            # ==================================

            elif choice == "5":

                tlb_capacity = (
                    _read_tlb_capacity(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                )

                _esinos_feedback(input_fn, output_fn, 'success',
                    f"TLB capacity updated: "
                    f"{tlb_capacity}"
                )

            # ==================================
            # CHANGE FULL CONFIGURATION
            # ==================================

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

                _esinos_feedback(input_fn, output_fn, 'success',
                    "Configuration updated."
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
                    "Invalid option. "
                    "Please try again."
                )

    except (EOFError, KeyboardInterrupt):

        _esinos_feedback(input_fn, output_fn, 'info',
            "\nReturning to main menu."
        )
