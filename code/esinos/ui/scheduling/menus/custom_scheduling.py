
"""Interactive custom CPU scheduling laboratory for ESINOS.

This module allows users to configure a workload once and reuse
it across four CPU scheduling algorithms:

    - FCFS: First Come First Served.
    - SJF: Non-preemptive Shortest Job First.
    - RR: Round Robin.
    - Priority: Non-preemptive priority scheduling.

Individual simulations and four-way performance comparisons
are available through Rich-based and plain-text interfaces.

Scheduling decisions and performance calculations remain
delegated to the CPU scheduling engine.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence

from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.scheduling.algorithms.fcfs import schedule_fcfs
from esinos.scheduling.algorithms.priority import schedule_priority
from esinos.scheduling.algorithms.rr import schedule_rr
from esinos.scheduling.algorithms.sjf import schedule_sjf
from esinos.scheduling.models.process import Process
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.layout import metric_strip, process_palette
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.scheduling.menus.process_input import (
    interactive_console,
    read_integer,
    read_processes,
)
from esinos.ui.scheduling.reports.comparison_four import (
    render_four_way_comparison,
    show_visual_comparison,
)
from esinos.ui.scheduling.reports.report import (
    render_scheduling_report,
    show_visual_report,
)


# ============================================================
# LABORATORY CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
MAX_BURST_BAR_WIDTH = 60
NAVIGATION_DESCRIPTION_WIDTH = 72

DEFAULT_RR_QUANTUM = 3
DEFAULT_COMPARISON_QUANTUM = 2

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], None]

ALGORITHMS = (
    (1, "First Come First Served", "Non-preemptive"),
    (2, "Shortest Job First", "Non-preemptive"),
    (3, "Round Robin", "Preemptive"),
    (4, "Priority Scheduling", "Non-preemptive"),
    (5, "Compare All Algorithms", "Comparative analysis"),
)


# ============================================================
# PLAIN-TEXT NAVIGATION
# ============================================================


def _show_menu(output_fn: OutputCallback) -> None:
    """Display the available custom scheduling operations."""
    output_fn("\nESINOS - CUSTOM SCHEDULING")
    output_fn("[1] FCFS")
    output_fn("[2] SJF")
    output_fn("[3] Round Robin")
    output_fn("[4] Priority Scheduling")
    output_fn("[5] Compare all four algorithms")
    output_fn("[0] Back to Main Menu")


# ============================================================
# FOUR-WAY SCHEDULING COMPARISON
# ============================================================


def _run_comparison(
    processes: list[Process],
    *,
    visual_enabled: bool,
    input_fn: InputCallback,
    output_fn: OutputCallback,
) -> None:
    """Compare all four algorithms using the same workload.

    A dedicated Round Robin quantum is collected for the
    comparison without modifying the individual simulation
    default.

    Fall back to the standard report when visual rendering
    is unavailable.
    """
    quantum = read_integer(
        f"Comparison RR quantum [default {DEFAULT_COMPARISON_QUANTUM}]: ",
        minimum=1,
        default=DEFAULT_COMPARISON_QUANTUM,
        input_fn=input_fn,
        output_fn=output_fn,
    )

    # Every algorithm receives the same configured workload.
    runs = (
        schedule_fcfs(processes),
        schedule_sjf(processes),
        schedule_rr(processes, quantum),
        schedule_priority(processes),
    )

    summaries = [
        SchedulingSummary(
            results=tuple(results),
            gantt=tuple(gantt),
        )
        for results, gantt in runs
    ]

    if visual_enabled and show_visual_comparison(
        *summaries,
        quantum=quantum,
    ):
        return

    report = render_four_way_comparison(
        *summaries,
        quantum=quantum,
    )

    output_fn("\n" + report)


# ============================================================
# INTERACTIVE CUSTOM SCHEDULING SESSION
# ============================================================


def run_custom_scheduling(
    *,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive custom CPU scheduling laboratory.

    Processes are entered once and reused throughout the
    session. Users can execute individual algorithms or
    compare all four scheduling strategies.

    EOF and keyboard interruptions return control to the
    main application.
    """
    try:
        processes = read_processes(
            input_fn=input_fn,
            output_fn=output_fn,
        )

        visual = interactive_console(input_fn, output_fn)

        while True:
            if visual is not None:
                visual.print()

                visual.print(
                    build_custom_dashboard(
                        processes,
                        width=min(
                            visual.width,
                            MAX_RENDER_WIDTH,
                        ),
                    )
                )

                visual.print()

            else:
                _show_menu(output_fn)

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "cpu",
                "Select an algorithm: ",
            ).strip()

            if choice == "0":
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "info",
                    "Returning to main menu.",
                )
                return

            if choice not in ("1", "2", "3", "4", "5"):
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "warning",
                    "Invalid option. Please try again.",
                )
                continue

            # Comparison is independent of individual simulations.
            if choice == "5":
                _run_comparison(
                    processes,
                    visual_enabled=visual is not None,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )
                continue

            # Only Round Robin requires a time quantum.
            quantum: int | None = None

            if choice == "1":
                algorithm = "FCFS"
                results, gantt = schedule_fcfs(processes)

            elif choice == "2":
                algorithm = "SJF"
                results, gantt = schedule_sjf(processes)

            elif choice == "3":
                algorithm = "RR"

                quantum = read_integer(
                    f"RR quantum [default {DEFAULT_RR_QUANTUM}]: ",
                    minimum=1,
                    default=DEFAULT_RR_QUANTUM,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                results, gantt = schedule_rr(
                    processes,
                    quantum,
                )

                if visual is None:
                    output_fn(f"Time quantum: {quantum}")

            else:
                algorithm = "PRIORITY"
                results, gantt = schedule_priority(processes)

            # Convert the algorithm output into a validated summary.
            summary = SchedulingSummary(
                results=tuple(results),
                gantt=tuple(gantt),
            )

            if visual is not None:
                if show_visual_report(
                    summary,
                    algorithm,
                    quantum=quantum,
                ):
                    continue

                # Preserve quantum information in the fallback report.
                if quantum is not None:
                    output_fn(f"Time quantum: {quantum}")

            report = render_scheduling_report(
                summary,
                algorithm,
            )

            output_fn("\n" + report)

    except (EOFError, KeyboardInterrupt):
        _esinos_feedback(
            input_fn,
            output_fn,
            "info",
            "\nReturning to main menu.",
        )


# ============================================================
# CONFIGURED WORKLOAD TABLE
# ============================================================


def _build_workload_table(
    processes: Sequence[Process],
    palette: Mapping[str, str],
) -> Table:
    """Display process parameters in their original input order."""
    workload = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="cpu",
        border_style="border",
        padding=(0, 1),
    )

    for label in ("PID", "Arrival", "Burst", "Priority"):
        workload.add_column(
            label,
            justify="center",
        )

    for process in processes:
        workload.add_row(
            Text(
                process.pid,
                style=palette[process.pid],
            ),
            Text(str(process.arrival_time)),
            Text(str(process.burst_time)),
            Text(str(process.priority)),
        )

    return workload


# ============================================================
# CPU BURST DISTRIBUTION
# ============================================================


def _build_burst_distribution(
    processes: Sequence[Process],
    palette: Mapping[str, str],
    width: int,
) -> Table:
    """Visualize process burst durations using a common scale.

    The longest burst defines the maximum bar length.

    Integer arithmetic provides nearest-cell rounding
    without introducing floating-point inaccuracies.
    """
    max_burst = max(
        process.burst_time
        for process in processes
    )

    bar_width = min(
        MAX_BURST_BAR_WIDTH,
        max(8, width - 20),
    )

    distribution = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    distribution.add_column(justify="left")
    distribution.add_column(ratio=1)
    distribution.add_column(justify="right")

    for process in processes:
        filled = (
            2 * process.burst_time * bar_width + max_burst
        ) // (2 * max_burst)

        color = palette[process.pid]

        bar = Text(no_wrap=True)

        bar.append(
            "█" * filled,
            style=color,
        )

        bar.append(
            "░" * (bar_width - filled),
            style="border",
        )

        distribution.add_row(
            Text(process.pid, style=color),
            bar,
            Text(f"{process.burst_time} u"),
        )

    return distribution


# ============================================================
# VISUAL ALGORITHM NAVIGATION
# ============================================================


def _build_algorithm_navigation(width: int) -> Panel:
    """Build the responsive scheduling algorithm selection panel.

    Algorithm descriptions are displayed only when sufficient
    terminal width is available.
    """
    show_descriptions = width >= NAVIGATION_DESCRIPTION_WIDTH

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    if show_descriptions:
        menu.add_column(justify="right")

    for number, label, description in ALGORITHMS:
        row = [
            Text(f"[{number}]", style="cpu"),
            Text(label),
        ]

        if show_descriptions:
            row.append(
                Text(description, style="muted")
            )

        menu.add_row(*row)

    return Panel(
        menu,
        title=Text(
            "03 / SELECT SCHEDULING ALGORITHM",
            style="cpu",
        ),
        title_align="left",
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# COMPLETE CUSTOM SCHEDULING DASHBOARD
# ============================================================


def build_custom_dashboard(
    processes: Iterable[Process],
    *,
    width: int = 100,
) -> Constrain:
    """Build the responsive custom CPU scheduling dashboard.

    The dashboard includes workload metrics, process parameters,
    proportional CPU burst bars, and algorithm navigation.

    Process colors are deterministic and independent of their
    input positions. The supplied workload is not modified.

    Raises:
        ValueError: If the workload is empty.
    """
    width = min(width, MAX_RENDER_WIDTH)

    processes = list(processes)

    if not processes:
        raise ValueError("Workload cannot be empty.")

    palette = process_palette(
        sorted(
            process.pid
            for process in processes
        )
    )

    total_burst = sum(
        process.burst_time
        for process in processes
    )

    last_arrival = max(
        process.arrival_time
        for process in processes
    )

    header = Group(
        breadcrumb("CPU Scheduling", "Custom"),
        Text(""),
        Text(
            "Custom Scheduling Laboratory",
            style="cpu",
        ),
        Text(
            "Configure. Simulate. Compare.",
            style="muted",
        ),
    )

    metrics = metric_strip(
        [
            ("Processes", len(processes)),
            ("Total Burst", f"{total_burst} u"),
            ("Last Arrival", f"{last_arrival} u"),
        ],
        width=width,
        accent="cpu",
    )

    workload = _build_workload_table(
        processes,
        palette,
    )

    distribution = _build_burst_distribution(
        processes,
        palette,
        width,
    )

    navigation = _build_algorithm_navigation(width)

    return Constrain(
        Group(
            header,
            Text(""),
            metrics,
            Text(""),
            section_title(
                "01 / CONFIGURED WORKLOAD",
                style="cpu",
            ),
            workload,
            Text(""),
            section_title(
                "02 / CPU BURST DISTRIBUTION",
                style="cpu",
            ),
            distribution,
            Text(""),
            Text(
                "Bars use the longest burst as reference.",
                style="muted",
            ),
            Text(""),
            navigation,
            Text(""),
            Text(
                "[0] Return to Main Menu",
                style="muted",
            ),
        ),
        width=width,
    )
