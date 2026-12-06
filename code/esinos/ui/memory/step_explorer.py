
"""Read-only interactive exploration of ESINOS memory simulations.

The step explorer adapts previously recorded simulation results
into a common trace representation.

Supported simulations:

    - Page replacement: FIFO, LRU, and Optimal.
    - Virtual memory: demand paging and address translation.
    - TLB management: cache lookups, evictions, and invalidations.

Users can inspect individual accesses, compare memory states
before and after each step, review cumulative statistics,
and navigate through the complete execution trace.

No algorithm is rerun, and no simulation result is modified.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import cast

from rich import box
from rich.console import Console, Group, RenderableType
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)
from esinos.memory.tlb.tlb import TLBEntry
from esinos.memory.tlb.tlb_simulation import TLBSimulationResult
from esinos.memory.virtual.virtual_memory import MemoryAccessResult
from esinos.memory.virtual.virtual_memory_simulation import (
    VirtualMemorySimulation,
)
from esinos.ui.common.feedback import build_feedback
from esinos.ui.common.layout import metric_strip
from esinos.ui.common.navigation import breadcrumb, section_title
from esinos.ui.common.prompts import read_prompt


# ============================================================
# EXPLORER CONFIGURATION
# ============================================================

MAX_RENDER_WIDTH = 112
MAX_PROGRESS_WIDTH = 72

TraceStep = PageReplacementStep | MemoryAccessResult

SimulationResult = (
    PageReplacementResult
    | VirtualMemorySimulation
    | TLBSimulationResult
)

FrameSnapshot = tuple[int | None, ...]

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]


# ============================================================
# IMMUTABLE TRACE ADAPTER
# ============================================================


@dataclass(frozen=True, slots=True)
class SimulationTrace:
    """Common read-only representation of a recorded simulation.

    Attributes:
        title: Human-readable simulation description.
        steps: Ordered sequence of recorded simulation steps.
        frame_count: Number of physical memory frames.
        page_size: Page size in bytes, when address translation applies.
        tlb_enabled: Whether the trace includes TLB activity.
    """

    title: str
    steps: tuple[TraceStep, ...]
    frame_count: int
    page_size: int | None = None
    tlb_enabled: bool = False

    @property
    def total(self) -> int:
        """Return the total number of recorded steps."""
        return len(self.steps)


def make_trace(result: SimulationResult) -> SimulationTrace:
    """Adapt an existing simulation result without rerunning it.

    The original sequence of recorded steps is reused directly.

    Raises:
        TypeError: If the simulation result is unsupported.
    """
    if isinstance(result, PageReplacementResult):
        return SimulationTrace(
            title=f"{result.algorithm} Page Replacement",
            steps=result.steps,
            frame_count=result.frame_count,
        )

    if isinstance(result, TLBSimulationResult):
        return SimulationTrace(
            title=(
                f"RAM {result.memory.strategy}"
                f" / TLB {result.tlb_strategy}"
            ),
            steps=result.memory.accesses,
            frame_count=result.memory.frame_count,
            page_size=result.memory.page_size,
            tlb_enabled=True,
        )

    if isinstance(result, VirtualMemorySimulation):
        return SimulationTrace(
            title=f"{result.strategy} Virtual Memory",
            steps=result.accesses,
            frame_count=result.frame_count,
            page_size=result.page_size,
        )

    raise TypeError("Unsupported simulation result.")


# ============================================================
# STEP VALIDATION AND MEMORY SNAPSHOTS
# ============================================================


def _validate_index(
    trace: SimulationTrace,
    index: int,
) -> None:
    """Validate a zero-based step index."""
    if type(index) is not int:
        raise TypeError("Step index must be an integer.")

    if not 0 <= index < trace.total:
        raise IndexError("Step index out of range.")


def step_snapshot(
    trace: SimulationTrace,
    index: int,
) -> tuple[FrameSnapshot, FrameSnapshot]:
    """Return physical memory states before and after an access.

    The first access starts with empty physical memory.
    Subsequent accesses reuse the preceding recorded snapshot.
    """
    _validate_index(trace, index)

    step = trace.steps[index]

    before = (
        (None,) * trace.frame_count
        if index == 0
        else trace.steps[index - 1].frames
    )

    return before, step.frames


# ============================================================
# CUMULATIVE SIMULATION STATISTICS
# ============================================================


def cumulative_statistics(
    trace: SimulationTrace,
    index: int,
) -> dict[str, int]:
    """Calculate cumulative statistics through the selected step.

    Only accesses from the beginning of the simulation up to
    and including the selected index are considered.

    RAM replacements, TLB evictions, and TLB invalidations
    are counted independently.
    """
    _validate_index(trace, index)

    completed = trace.steps[: index + 1]

    accesses = len(completed)
    hits = sum(step.hit for step in completed)

    statistics = {
        "accesses": accesses,
        "hits": hits,
        "faults": accesses - hits,
        "replacements": sum(
            step.evicted_page is not None
            for step in completed
        ),
    }

    if trace.tlb_enabled:
        # TLB traces contain MemoryAccessResult objects.
        tlb_steps = cast(
            tuple[MemoryAccessResult, ...],
            completed,
        )

        statistics.update(
            {
                "tlb_hits": sum(
                    step.tlb_hit is True
                    for step in tlb_steps
                ),
                "tlb_misses": sum(
                    step.tlb_hit is False
                    for step in tlb_steps
                ),
                "tlb_evictions": sum(
                    step.tlb_evicted_entry is not None
                    for step in tlb_steps
                ),
                "tlb_invalidations": sum(
                    step.tlb_invalidated_entry is not None
                    for step in tlb_steps
                ),
            }
        )

    return statistics


# ============================================================
# SHARED TRACE UTILITIES
# ============================================================


def _page_and_frame(step: TraceStep) -> tuple[int, int]:
    """Extract the requested page and selected physical frame."""
    if isinstance(step, PageReplacementStep):
        return step.page, step.frame_number

    return (
        step.translation.page_number,
        step.translation.frame_number,
    )


def _page_label(page: int | None) -> str:
    """Format a page identifier or an unoccupied frame."""
    return "FREE" if page is None else f"P{page}"


def _entry_label(entry: TLBEntry) -> str:
    """Format a cached page-to-frame translation."""
    return f"P{entry.page_number}->F{entry.frame_number}"


def _cache_label(entries: Sequence[TLBEntry]) -> str:
    """Format cache entries in their recorded simulation order."""
    return (
        " | ".join(_entry_label(entry) for entry in entries)
        if entries
        else "EMPTY"
    )


def _table(*headers: str) -> Table:
    """Create a centered technical table with foldable columns."""
    table = Table(
        box=box.MINIMAL,
        expand=True,
        header_style="memory",
        border_style="border",
        padding=(0, 1),
    )

    for header in headers:
        table.add_column(
            header,
            justify="center",
            overflow="fold",
        )

    return table


# ============================================================
# MEMORY ACCESS EVENTS
# ============================================================


def build_step_events(step: TraceStep) -> Group:
    """Explain the events recorded during one memory access.

    The explanation distinguishes page hits, page faults,
    free-frame allocation, RAM replacement, TLB eviction,
    and TLB invalidation.

    Address translation details are included when available.
    """
    page, frame = _page_and_frame(step)

    events: list[Text] = []

    if isinstance(step, MemoryAccessResult):
        translation = step.translation

        events.append(
            Text(
                f"Logical address: {translation.logical_address}"
                f" / Page: {translation.page_number}"
                f" / Offset: {translation.offset}",
                style="memory",
            )
        )

        if step.tlb_hit is not None:
            events.append(
                Text(
                    "TLB HIT" if step.tlb_hit else "TLB MISS",
                    style=(
                        "success" if step.tlb_hit else "warning"
                    ),
                )
            )

    if step.hit:
        events.append(
            Text(
                f"PAGE HIT: P{page} is present in F{frame}.",
                style="success",
            )
        )

    else:
        events.append(
            Text("PAGE FAULT", style="error")
        )

        if step.evicted_page is None:
            events.append(
                Text(
                    f"Load P{page} into free F{frame}.",
                    style="memory",
                )
            )

        else:
            events.append(
                Text(
                    f"Evict P{step.evicted_page}; "
                    f"load P{page} into F{frame}.",
                    style="warning",
                )
            )

    # Cache invalidation and eviction are distinct events.
    if isinstance(step, MemoryAccessResult):
        if step.tlb_invalidated_entry is not None:
            events.append(
                Text(
                    "TLB invalidation: "
                    + _entry_label(step.tlb_invalidated_entry),
                    style="error",
                )
            )

        if step.tlb_evicted_entry is not None:
            events.append(
                Text(
                    "TLB eviction: "
                    + _entry_label(step.tlb_evicted_entry),
                    style="warning",
                )
            )

    return Group(*events)


# ============================================================
# PHYSICAL MEMORY TRANSITION
# ============================================================


def build_frame_transition(
    trace: SimulationTrace,
    index: int,
) -> Table:
    """Compare physical memory before and after the selected access.

    Updated frames and accessed resident frames are highlighted,
    while unchanged frames retain neutral styling.
    """
    before, after = step_snapshot(trace, index)

    _, selected_frame = _page_and_frame(
        trace.steps[index]
    )

    table = _table(
        "Frame",
        "Before",
        "After",
        "Change",
    )

    for frame, (old, new) in enumerate(zip(before, after)):
        selected = frame == selected_frame
        changed = old != new

        change = (
            "UPDATED"
            if changed
            else "ACCESSED"
            if selected
            else "-"
        )

        table.add_row(
            Text(
                f"F{frame}",
                style="memory" if selected else "muted",
            ),
            Text(
                _page_label(old),
                style="warning" if changed else "muted",
            ),
            Text(
                _page_label(new),
                style="success" if selected else "",
            ),
            Text(
                change,
                style="success" if selected else "muted",
            ),
        )

    return table


# ============================================================
# TLB CACHE TRANSITION
# ============================================================


def build_cache_transition(
    trace: SimulationTrace,
    index: int,
) -> Table:
    """Compare the TLB cache before and after the selected access.

    Cache entries retain their recorded simulation order.

    Raises:
        ValueError: If the selected trace has no TLB.
    """
    _validate_index(trace, index)

    if not trace.tlb_enabled:
        raise ValueError("Trace has no TLB.")

    steps = cast(
        tuple[MemoryAccessResult, ...],
        trace.steps,
    )

    # The cache is initially empty.
    before = (
        ()
        if index == 0
        else steps[index - 1].tlb_entries
    )

    after = steps[index].tlb_entries

    table = _table(
        "Cache State",
        "Entries in simulated order",
    )

    table.add_row(
        Text("Before"),
        Text(_cache_label(before)),
    )

    table.add_row(
        Text("After"),
        Text(
            _cache_label(after),
            style="memory",
        ),
    )

    return table


# ============================================================
# STEP DASHBOARD COMPONENTS
# ============================================================


def _build_progress(
    trace: SimulationTrace,
    index: int,
    width: int,
) -> Text:
    """Build the execution progress bar for the selected step.

    Integer arithmetic provides nearest-cell rounding.
    """
    bar_width = min(
        MAX_PROGRESS_WIDTH,
        width - 6,
    )

    filled = (
        2 * (index + 1) * bar_width + trace.total
    ) // (2 * trace.total)

    progress = Text(no_wrap=True)

    progress.append(
        "█" * filled,
        style="memory",
    )

    progress.append(
        "░" * (bar_width - filled),
        style="border",
    )

    return progress


def _build_translation_panel(
    step: MemoryAccessResult,
    page_size: int | None,
) -> Panel:
    """Display the recorded physical address and its calculation."""
    translation = step.translation

    return Panel(
        Group(
            Text(
                f"Physical address: {translation.physical_address}",
                style="success",
                justify="center",
            ),
            Text(
                f"{translation.frame_number} * {page_size}"
                f" + {translation.offset}"
                f" = {translation.physical_address}",
                justify="center",
            ),
        ),
        title=Text(
            "ADDRESS TRANSLATION",
            style="memory",
        ),
        border_style="border",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# COMPLETE STEP DASHBOARD
# ============================================================


def build_step_dashboard(
    trace: SimulationTrace,
    index: int,
    *,
    width: int = 100,
) -> Constrain:
    """Build the responsive dashboard for a recorded simulation step.

    The dashboard includes execution progress, access events,
    physical memory transitions, optional TLB transitions,
    address translation, cumulative statistics, and controls.
    """
    _validate_index(trace, index)

    width = min(width, MAX_RENDER_WIDTH)

    step = trace.steps[index]
    page, frame = _page_and_frame(step)
    stats = cumulative_statistics(trace, index)

    elements: list[RenderableType] = [
        breadcrumb(
            "Memory Management",
            "Step Explorer",
        ),
        Text(""),
        Text(trace.title, style="memory"),
        Text(
            f"STEP {index + 1:02} / {trace.total:02}",
            style="memory",
        ),
        _build_progress(trace, index, width),
        Text(""),
        metric_strip(
            [
                ("Requested Page", f"P{page}"),
                ("Physical Frame", f"F{frame}"),
                ("RAM Result", "HIT" if step.hit else "FAULT"),
            ],
            width=width,
            accent="memory",
        ),
        Text(""),
        section_title(
            "01 / ACCESS EVENTS",
            style="memory",
        ),
        build_step_events(step),
        Text(""),
        section_title(
            "02 / MEMORY BEFORE / AFTER",
            style="memory",
        ),
        build_frame_transition(trace, index),
        Text(""),
    ]

    # TLB-specific components are only shown for TLB traces.
    if trace.tlb_enabled:
        elements.extend(
            [
                section_title(
                    "03 / TLB BEFORE / AFTER",
                    style="memory",
                ),
                build_cache_transition(trace, index),
                Text(""),
            ]
        )

    # Address translation is unavailable in page replacement traces.
    if isinstance(step, MemoryAccessResult):
        elements.extend(
            [
                _build_translation_panel(
                    step,
                    trace.page_size,
                ),
                Text(""),
            ]
        )

    elements.extend(
        [
            section_title(
                "CUMULATIVE STATISTICS",
                style="memory",
            ),
            metric_strip(
                [
                    ("Accesses", str(stats["accesses"])),
                    ("RAM Hits", str(stats["hits"])),
                    ("Page Faults", str(stats["faults"])),
                    ("RAM Replacements", str(stats["replacements"])),
                ],
                width=width,
                accent="memory",
            ),
        ]
    )

    if trace.tlb_enabled:
        elements.extend(
            [
                Text(""),
                metric_strip(
                    [
                        ("TLB Hits", str(stats["tlb_hits"])),
                        ("TLB Misses", str(stats["tlb_misses"])),
                        ("TLB Evictions", str(stats["tlb_evictions"])),
                        ("Invalidations", str(stats["tlb_invalidations"])),
                    ],
                    width=width,
                    accent="memory",
                ),
            ]
        )

    elements.extend(
        [
            Text(""),
            Text(
                "[N] Next   [P] Previous   [R] Restart",
                style="memory",
            ),
            Text(
                "[G n] Go to   [A] All steps   [0] Back",
                style="memory",
            ),
            Text(
                "Read-only trace. No simulation is rerun.",
                style="muted",
            ),
        ]
    )

    return Constrain(
        Group(*elements),
        width=width,
    )


# ============================================================
# COMPLETE TRACE OVERVIEW
# ============================================================


def _build_step_details(
    step: TraceStep,
    frame: int,
    *,
    tlb_enabled: bool,
) -> Text:
    """Build the multiline details for one trace overview row."""
    details = Text()

    details.append(
        "RAM HIT" if step.hit else "PAGE FAULT",
        style="success" if step.hit else "error",
    )

    details.append(
        f" / F{frame}\n"
        "Frames: ["
        + ", ".join(
            _page_label(page)
            for page in step.frames
        )
        + "]"
    )

    if step.evicted_page is not None:
        details.append(
            f"\nRAM victim: P{step.evicted_page}",
            style="warning",
        )

    if isinstance(step, MemoryAccessResult):
        translation = step.translation

        details.append(
            f"\nLA {translation.logical_address}"
            f" / Offset {translation.offset}"
            f" / PA {translation.physical_address}"
        )

    if tlb_enabled:
        access = cast(MemoryAccessResult, step)

        details.append(
            "\nTLB HIT" if access.tlb_hit else "\nTLB MISS",
            style="success" if access.tlb_hit else "warning",
        )

        details.append(
            "\nCache: "
            + _cache_label(access.tlb_entries)
        )

        if access.tlb_evicted_entry is not None:
            details.append(
                "\nEvicted: "
                + _entry_label(access.tlb_evicted_entry),
                style="warning",
            )

        if access.tlb_invalidated_entry is not None:
            details.append(
                "\nInvalidated: "
                + _entry_label(access.tlb_invalidated_entry),
                style="error",
            )

    return details


def build_trace_overview(
    trace: SimulationTrace,
    *,
    width: int = 100,
) -> Constrain:
    """Display every recorded step without changing the active cursor.

    Each row includes the access outcome, physical frame state,
    optional address translation, and optional TLB events.
    """
    table = _table(
        "Step",
        "Page",
        "Access details",
    )

    for index, step in enumerate(trace.steps, start=1):
        page, frame = _page_and_frame(step)

        table.add_row(
            Text(str(index)),
            Text(f"P{page}"),
            _build_step_details(
                step,
                frame,
                tlb_enabled=trace.tlb_enabled,
            ),
        )

    return Constrain(
        Group(
            Text("COMPLETE TRACE", style="memory"),
            Text(trace.title, style="muted"),
            Text(""),
            table,
            Text(""),
            Text(
                "Use N, P, R, G n or 0 to continue.",
                style="memory",
            ),
        ),
        width=min(width, MAX_RENDER_WIDTH),
    )


# ============================================================
# INTERACTIVE SESSION CONTROLLER
# ============================================================


def run_step_explorer(
    result: SimulationResult,
    *,
    console: Console,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run an interactive read-only simulation exploration session.

    Available commands:

        N: Move to the next step.
        P: Move to the previous step.
        R: Restart from the first step.
        G n: Jump to a specific one-based step number.
        A: Display the complete trace.
        0: Return to the current laboratory.

    Invalid commands do not change the active step.

    EOFError and KeyboardInterrupt deliberately propagate
    to the laboratory-level exception handlers.
    """
    trace = make_trace(result)

    width = min(console.width, MAX_RENDER_WIDTH)

    def notify(
        message: str,
        level: str = "info",
    ) -> None:
        """Display feedback within the active explorer console."""
        console.print(
            build_feedback(message, level=level),
            width=width,
        )

    if not trace.total:
        notify(
            "No simulation steps available.",
            "warning",
        )
        return

    index = 0
    redraw = True

    while True:
        # Redraw only after commands that change or restart the cursor.
        if redraw:
            console.print()

            console.print(
                build_step_dashboard(
                    trace,
                    index,
                    width=width,
                ),
                width=width,
            )

            console.print()

        redraw = False

        command = read_prompt(
            input_fn,
            output_fn,
            "memory",
            "Step command: ",
        ).strip().lower()

        if command == "0":
            notify("Returning to laboratory.")
            return

        elif command == "n":
            if index + 1 == trace.total:
                notify(
                    "Already at the last step.",
                    "warning",
                )

            else:
                index += 1
                redraw = True

        elif command == "p":
            if index == 0:
                notify(
                    "Already at the first step.",
                    "warning",
                )

            else:
                index -= 1
                redraw = True

        elif command == "r":
            index = 0
            redraw = True

        elif command == "a":
            # Display the complete trace without moving the cursor.
            console.print()

            console.print(
                build_trace_overview(
                    trace,
                    width=width,
                ),
                width=width,
            )

        elif command.startswith("g"):
            parts = command.split()

            try:
                if len(parts) != 2 or parts[0] != "g":
                    raise ValueError

                destination = int(parts[1])

                if not 1 <= destination <= trace.total:
                    raise ValueError

            except ValueError:
                notify(
                    f"Use G followed by a step from 1 "
                    f"to {trace.total}.",
                    "warning",
                )

            else:
                # Convert the user-facing step number to a list index.
                index = destination - 1
                redraw = True

        else:
            notify(
                "Invalid step command. Try N, P, R, G n, A or 0.",
                "warning",
            )
