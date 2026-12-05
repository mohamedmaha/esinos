from esinos.ui.scheduling.menus.process_input import interactive_console
from esinos.ui.scheduling.reports.report import show_visual_report
from esinos.ui.scheduling.reports.comparison_four import show_visual_comparison

from collections.abc import Callable

from esinos.ui.scheduling.reports.comparison_four import render_four_way_comparison

from esinos.scheduling.algorithms.fcfs import schedule_fcfs
from esinos.scheduling.algorithms.sjf import schedule_sjf
from esinos.scheduling.algorithms.rr import schedule_rr
from esinos.scheduling.algorithms.priority import schedule_priority
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.scheduling.reports.report import render_scheduling_report
from esinos.ui.scheduling.menus.process_input import (
    read_processes,
    read_integer,
)

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


def run_custom_scheduling(
    *,
    input_fn: Callable[[str], str] = input,
    output_fn: Callable[[str], None] = print,
) -> None:
    """
    Run an interactive custom scheduling session.

    Processes are entered once and reused across algorithms.
    """

    try:
        # Step 1: Create the processes
        processes = read_processes(
            input_fn=input_fn,
            output_fn=output_fn,
        )

        visual = interactive_console(input_fn, output_fn)

        # Step 2: Keep the session active
        while True:
            if visual is not None:

                visual.print()

                visual.print(
                    build_custom_dashboard(
                        processes,
                        width=min(visual.width, 112),
                    )
                )

                visual.print()

            else:

                output_fn("\nESINOS - CUSTOM SCHEDULING")
                output_fn("[1] FCFS")
                output_fn("[2] SJF")
                output_fn("[3] Round Robin")
                output_fn("[4] Priority Scheduling")
                output_fn("[5] Compare all four algorithms")
                output_fn("[0] Back to Main Menu")

            choice = _esinos_prompt(input_fn, output_fn, 'cpu',
                "Select an algorithm: "
            ).strip()

            if choice == "0":
                _esinos_feedback(input_fn, output_fn, 'info', "Returning to main menu.")
                return

            if choice not in ("1", "2", "3", "4", "5"):
                _esinos_feedback(input_fn, output_fn, 'warning',
                    "Invalid option. Please try again."
                )
                continue
            
            # Option 5: Compare all four scheduling algorithms
            if choice == "5":

                quantum = read_integer(
                    "Comparison RR quantum [default 2]: ",
                    minimum=1,
                    default=2,
                    input_fn=input_fn,
                    output_fn=output_fn,
                )

                # Execute all algorithms on the same workload
                runs = (
                    schedule_fcfs(processes),
                    schedule_sjf(processes),
                    schedule_rr(processes, quantum),
                    schedule_priority(processes),
                )

                # Convert results to SchedulingSummary objects
                summaries = [
                    SchedulingSummary(
                        results=tuple(results),
                        gantt=tuple(gantt),
                    )
                    for results, gantt in runs
                ]

                if visual is not None:

                    if show_visual_comparison(
                        *summaries,
                        quantum=quantum,
                    ):
                        continue

                # Produce the four-way report
                report = render_four_way_comparison(
                    *summaries,
                    quantum=quantum,
                )

                output_fn("\n" + report)

                # Return to the custom scheduling menu
                continue
                
            # Step 3: Execute the chosen algorithm
            if choice == "1":
                algorithm = "FCFS"
                results, gantt = schedule_fcfs(processes)

            elif choice == "2":
                algorithm = "SJF"
                results, gantt = schedule_sjf(processes)

            elif choice == "3":
                algorithm = "RR"

                quantum = read_integer(
                    "RR quantum [default 3]: ",
                    minimum=1,
                    default=3,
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
                results, gantt = schedule_priority(
                    processes
                )

            # Step 4: Build the scheduling summary
            summary = SchedulingSummary(
                results=tuple(results),
                gantt=tuple(gantt),
            )

            if visual is not None:

                if show_visual_report(
                    summary,
                    algorithm,
                    quantum=(
                        quantum if algorithm == "RR" else None
                    ),
                ):
                    continue

                if algorithm == "RR":
                    output_fn(f"Time quantum: {quantum}")

            # Step 5: Display the standard report
            report = render_scheduling_report(
                summary,
                algorithm,
            )

            output_fn("\n" + report)

    except (EOFError, KeyboardInterrupt):
        _esinos_feedback(input_fn, output_fn, 'info', "\nReturning to main menu.")
        return



def build_custom_dashboard(processes, *, width=100):
    """Render the configured CPU workload and navigation."""

    from rich import box
    from rich.console import Group
    from rich.constrain import Constrain
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    from esinos.ui.common.layout import (
        metric_strip,
        process_palette,
    )

    from esinos.ui.common.navigation import (
        breadcrumb,
        section_title,
    )

    width = min(width, 112)

    processes = list(processes)

    if not processes:
        raise ValueError("Workload cannot be empty.")

    palette = process_palette(
        sorted(process.pid for process in processes)
    )

    total_burst = sum(
        process.burst_time for process in processes
    )

    last_arrival = max(
        process.arrival_time for process in processes
    )

    max_burst = max(
        process.burst_time for process in processes
    )

    # ----------------------------------------------
    # HEADER
    # ----------------------------------------------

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

    # ----------------------------------------------
    # WORKLOAD METRICS
    # ----------------------------------------------

    metrics = metric_strip(
        [
            ("Processes", len(processes)),
            ("Total Burst", f"{total_burst} u"),
            ("Last Arrival", f"{last_arrival} u"),
        ],
        width=width,
        accent="cpu",
    )

    # ----------------------------------------------
    # CENTERED PROCESS TABLE
    # ----------------------------------------------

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

    # ----------------------------------------------
    # CPU BURST DISTRIBUTION
    # ----------------------------------------------

    distribution = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    distribution.add_column(justify="left")
    distribution.add_column(ratio=1)
    distribution.add_column(justify="right")

    bar_width = min(
        60,
        max(8, width - 20),
    )

    for process in processes:

        filled = (
            2 * process.burst_time * bar_width
            + max_burst
        ) // (2 * max_burst)

        bar = Text(no_wrap=True)

        bar.append(
            "█" * filled,
            style=palette[process.pid],
        )

        bar.append(
            "░" * (bar_width - filled),
            style="border",
        )

        distribution.add_row(
            Text(
                process.pid,
                style=palette[process.pid],
            ),
            bar,
            Text(f"{process.burst_time} u"),
        )

    # ----------------------------------------------
    # ALGORITHM SELECTION
    # ----------------------------------------------

    algorithms = (
        (1, "First Come First Served", "Non-preemptive"),
        (2, "Shortest Job First", "Non-preemptive"),
        (3, "Round Robin", "Preemptive"),
        (4, "Priority Scheduling", "Non-preemptive"),
        (5, "Compare All Algorithms", "Comparative analysis"),
    )

    menu = Table.grid(
        expand=True,
        padding=(0, 1),
    )

    menu.add_column(width=4, no_wrap=True)
    menu.add_column(ratio=1)

    if width >= 72:
        menu.add_column(justify="right")

    for number, label, description in algorithms:

        row = [
            Text(f"[{number}]", style="cpu"),
            Text(label),
        ]

        if width >= 72:
            row.append(
                Text(description, style="muted")
            )

        menu.add_row(*row)

    navigation = Panel(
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
