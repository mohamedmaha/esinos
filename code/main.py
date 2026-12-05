
import argparse

from esinos.scheduling.models.process import Process
from esinos.scheduling.algorithms.fcfs import schedule_fcfs
from esinos.scheduling.algorithms.sjf import schedule_sjf
from esinos.scheduling.algorithms.rr import schedule_rr
from esinos.scheduling.algorithms.priority import schedule_priority
from esinos.scheduling.models.summary import SchedulingSummary

from esinos.ui.scheduling.reports.report import render_scheduling_report
from esinos.ui.scheduling.reports.comparison import render_scheduling_comparison
from esinos.ui.scheduling.reports.comparison_three import render_three_way_comparison
from esinos.ui.scheduling.menus.custom_scheduling import run_custom_scheduling

from esinos.ui.memory.menus.memory_menu import run_memory_menu
from esinos.ui.memory.menus.paging_menu import run_paging_menu
from esinos.ui.memory.menus.replacement_menu import run_replacement_menu
from esinos.ui.memory.menus.virtual_memory_menu import run_virtual_memory_menu
from esinos.ui.memory.menus.tlb_menu import run_tlb_menu
from esinos.ui.memory.menus.eat_menu import run_eat_menu
from esinos.ui.filesystem.filesystem_menu import run_filesystem_menu

from esinos.ui.common.prompts import read_prompt as _esinos_prompt

from esinos.ui.common.feedback import emit_feedback as _esinos_feedback


# ==================================================
# CPU SCHEDULING DEMONSTRATIONS
# ==================================================

def run_scheduling_demo(algorithm: str) -> None:
    """Run a CPU scheduling demonstration."""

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

    processes = [
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ]

    results, gantt = scheduler(processes)

    summary = SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )

    from esinos.ui.scheduling.reports.report import (
        show_visual_report,
    )

    if show_visual_report(summary, algorithm):
        return

    report = render_scheduling_report(
        summary,
        algorithm,
    )

    print()

    print(report)
    print()


def run_fcfs_demo() -> None:
    """Run the FCFS demonstration."""

    run_scheduling_demo("FCFS")


def run_sjf_demo() -> None:
    """Run the non-preemptive SJF demonstration."""

    run_scheduling_demo("SJF")


# ==================================================
# FCFS VS SJF COMPARISON
# ==================================================

def run_comparison_demo() -> None:
    """Compare FCFS and SJF on the same workload."""

    processes = [
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ]

    # FCFS
    fcfs_results, fcfs_gantt = schedule_fcfs(
        processes
    )

    fcfs_summary = SchedulingSummary(
        results=tuple(fcfs_results),
        gantt=tuple(fcfs_gantt),
    )

    # SJF
    sjf_results, sjf_gantt = schedule_sjf(
        processes
    )

    sjf_summary = SchedulingSummary(
        results=tuple(sjf_results),
        gantt=tuple(sjf_gantt),
    )

    report = render_scheduling_comparison(
        fcfs_summary,
        sjf_summary,
    )

    print()
    print(report)
    print()


# ==================================================
# ROUND ROBIN DEMONSTRATION
# ==================================================

def run_rr_demo(quantum: int = 3) -> None:
    """Run a Round Robin demonstration."""

    processes = [
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ]

    results, gantt = schedule_rr(
        processes,
        quantum,
    )

    summary = SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )

    from esinos.ui.scheduling.reports.report import (
        show_visual_report,
    )

    if show_visual_report(summary, "RR", quantum=quantum):
        return

    report = render_scheduling_report(
        summary,
        "RR",
    )

    print()
    print(f"Time quantum: {quantum}")
    print()

    print(report)
    print()


# ==================================================
# THREE-WAY CPU SCHEDULING COMPARISON
# ==================================================

def run_three_way_comparison_demo(
    quantum: int = 2,
) -> None:
    """Compare FCFS, SJF and RR on the same workload."""

    processes = [
        Process("P1", 0, 5),
        Process("P2", 1, 3),
        Process("P3", 2, 1),
    ]

    # FCFS
    fcfs_results, fcfs_gantt = schedule_fcfs(
        processes
    )

    fcfs_summary = SchedulingSummary(
        results=tuple(fcfs_results),
        gantt=tuple(fcfs_gantt),
    )

    # SJF
    sjf_results, sjf_gantt = schedule_sjf(
        processes
    )

    sjf_summary = SchedulingSummary(
        results=tuple(sjf_results),
        gantt=tuple(sjf_gantt),
    )

    # Round Robin
    rr_results, rr_gantt = schedule_rr(
        processes,
        quantum,
    )

    rr_summary = SchedulingSummary(
        results=tuple(rr_results),
        gantt=tuple(rr_gantt),
    )

    report = render_three_way_comparison(
        fcfs_summary,
        sjf_summary,
        rr_summary,
        quantum,
    )

    print()
    print(report)
    print()


# ==================================================
# PRIORITY SCHEDULING DEMONSTRATION
# ==================================================

def run_priority_demo() -> None:
    """Run non-preemptive Priority Scheduling demo."""

    processes = [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=1),
        Process("P3", 2, 4, priority=2),
        Process("P4", 4, 1, priority=1),
    ]

    results, gantt = schedule_priority(
        processes
    )

    summary = SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )

    from esinos.ui.scheduling.reports.report import (
        show_visual_report,
    )

    if show_visual_report(summary, "PRIORITY"):
        return

    report = render_scheduling_report(
        summary,
        "PRIORITY",
    )

    print()
    print("Priority Scheduling (Non-Preemptive)")
    print("Priority rule: lower number = higher priority")
    print()

    print(report)
    print()


# ==================================================
# UNIFIED ESINOS MAIN MENU
# ==================================================

def run_four_way_comparison_demo(
    quantum: int = 2,
) -> None:
    """Compare all four CPU scheduling algorithms."""

    from esinos.ui.scheduling.reports.comparison_four import (
        render_four_way_comparison,
    )

    processes = [
        Process("P1", 0, 6, priority=3),
        Process("P2", 1, 2, priority=2),
        Process("P3", 2, 4, priority=1),
        Process("P4", 4, 1, priority=4),
    ]

    fcfs_results, fcfs_gantt = schedule_fcfs(processes)
    sjf_results, sjf_gantt = schedule_sjf(processes)
    rr_results, rr_gantt = schedule_rr(processes, quantum)
    priority_results, priority_gantt = schedule_priority(processes)

    fcfs_summary = SchedulingSummary(
        results=tuple(fcfs_results),
        gantt=tuple(fcfs_gantt),
    )

    sjf_summary = SchedulingSummary(
        results=tuple(sjf_results),
        gantt=tuple(sjf_gantt),
    )

    rr_summary = SchedulingSummary(
        results=tuple(rr_results),
        gantt=tuple(rr_gantt),
    )

    priority_summary = SchedulingSummary(
        results=tuple(priority_results),
        gantt=tuple(priority_gantt),
    )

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

    print()
    print(report)
    print()


def run_menu() -> int:
    """Display the interactive ESINOS main menu."""

    while True:
        from esinos.ui.common.main_menu import show_main_menu
        if not show_main_menu():
            print()
            print("=" * 64)
            print("                         E S I N O S")
            print("          EDUCATIONAL OPERATING SYSTEM SIMULATOR")
            print("                    ESINOS - OS Simulator")
            print("=" * 64)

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
            print("=" * 64)

        try:
            choice = _esinos_prompt(input, print, 'brand', "Select an option: ").strip()

            if choice == "0":
                _esinos_feedback(input, print, 'info', "Exiting ESINOS.")
                return 0

            elif choice == "1":
                run_fcfs_demo()

            elif choice == "2":
                run_sjf_demo()

            elif choice in ("3", "5"):
                default = 3 if choice == "3" else 2

                prompt = (
                    "RR quantum [default 3]: "
                    if choice == "3"
                    else "Comparison RR quantum [default 2]: "
                )

                quantum_text = _esinos_prompt(input, print, 'brand', prompt).strip()

                try:
                    quantum = (
                        int(quantum_text)
                        if quantum_text
                        else default
                    )

                    if quantum <= 0:
                        raise ValueError

                except ValueError:
                    _esinos_feedback(input, print, 'warning',
                        "Invalid quantum. Enter a positive integer."
                    )
                    continue

                if choice == "3":
                    run_rr_demo(quantum)
                else:
                    run_four_way_comparison_demo(quantum)

            elif choice == "4":
                run_priority_demo()

            elif choice == "6":
                run_custom_scheduling()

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

            elif choice == "13":
                run_filesystem_menu()

            else:
                _esinos_feedback(input, print, 'warning', "Invalid option. Please try again.")

        except (EOFError, KeyboardInterrupt):
            _esinos_feedback(input, print, 'info', "\nExiting ESINOS.")
            return 0


# ==================================================
# COMMAND-LINE INTERFACE
# ==================================================

def main() -> int:
    """ESINOS application entry point."""

    parser = argparse.ArgumentParser(
        description="ESINOS - Educational OS Simulator"
    )

    demo_group = (
        parser.add_mutually_exclusive_group()
    )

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

    args = parser.parse_args()

    # ==========================================
    # VALIDATE QUANTUM USAGE
    # ==========================================

    if args.quantum is not None:

        if not (
            args.demo_rr
            or args.compare_all
        ):

            parser.error(
                "--quantum requires --demo-rr or --compare-all"
            )

        if args.quantum <= 0:

            parser.error(
                "--quantum must be a positive integer"
            )

    # ==========================================
    # DISPATCH EXECUTION MODES
    # ==========================================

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
            else 3
        )

        run_rr_demo(quantum)
        return 0

    if args.compare_all:

        quantum = (
            args.quantum
            if args.quantum is not None
            else 2
        )

        run_three_way_comparison_demo(
            quantum
        )

        return 0

    if args.demo_priority:

        run_priority_demo()
        return 0

    # Default execution mode
    return run_menu()


# ==================================================
# APPLICATION ENTRY POINT
# ==================================================

if __name__ == "__main__":

    raise SystemExit(main())
