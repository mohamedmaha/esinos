
from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_result import PageReplacementResult

from esinos.memory.replacement.replacement_comparison import compare_replacement
from esinos.memory.replacement.replacement_comparison import compare_frame_capacities

from esinos.ui.memory.reports.replacement_report import (
    render_replacement_comparison,
    render_capacity_comparison,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


MAX_REFERENCES = 128
MAX_FRAMES = 64


SIMULATORS = {
    "1": simulate_fifo,
    "2": simulate_lru,
    "3": simulate_optimal,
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


def _read_references(
    *,
    input_fn,
    output_fn,
):
    """Read non-negative page reference numbers."""

    while True:

        raw = _esinos_prompt(input_fn, output_fn, 'memory',
            "Page references (spaces or commas): "
        ).strip()

        tokens = raw.replace(",", " ").split()

        if not tokens:

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Enter at least one page reference."
            )

            continue

        if len(tokens) > MAX_REFERENCES:

            output_fn(
                f"Maximum {MAX_REFERENCES} references."
            )

            continue

        try:

            references = tuple(
                int(token)
                for token in tokens
            )

        except ValueError:

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Page references must be integers."
            )

            continue

        if any(
            page < 0
            for page in references
        ):

            _esinos_feedback(input_fn, output_fn, 'warning',
                "Page references cannot be negative."
            )

            continue

        return references


def _read_configuration(
    *,
    input_fn,
    output_fn,
):

    output_fn("")
    output_fn("SIMULATION CONFIGURATION")

    references = _read_references(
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

    return references, frame_count


# ==========================================
# INDIVIDUAL SIMULATION REPORT
# ==========================================

def render_individual_replacement(
    result: PageReplacementResult,
) -> str:

    if not isinstance(
        result, PageReplacementResult
    ):

        raise TypeError(
            "result must be a PageReplacementResult"
        )

    lines = [
        "ESINOS | PAGE REPLACEMENT REPORT",
        "=" * 72,
        f"Algorithm: {result.algorithm}",
        f"Physical Frames: {result.frame_count}",
        "",
        "PAGE REPLACEMENT TIMELINE",
    ]

    lines.append(
        f"{'Step':>4} | "
        f"{'Page':>6} | "
        f"{'Frame':>6} | "
        f"{'Status':>6} | "
        f"{'Victim':>6} | Frames"
    )

    lines.append("-" * 72)

    for step in result.steps:

        status = (
            "HIT" if step.hit else "FAULT"
        )

        victim = (
            "-"
            if step.evicted_page is None
            else str(step.evicted_page)
        )

        frames = ", ".join(
            "-"
            if page is None
            else str(page)
            for page in step.frames
        )

        lines.append(
            f"{step.step_number:>4} | "
            f"{step.page:>6} | "
            f"{step.frame_number:>6} | "
            f"{status:>6} | "
            f"{victim:>6} | "
            f"[{frames}]"
        )

    final_frames = ", ".join(
        "-"
        if page is None
        else str(page)
        for page in result.final_frames
    )

    lines.extend([
        "",
        "SIMULATION STATISTICS",
        f"Total References: {result.total_references}",
        f"Page Hits: {result.page_hits}",
        f"Page Faults: {result.page_faults}",
        f"Replacements: {result.replacements}",
        f"Hit Rate: {result.hit_rate:.2f}%",
        f"Fault Rate: {result.fault_rate:.2f}%",
        f"Final Frames: [{final_frames}]",
    ])

    return "\n".join(lines)


# ==========================================
# INTERACTIVE MENU
# ==========================================

def run_replacement_menu(
    *,
    input_fn=input,
    output_fn=print,
):
    """Run the page replacement laboratory."""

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

    from esinos.ui.memory.reports.replacement_report import (
        build_visual_replacement,
        build_visual_comparison,
        build_visual_capacity,
        build_replacement_navigation,
    )

    console = get_interactive_console(input_fn, output_fn)

    def width():
        return min(console.width, 112)

    def display(renderable):
        console.print()
        console.print(renderable, width=width())
        console.print()

    def notify(message, level="info"):
        if console is None:
            output_fn(message)
        else:
            console.print(
                status_message(message, level=level),
                width=width(),
            )

    try:

        if console is None:

            output_fn("")
            output_fn(
                "ESINOS | PAGE REPLACEMENT LABORATORY"
            )

        else:

            console.print()
            console.print(
                Text(
                    "Page Replacement Configuration",
                    style="memory",
                )
            )
            console.print(
                Text(
                    "Define the reference string and frame capacity.",
                    style="muted",
                )
            )

        references, frame_count = (
            _read_configuration(
                input_fn=input_fn,
                output_fn=output_fn,
            )
        )

        while True:

            if console is not None:

                display(
                    build_replacement_navigation(
                        references,
                        frame_count,
                        width=width(),
                    )
                )

            else:
                output_fn("")
                output_fn("PAGE REPLACEMENT MENU")
                output_fn("=" * 50)

                output_fn(
                    "References: "
                    + ", ".join(
                        map(str, references)
                    )
                )

                output_fn(
                    f"Physical Frames: {frame_count}"
                )

                output_fn("")
                output_fn("[1] FIFO Simulation")
                output_fn("[2] LRU Simulation")
                output_fn("[3] Optimal Simulation")
                output_fn("[4] Compare All Algorithms")
                output_fn("[5] Frame Capacity Analysis")
                output_fn("[6] Change Configuration")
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

            if choice in ('6',):
                last_result = None


            # ==================================
            # INDIVIDUAL SIMULATION
            # ==================================

            if choice in SIMULATORS:

                simulator = SIMULATORS[choice]

                result = simulator(
                    references,
                    frame_count,
                )
                last_result = result

                if console is not None:

                    display(
                        build_visual_replacement(
                            result,
                            width=width(),
                        )
                    )

                else:

                    output_fn(
                        render_individual_replacement(result)
                    )

            # ==================================
            # ALGORITHM COMPARISON
            # ==================================

            elif choice == "4":

                comparison = compare_replacement(
                    references,
                    frame_count,
                )

                if console is not None:

                    display(
                        build_visual_comparison(
                            comparison,
                            width=width(),
                        )
                    )

                else:

                    output_fn(
                        render_replacement_comparison(comparison)
                    )

            # ==================================
            # FRAME CAPACITY ANALYSIS
            # ==================================

            elif choice == "5":

                minimum = _read_integer(
                    "Minimum frames: ",
                    minimum=1,
                    maximum=MAX_FRAMES,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                maximum = _read_integer(
                    "Maximum frames: ",
                    minimum=minimum,
                    maximum=MAX_FRAMES,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                comparisons = compare_frame_capacities(
                    references,
                    minimum,
                    maximum,
                )

                if console is not None:

                    display(
                        build_visual_capacity(
                            comparisons,
                            width=width(),
                        )
                    )

                else:

                    output_fn(
                        render_capacity_comparison(comparisons)
                    )

            # ==================================
            # CHANGE CONFIGURATION
            # ==================================

            elif choice == "6":

                references, frame_count = (
                    _read_configuration(
                        input_fn=input_fn,
                        output_fn=output_fn,
                    )
                )

                notify(
                    "Configuration updated.",
                    "success",
                )

            # ==================================
            # EXIT AND INVALID OPTIONS
            # ==================================

            elif choice == "0":

                notify("Returning to main menu.")

                return

            else:

                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):

        _esinos_feedback(input_fn, output_fn, 'info',
            "\nReturning to main menu."
        )
