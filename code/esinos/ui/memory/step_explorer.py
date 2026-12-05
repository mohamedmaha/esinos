"""Read-only interactive exploration of memory simulations."""

from dataclasses import dataclass

from rich import box
from rich.console import Group
from rich.constrain import Constrain
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)

from esinos.memory.virtual.virtual_memory import (
    MemoryAccessResult,
)

from esinos.memory.virtual.virtual_memory_simulation import (
    VirtualMemorySimulation,
)

from esinos.memory.tlb.tlb_simulation import (
    TLBSimulationResult,
)

from esinos.ui.common.layout import metric_strip

from esinos.ui.common.navigation import (
    breadcrumb,
    section_title,
)

from esinos.ui.common.prompts import read_prompt
from esinos.ui.common.feedback import build_feedback


# ==================================================
# IMMUTABLE TRACE ADAPTER
# ==================================================

@dataclass(frozen=True, slots=True)
class SimulationTrace:

    title: str

    steps: tuple[PageReplacementStep | MemoryAccessResult, ...]

    frame_count: int

    page_size: int | None = None

    tlb_enabled: bool = False

    @property
    def total(self):

        return len(self.steps)


def make_trace(result):
    """Adapt existing results without executing an algorithm."""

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


# ==================================================
# STEP STATE AND STATISTICS
# ==================================================

def _validate_index(trace, index):

    if type(index) is not int:
        raise TypeError("Step index must be an integer.")

    if not 0 <= index < trace.total:
        raise IndexError("Step index out of range.")


def step_snapshot(trace, index):

    _validate_index(trace, index)

    step = trace.steps[index]

    before = (
        (None,) * trace.frame_count
        if index == 0
        else trace.steps[index - 1].frames
    )

    return before, step.frames


def cumulative_statistics(trace, index):

    _validate_index(trace, index)

    completed = trace.steps[:index + 1]

    hits = sum(step.hit for step in completed)

    statistics = {
        "accesses": len(completed),
        "hits": hits,
        "faults": len(completed) - hits,
        "replacements": sum(
            step.evicted_page is not None
            for step in completed
        ),
    }

    if trace.tlb_enabled:

        statistics.update({
            "tlb_hits": sum(
                step.tlb_hit is True
                for step in completed
            ),
            "tlb_misses": sum(
                step.tlb_hit is False
                for step in completed
            ),
            "tlb_evictions": sum(
                step.tlb_evicted_entry is not None
                for step in completed
            ),
            "tlb_invalidations": sum(
                step.tlb_invalidated_entry is not None
                for step in completed
            ),
        })

    return statistics


def _page_and_frame(step):

    if isinstance(step, PageReplacementStep):
        return step.page, step.frame_number

    return (
        step.translation.page_number,
        step.translation.frame_number,
    )


def _page_label(page):

    return "FREE" if page is None else f"P{page}"


def _entry_label(entry):

    return f"P{entry.page_number}->F{entry.frame_number}"


def _cache_label(entries):

    return (
        " | ".join(_entry_label(e) for e in entries)
        if entries
        else "EMPTY"
    )


def _table(*headers):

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


# ==================================================
# EVENT EXPLANATION
# ==================================================

def build_step_events(step):

    page, frame = _page_and_frame(step)

    events = []

    if isinstance(step, MemoryAccessResult):

        t = step.translation

        events.append(
            Text(
                f"Logical address: {t.logical_address}"
                f" / Page: {t.page_number}"
                f" / Offset: {t.offset}",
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


# ==================================================
# BEFORE / AFTER MEMORY STATE
# ==================================================

def build_frame_transition(trace, index):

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

    for frame, (old, new) in enumerate(
        zip(before, after)
    ):

        selected = frame == selected_frame

        changed = old != new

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
                "UPDATED" if changed
                else "ACCESSED" if selected
                else "-",
                style="success" if selected else "muted",
            ),
        )

    return table


# ==================================================
# TLB BEFORE / AFTER STATE
# ==================================================

def build_cache_transition(trace, index):

    _validate_index(trace, index)

    if not trace.tlb_enabled:
        raise ValueError("Trace has no TLB.")

    before = (
        ()
        if index == 0
        else trace.steps[index - 1].tlb_entries
    )

    after = trace.steps[index].tlb_entries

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


# ==================================================
# COMPLETE STEP DASHBOARD
# ==================================================

def build_step_dashboard(trace, index, *, width=100):

    _validate_index(trace, index)

    width = min(width, 112)

    step = trace.steps[index]

    page, frame = _page_and_frame(step)

    stats = cumulative_statistics(trace, index)

    bar_width = min(72, width - 6)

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

    elements = [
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
        progress,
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

    if trace.tlb_enabled:

        elements.extend([
            section_title(
                "03 / TLB BEFORE / AFTER",
                style="memory",
            ),
            build_cache_transition(trace, index),
            Text(""),
        ])

    if isinstance(step, MemoryAccessResult):

        t = step.translation

        elements.extend([
            Panel(
                Group(
                    Text(
                        f"Physical address: {t.physical_address}",
                        style="success",
                        justify="center",
                    ),
                    Text(
                        f"{t.frame_number} * {trace.page_size}"
                        f" + {t.offset} = {t.physical_address}",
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
            ),
            Text(""),
        ])

    elements.extend([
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
    ])

    if trace.tlb_enabled:

        elements.extend([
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
        ])

    elements.extend([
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
    ])

    return Constrain(
        Group(*elements),
        width=width,
    )


# ==================================================
# COMPLETE TRACE OVERVIEW
# ==================================================

def build_trace_overview(trace, *, width=100):

    table = _table(
        "Step",
        "Page",
        "Access details",
    )

    for index, step in enumerate(trace.steps):

        page, frame = _page_and_frame(step)

        details = Text()

        details.append(
            "RAM HIT" if step.hit else "PAGE FAULT",
            style="success" if step.hit else "error",
        )

        details.append(
            f" / F{frame}\n"
            "Frames: ["
            + ", ".join(
                _page_label(p)
                for p in step.frames
            )
            + "]"
        )

        if step.evicted_page is not None:

            details.append(
                f"\nRAM victim: P{step.evicted_page}",
                style="warning",
            )

        if isinstance(step, MemoryAccessResult):

            t = step.translation

            details.append(
                f"\nLA {t.logical_address}"
                f" / Offset {t.offset}"
                f" / PA {t.physical_address}"
            )

        if trace.tlb_enabled:

            details.append(
                "\nTLB HIT" if step.tlb_hit else "\nTLB MISS",
                style="success" if step.tlb_hit else "warning",
            )

            details.append(
                "\nCache: "
                + _cache_label(step.tlb_entries)
            )

            if step.tlb_evicted_entry is not None:

                details.append(
                    "\nEvicted: "
                    + _entry_label(step.tlb_evicted_entry),
                    style="warning",
                )

            if step.tlb_invalidated_entry is not None:

                details.append(
                    "\nInvalidated: "
                    + _entry_label(step.tlb_invalidated_entry),
                    style="error",
                )

        table.add_row(
            Text(str(index + 1)),
            Text(f"P{page}"),
            details,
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
        width=min(width, 112),
    )


# ==================================================
# INTERACTIVE SESSION CONTROLLER
# ==================================================

def run_step_explorer(
    result,
    *,
    console,
    input_fn=input,
    output_fn=print,
):

    trace = make_trace(result)

    width = min(console.width, 112)

    def notify(message, level="info"):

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

                index = destination - 1
                redraw = True

        else:

            notify(
                "Invalid step command. Try N, P, R, G n, A or 0.",
                "warning",
            )

    # EOFError and KeyboardInterrupt deliberately propagate
    # to the existing laboratory-level exception handlers.
