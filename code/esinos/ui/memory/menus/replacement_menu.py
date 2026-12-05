
"""Interactive page replacement laboratory for ESINOS.

This module provides configuration, simulation, comparison,
and step-by-step exploration of page replacement algorithms.

Supported algorithms:

    - FIFO: First In, First Out.
    - LRU: Least Recently Used.
    - OPT: Optimal page replacement.

Frame capacity analysis allows users to evaluate the impact
of physical memory capacity on page replacement performance.

Both Rich-based and plain-text interfaces are supported.
All replacement decisions remain delegated to the memory engine.
"""

from collections.abc import Callable

from rich.console import RenderableType
from rich.text import Text

from esinos.memory.replacement.fifo import simulate_fifo
from esinos.memory.replacement.lru import simulate_lru
from esinos.memory.replacement.optimal import simulate_optimal
from esinos.memory.replacement.replacement_comparison import (
    compare_frame_capacities,
    compare_replacement,
)
from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
)
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.memory.reports.replacement_report import (
    render_capacity_comparison,
    render_replacement_comparison,
)


# ============================================================
# SIMULATION CONFIGURATION
# ============================================================


MAX_REFERENCES = 128
MAX_FRAMES = 64

SIMULATORS = {
    "1": simulate_fifo,
    "2": simulate_lru,
    "3": simulate_optimal,
}

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]

ReplacementConfiguration = tuple[tuple[int, ...], int]


# ============================================================
# INPUT VALIDATION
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


def _read_references(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> tuple[int, ...]:
    """Read a non-empty sequence of non-negative page references.

    References may be separated by spaces or commas.

    Repeated page numbers and their original order are preserved
    because they directly influence replacement decisions.
    """
    while True:
        raw = _esinos_prompt(
            input_fn,
            output_fn,
            "memory",
            "Page references (spaces or commas): ",
        ).strip()

        tokens = raw.replace(",", " ").split()

        if not tokens:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Enter at least one page reference.",
            )
            continue

        # Bound the workload size to keep simulations manageable.
        if len(tokens) > MAX_REFERENCES:
            output_fn(f"Maximum {MAX_REFERENCES} references.")
            continue

        try:
            references = tuple(int(token) for token in tokens)

        except ValueError:
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Page references must be integers.",
            )
            continue

        if any(page < 0 for page in references):
            _esinos_feedback(
                input_fn,
                output_fn,
                "warning",
                "Page references cannot be negative.",
            )
            continue

        return references


def _read_configuration(
    *,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> ReplacementConfiguration:
    """Read the page reference sequence and physical frame count."""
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


# ============================================================
# INDIVIDUAL SIMULATION REPORT
# ============================================================


def _format_frames(frames: tuple[int | None, ...]) -> str:
    """Format frame contents using a dash for unoccupied frames."""
    return ", ".join(
        "-" if page is None else str(page)
        for page in frames
    )


def render_individual_replacement(
    result: PageReplacementResult,
) -> str:
    """Render a complete page replacement simulation as plain text.

    The report includes every memory access, the selected frame,
    hit or fault status, evicted pages, and frame contents.

    Aggregate statistics and the final physical memory state
    are displayed after the execution timeline.

    Raises:
        TypeError: If result is not a PageReplacementResult.
    """
    if not isinstance(result, PageReplacementResult):
        raise TypeError("result must be a PageReplacementResult")

    lines = [
        "ESINOS | PAGE REPLACEMENT REPORT",
        "=" * 72,
        f"Algorithm: {result.algorithm}",
        f"Physical Frames: {result.frame_count}",
        "",
        "PAGE REPLACEMENT TIMELINE",
        f"{'Step':>4} | "
        f"{'Page':>6} | "
        f"{'Frame':>6} | "
        f"{'Status':>6} | "
        f"{'Victim':>6} | Frames",
        "-" * 72,
    ]

    # Render the immutable memory snapshot recorded at each access.
    for step in result.steps:
        status = "HIT" if step.hit else "FAULT"

        victim = (
            "-" if step.evicted_page is None
            else str(step.evicted_page)
        )

        frames = _format_frames(step.frames)

        lines.append(
            f"{step.step_number:>4} | "
            f"{step.page:>6} | "
            f"{step.frame_number:>6} | "
            f"{status:>6} | "
            f"{victim:>6} | "
            f"[{frames}]"
        )

    final_frames = _format_frames(result.final_frames)

    # Statistics are obtained directly from the simulation result.
    lines.extend(
        [
            "",
            "SIMULATION STATISTICS",
            f"Total References: {result.total_references}",
            f"Page Hits: {result.page_hits}",
            f"Page Faults: {result.page_faults}",
            f"Replacements: {result.replacements}",
            f"Hit Rate: {result.hit_rate:.2f}%",
            f"Fault Rate: {result.fault_rate:.2f}%",
            f"Final Frames: [{final_frames}]",
        ]
    )

    return "\n".join(lines)


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(
    references: tuple[int, ...],
    frame_count: int,
    output_fn: OutputCallback,
) -> None:
    """Display the current configuration and available operations."""
    output_fn("")
    output_fn("PAGE REPLACEMENT MENU")
    output_fn("=" * 50)

    output_fn(
        "References: " + ", ".join(map(str, references))
    )

    output_fn(f"Physical Frames: {frame_count}")

    output_fn("")
    output_fn("[1] FIFO Simulation")
    output_fn("[2] LRU Simulation")
    output_fn("[3] Optimal Simulation")
    output_fn("[4] Compare All Algorithms")
    output_fn("[5] Frame Capacity Analysis")
    output_fn("[6] Change Configuration")
    output_fn("[0] Back to Main Menu")


# ============================================================
# INTERACTIVE PAGE REPLACEMENT LABORATORY
# ============================================================


def run_replacement_menu(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive page replacement laboratory.

    Users can execute individual replacement algorithms,
    compare their performance, and evaluate different physical
    frame capacities using the same reference sequence.

    The latest individual simulation is retained for step-by-step
    exploration in supported interactive terminals.

    Configuration changes invalidate the previous simulation trace.
    Comparisons and capacity analysis preserve it.

    EOF and keyboard interruptions return control to the
    main application.
    """
    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.common.feedback import build_feedback
    from esinos.ui.common.messages import status_message
    from esinos.ui.memory.reports.replacement_report import (
        build_replacement_navigation,
        build_visual_capacity,
        build_visual_comparison,
        build_visual_replacement,
    )
    from esinos.ui.memory.step_explorer import (
        run_step_explorer as _explore_last_result,
    )

    # Share one interactive console across the laboratory.
    console = get_interactive_console(input_fn, output_fn)

    last_result: PageReplacementResult | None = None

    def width() -> int:
        """Return the current visual width capped at 112 columns."""
        return min(console.width, 112)

    def display(renderable: RenderableType) -> None:
        """Display a visual component with surrounding spacing."""
        console.print()
        console.print(renderable, width=width())
        console.print()

    def notify(message: str, level: str = "info") -> None:
        """Display a status message using the active output mode."""
        if console is None:
            output_fn(message)
        else:
            console.print(
                status_message(message, level=level),
                width=width(),
            )

    try:
        # Display the laboratory introduction.
        if console is None:
            output_fn("")
            output_fn("ESINOS | PAGE REPLACEMENT LABORATORY")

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

        references, frame_count = _read_configuration(
            input_fn=input_fn,
            output_fn=output_fn,
        )

        while True:
            # ------------------------------------------------
            # Navigation and current configuration
            # ------------------------------------------------

            if console is not None:
                display(
                    build_replacement_navigation(
                        references,
                        frame_count,
                        width=width(),
                    )
                )
            else:
                _show_menu(
                    references,
                    frame_count,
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
            if choice == "6":
                last_result = None

            # ------------------------------------------------
            # Individual page replacement simulation
            # ------------------------------------------------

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

            # ------------------------------------------------
            # FIFO, LRU, and OPT comparison
            # ------------------------------------------------

            elif choice == "4":
                # Compare all algorithms on the same workload.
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

            # ------------------------------------------------
            # Physical frame capacity analysis
            # ------------------------------------------------

            elif choice == "5":
                minimum = _read_integer(
                    "Minimum frames: ",
                    minimum=1,
                    maximum=MAX_FRAMES,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                # The upper bound cannot be below the lower bound.
                maximum = _read_integer(
                    "Maximum frames: ",
                    minimum=minimum,
                    maximum=MAX_FRAMES,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                # Evaluate every capacity in the inclusive range.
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

            # ------------------------------------------------
            # Simulation configuration update
            # ------------------------------------------------

            elif choice == "6":
                references, frame_count = _read_configuration(
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                notify(
                    "Configuration updated.",
                    "success",
                )

            # ------------------------------------------------
            # Exit and invalid options
            # ------------------------------------------------

            elif choice == "0":
                notify("Returning to main menu.")
                return

            else:
                notify(
                    "Invalid option. Please try again.",
                    "warning",
                )

    except (EOFError, KeyboardInterrupt):
        _esinos_feedback(
            input_fn,
            output_fn,
            "info",
            "\nReturning to main menu.",
        )
