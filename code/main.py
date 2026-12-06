
"""Main application entry point for ESINOS.

ESINOS is an educational operating system simulator providing:

    - CPU scheduling algorithms and performance comparisons.
    - Contiguous memory allocation.
    - Paging and logical-to-physical address translation.
    - Page replacement algorithms.
    - Virtual memory and demand paging.
    - Translation Lookaside Buffer management.
    - Effective Access Time analysis.
    - Inode-based file system simulation.

The application supports interactive terminal laboratories
and command-line demonstrations.

This module coordinates application execution. Simulation
logic remains delegated to the corresponding subsystem engines.
"""

import argparse
from collections.abc import Iterable

from esinos.scheduling.algorithms.fcfs import schedule_fcfs
from esinos.scheduling.algorithms.priority import schedule_priority
from esinos.scheduling.algorithms.rr import schedule_rr
from esinos.scheduling.algorithms.sjf import schedule_sjf
from esinos.scheduling.models.process import Process
from esinos.scheduling.models.result import GanttSegment, ProcessResult
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.filesystem.filesystem_menu import run_filesystem_menu
from esinos.ui.memory.menus.eat_menu import run_eat_menu
from esinos.ui.memory.menus.memory_menu import run_memory_menu
from esinos.ui.memory.menus.paging_menu import run_paging_menu
from esinos.ui.memory.menus.replacement_menu import run_replacement_menu
from esinos.ui.memory.menus.tlb_menu import run_tlb_menu
from esinos.ui.memory.menus.virtual_memory_menu import run_virtual_memory_menu
from esinos.ui.scheduling.menus.custom_scheduling import run_custom_scheduling
from esinos.ui.scheduling.reports.comparison import (
    render_scheduling_comparison,
)
from esinos.ui.scheduling.reports.comparison_three import (
    render_three_way_comparison,
)
from esinos.ui.scheduling.reports.report import render_scheduling_report


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

DEFAULT_RR_QUANTUM = 3
DEFAULT_COMPARISON_QUANTUM = 2
MAIN_MENU_WIDTH = 64


# ============================================================
# SHARED CPU DEMONSTRATION UTILITIES
# ============================================================


def _standard_workload() -> list[Process]:
    """Create the reference workload for CPU demonstrations.

    A fresh list is returned for each demonstration to keep
    independent simulations isolated.
    """
    return [
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ]


def _make_summary(
    results: Iterable[ProcessResult],
    gantt: Iterable[GanttSegment],
) -> SchedulingSummary:
    """Convert scheduling outputs into an immutable summary.

    SchedulingSummary remains responsible for validating
    the consistency of the results and execution timeline.
    """
    return SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )


def _print_report(
    report: str,
    *,
    heading: tuple[str, ...] = (),
) -> None:
    """Display a plain-text report with optional context lines.

    Surrounding blank lines preserve the application's
    historical terminal presentation.
    """
    print()

    if heading:
        for line in heading:
            print(line)

        print()

    print(report)
    print()


# ============================================================
# FCFS AND SJF DEMONSTRATIONS
# ============================================================


def run_scheduling_demo(algorithm: str) -> None:
    """Run a standard FCFS or non-preemptive SJF demonstration.

    Algorithm identifiers are normalized before selection.

    Rich rendering is preferred when available. Otherwise,
    the equivalent plain-text report is displayed.

    Raises:
        ValueError: If the algorithm is unsupported.
    """
    schedulers = {
        "FCFS": schedule_fcfs,
        "SJF": schedule_sjf,
    }

    algorithm = algorithm.strip().upper()

    scheduler = schedulers.get(algorithm)

    if scheduler is None:
        raise ValueError(
            f"Unsupported scheduling algorithm: {algorithm}"
        )

    processes = _standard_workload()

    summary = _make_summary(*scheduler(processes))

    from esinos.ui.scheduling.reports.report import show_visual_report

    if show_visual_report(summary, algorithm):
        return

    report = render_scheduling_report(
        summary,
        algorithm,
    )

    _print_report(report)


def run_fcfs_demo() -> None:
    """Run the First Come First Served demonstration."""
    run_scheduling_demo("FCFS")


def run_sjf_demo() -> None:
    """Run the non-preemptive Shortest Job First demonstration."""
    run_scheduling_demo("SJF")


# ============================================================
# TWO-WAY SCHEDULING COMPARISON
# ============================================================


def run_comparison_demo() -> None:
    """Compare FCFS and SJF using an identical process workload."""
    processes = _standard_workload()

    fcfs_summary = _make_summary(
        *schedule_fcfs(processes)
    )

    sjf_summary = _make_summary(
        *schedule_sjf(processes)
    )

    report = render_scheduling_comparison(
        fcfs_summary,
        sjf_summary,
    )

    _print_report(report)


# ============================================================
# ROUND ROBIN DEMONSTRATION
# ============================================================


def run_rr_demo(
    quantum: int = DEFAULT_RR_QUANTUM,
) -> None:
    """Run a Round Robin demonstration with a configurable quantum."""
    processes = _standard_workload()

    summary = _make_summary(
        *schedule_rr(processes, quantum)
    )

    from esinos.ui.scheduling.reports.report import show_visual_report

    if show_visual_report(
        summary,
        "RR",
        quantum=quantum,
    ):
        return

    report = render_scheduling_report(
        summary,
        "RR",
    )

    _print_report(
        report,
        heading=(f"Time quantum: {quantum}",),
    )


# ============================================================
# THREE-WAY SCHEDULING COMPARISON
# ============================================================


def run_three_way_comparison_demo(
    quantum: int = DEFAULT_COMPARISON_QUANTUM,
) -> None:
    """Compare FCFS, SJF, and Round Robin on one workload.

    This demonstration preserves the historical --compare-all
    command-line behavior.
    """
    processes = _standard_workload()

    fcfs_summary = _make_summary(
        *schedule_fcfs(processes)
    )

    sjf_summary = _make_summary(
        *schedule_sjf(processes)
    )

    rr_summary = _make_summary(
        *schedule_rr(processes, quantum)
    )

    report = render_three_way_comparison(
        fcfs_summary,
        sjf_summary,
        rr_summary,
        quantum,
    )

    _print_report(report)


# ============================================================
# PRIORITY SCHEDULING DEMONSTRATION
# ============================================================


def run_priority_demo() -> None:
    """Run the non-preemptive priority scheduling demonstration.

    Lower numerical priority values represent higher
    scheduling priorities.
    """
    processes = [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=1),
        Process("P3", 2, 4, priority=2),
        Process("P4", 4, 1, priority=1),
    ]

    summary = _make_summary(
        *schedule_priority(processes)
    )

    from esinos.ui.scheduling.reports.report import show_visual_report

    if show_visual_report(summary, "PRIORITY"):
        return

    report = render_scheduling_report(
        summary,
        "PRIORITY",
    )

    _print_report(
        report,
        heading=(
            "Priority Scheduling (Non-Preemptive)",
            "Priority rule: lower number = higher priority",
        ),
    )


# ============================================================
# FOUR-WAY SCHEDULING COMPARISON
# ============================================================


def run_four_way_comparison_demo(
    quantum: int = DEFAULT_COMPARISON_QUANTUM,
) -> None:
    """Compare all four CPU scheduling algorithms.

    Every algorithm receives the same process workload.
    The visual comparison uses a shared execution time scale.

    The original plain-text comparison remains available
    when interactive rendering is unsupported.
    """
    from esinos.ui.scheduling.reports.comparison_four import (
        render_four_way_comparison,
    )

    processes = [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=2),
        Process("P3", 2, 4, priority=1),
        Process("P4", 4, 1, priority=4),
    ]

    # Preserve the original algorithm execution order.
    fcfs_run = schedule_fcfs(processes)
    sjf_run = schedule_sjf(processes)
    rr_run = schedule_rr(processes, quantum)
    priority_run = schedule_priority(processes)

    fcfs_summary = _make_summary(*fcfs_run)
    sjf_summary = _make_summary(*sjf_run)
    rr_summary = _make_summary(*rr_run)
    priority_summary = _make_summary(*priority_run)

    from esinos.ui.scheduling.reports.comparison_four import (
        show_visual_comparison,
    )

    if show_visual_comparison(
        fcfs_summary,
        sjf_summary,
        rr_summary,
        priority_summary,
        quantum,
    ):
        return

    report = render_four_way_comparison(
        fcfs_summary,
        sjf_summary,
        rr_summary,
        priority_summary,
        quantum,
    )

    _print_report(report)


# ============================================================
# PLAIN-TEXT MAIN MENU
# ============================================================


def _show_plain_main_menu() -> None:
    """Display the complete main menu without Rich formatting.

    This fallback supports redirected output, non-interactive
    terminals, and environments without visual capabilities.
    """
    separator = "=" * MAIN_MENU_WIDTH

    print()
    print(separator)
    print("                         E S I N O S")
    print("          EDUCATIONAL OPERATING SYSTEM SIMULATOR")
    print("                    ESINOS - OS Simulator")
    print(separator)

    print("\nMAIN MENU")

    print("\nCPU SCHEDULING")
    print("[1] FCFS Scheduling")
    print("[2] SJF Scheduling")
    print("[3] Round Robin Scheduling")
    print("[4] Priority Scheduling")
    print("[5] Compare All Algorithms")
    print("[6] Custom CPU Scheduling")

    print("\nMEMORY MANAGEMENT")
    print("[7] Memory Management")
    print("[8] Paging & Address Translation")
    print("[9] Page Replacement")
    print("[10] Virtual Memory")
    print("[11] TLB Management")
    print("[12] Effective Access Time")

    print("\nFILE SYSTEM")
    print("[13] Inode-Based File System")

    print("\n[0] Exit")
    print(separator)


# ============================================================
# MAIN MENU QUANTUM INPUT
# ============================================================


def _read_menu_quantum(choice: str) -> int | None:
    """Read the quantum for an RR or comparison demonstration.

    An empty response selects the corresponding default.

    Invalid values display a warning and return None,
    allowing the caller to return to the main menu.

    Input interruptions propagate to the main menu controller.
    """
    if choice == "3":
        default = DEFAULT_RR_QUANTUM
        prompt = f"RR quantum [default {default}]: "

    else:
        default = DEFAULT_COMPARISON_QUANTUM
        prompt = f"Comparison RR quantum [default {default}]: "

    raw = _esinos_prompt(
        input,
        print,
        "brand",
        prompt,
    ).strip()

    try:
        quantum = int(raw) if raw else default

        if quantum <= 0:
            raise ValueError

    except ValueError:
        _esinos_feedback(
            input,
            print,
            "warning",
            "Invalid quantum. Enter a positive integer.",
        )
        return None

    return quantum


# ============================================================
# INTERACTIVE MAIN MENU CONTROLLER
# ============================================================


def run_menu() -> int:
    """Run the unified interactive ESINOS application menu.

    The menu coordinates CPU scheduling, memory management,
    and file system laboratories.

    Each laboratory returns control to the main menu when
    its interactive session ends.

    Explicit exit, EOF, and keyboard interruption during
    input or laboratory execution return exit status zero.
    """
    while True:
        from esinos.ui.common.main_menu import show_main_menu

        if not show_main_menu():
            _show_plain_main_menu()

        try:
            choice = _esinos_prompt(
                input,
                print,
                "brand",
                "Select an option: ",
            ).strip()

            if choice == "0":
                _esinos_feedback(
                    input,
                    print,
                    "info",
                    "Exiting ESINOS.",
                )
                return 0

            # CPU scheduling demonstrations.
            elif choice == "1":
                run_fcfs_demo()

            elif choice == "2":
                run_sjf_demo()

            elif choice in ("3", "5"):
                quantum = _read_menu_quantum(choice)

                if quantum is None:
                    continue

                if choice == "3":
                    run_rr_demo(quantum)

                else:
                    run_four_way_comparison_demo(quantum)

            elif choice == "4":
                run_priority_demo()

            elif choice == "6":
                run_custom_scheduling()

            # Memory management laboratories.
            elif choice == "7":
                run_memory_menu()

            elif choice == "8":
                run_paging_menu()

            elif choice == "9":
                run_replacement_menu()

            elif choice == "10":
                run_virtual_memory_menu()

            elif choice == "11":
                run_tlb_menu()

            elif choice == "12":
                run_eat_menu()

            # Persistent inode-based file system.
            elif choice == "13":
                run_filesystem_menu()

            else:
                _esinos_feedback(
                    input,
                    print,
                    "warning",
                    "Invalid option. Please try again.",
                )

        except (EOFError, KeyboardInterrupt):
            _esinos_feedback(
                input,
                print,
                "info",
                "\nExiting ESINOS.",
            )
            return 0


# ============================================================
# COMMAND-LINE ARGUMENT CONFIGURATION
# ============================================================


def _build_parser() -> argparse.ArgumentParser:
    """Configure the supported ESINOS command-line arguments.

    Demonstration flags are mutually exclusive.

    Historical argument names, registration order, and help
    messages are preserved for backward compatibility.
    """
    parser = argparse.ArgumentParser(
        description="ESINOS - Educational OS Simulator"
    )

    demo_group = parser.add_mutually_exclusive_group()

    demo_group.add_argument(
        "--demo-priority",
        action="store_true",
        help="Run non-preemptive Priority Scheduling demo",
    )

    demo_group.add_argument(
        "--demo-fcfs",
        action="store_true",
        help="Run FCFS demonstration",
    )

    demo_group.add_argument(
        "--demo-sjf",
        action="store_true",
        help="Run SJF demonstration",
    )

    demo_group.add_argument(
        "--compare-fcfs-sjf",
        action="store_true",
        help="Compare FCFS and SJF",
    )

    demo_group.add_argument(
        "--demo-rr",
        action="store_true",
        help="Run Round Robin demonstration",
    )

    demo_group.add_argument(
        "--compare-all",
        action="store_true",
        help="Compare FCFS, SJF and Round Robin",
    )

    parser.add_argument(
        "--quantum",
        type=int,
        default=None,
        help="Positive RR quantum for demo or comparison",
    )

    return parser


# ============================================================
# COMMAND-LINE EXECUTION CONTROLLER
# ============================================================


def main() -> int:
    """Execute the requested ESINOS application mode.

    Command-line demonstrations execute directly without
    opening the interactive main menu.

    When no demonstration flag is supplied, the application
    starts in interactive mode.

    Returns:
        The application exit status.
    """
    parser = _build_parser()
    args = parser.parse_args()

    # Validate the quantum before executing any demonstration.
    if args.quantum is not None:
        if not (args.demo_rr or args.compare_all):
            parser.error(
                "--quantum requires --demo-rr or --compare-all"
            )

        if args.quantum <= 0:
            parser.error(
                "--quantum must be a positive integer"
            )

    # Execute the requested non-interactive demonstration.
    if args.demo_fcfs:
        run_fcfs_demo()
        return 0

    if args.demo_sjf:
        run_sjf_demo()
        return 0

    if args.compare_fcfs_sjf:
        run_comparison_demo()
        return 0

    if args.demo_rr:
        quantum = (
            args.quantum
            if args.quantum is not None
            else DEFAULT_RR_QUANTUM
        )

        run_rr_demo(quantum)
        return 0

    if args.compare_all:
        quantum = (
            args.quantum
            if args.quantum is not None
            else DEFAULT_COMPARISON_QUANTUM
        )

        run_three_way_comparison_demo(quantum)
        return 0

    if args.demo_priority:
        run_priority_demo()
        return 0

    # Interactive mode is the default execution mode.
    return run_menu()


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================


if __name__ == "__main__":
    raise SystemExit(main())
