
"""Adaptive visual CPU execution timelines for ESINOS.

This module renders proportional Gantt charts using Rich,
with consistent process colors, aligned time boundaries,
and exact execution interval details.

Two visualization formats are supported:

    - The legacy execution timeline.
    - The modern report timeline with a shared alignment grid.

Short execution intervals may fall below the graphical
resolution of the terminal. Their exact timing information
remains available in the corresponding text or table.

All visualization operations are read-only and do not modify
CPU scheduling results.
"""

from collections.abc import Mapping, Sequence

from rich import box
from rich.cells import cell_len
from rich.console import Group
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text

from esinos.scheduling.models.result import GanttSegment
from esinos.scheduling.models.summary import SchedulingSummary
from esinos.ui.common.console import create_console
from esinos.ui.common.layout import (
    metric_strip,
    process_palette,
    supports_visuals,
)
from esinos.ui.common.navigation import section_title


# ============================================================
# VISUAL CONFIGURATION
# ============================================================

IDLE_COLOR = "#94A3B8"
LABEL_COLOR = "#0B1019"

MIN_LEGACY_CONSOLE_WIDTH = 40
MIN_LEGACY_CHART_WIDTH = 48
MAX_LEGACY_CHART_WIDTH = 96

MIN_REPORT_CHART_WIDTH = 12
MAX_REPORT_CHART_WIDTH = 100


# ============================================================
# PROPORTIONAL TIME SCALING
# ============================================================


def scaled_position(
    time: int,
    total: int,
    width: int,
) -> int:
    """Map a simulated time boundary to a terminal cell.

    Integer arithmetic provides nearest-integer rounding
    without introducing floating-point precision errors.

    The resulting position is between zero and width.
    """
    if total <= 0 or width < 1:
        raise ValueError("Invalid timeline dimensions.")

    if not 0 <= time <= total:
        raise ValueError("Time is outside the timeline.")

    return (2 * time * width + total) // (2 * total)


def timeline_boundaries(
    summary: SchedulingSummary,
    width: int,
) -> list[int]:
    """Return proportional boundaries for all execution intervals.

    Every segment is mapped onto the same time scale.
    The final boundary represents the complete chart width.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    if width < 1:
        raise ValueError("Width must be positive.")

    total = summary.makespan

    return [
        scaled_position(
            segment.start,
            total,
            width,
        )
        for segment in summary.gantt
    ] + [width]


# ============================================================
# PROCESS COLORS AND DISPLAY LABELS
# ============================================================


def timeline_palette(
    summary: SchedulingSummary,
) -> dict[str, str]:
    """Assign deterministic colors to process identifiers.

    Sorting process identifiers keeps color assignments
    consistent across algorithms using the same workload.
    """
    return process_palette(
        sorted(result.pid for result in summary.results)
    )


def segment_color(
    segment: GanttSegment,
    palette: Mapping[str, str],
) -> str:
    """Return the color of a process or idle execution interval."""
    if segment.pid is None:
        return IDLE_COLOR

    return palette[segment.pid]


def safe_label(value: object) -> str:
    """Replace non-printable characters in displayed identifiers.

    Sanitization affects only the rendered label.
    The original process identifier remains unchanged.
    """
    return "".join(
        character if character.isprintable() else "?"
        for character in str(value)
    )


# ============================================================
# LEGACY PROPORTIONAL TIMELINE BAR
# ============================================================


def build_timeline_bar(
    summary: SchedulingSummary,
    width: int,
    palette: Mapping[str, str] | None = None,
) -> Text:
    """Render the legacy single-row proportional execution bar.

    Labels are displayed only when the corresponding segment
    contains sufficient terminal cells.

    Intervals below graphical resolution are omitted from
    the bar but remain available in the exact interval table.
    """
    if palette is None:
        palette = timeline_palette(summary)

    boundaries = timeline_boundaries(summary, width)

    bar = Text(
        no_wrap=True,
        overflow="crop",
    )

    for index, segment in enumerate(summary.gantt):
        length = boundaries[index + 1] - boundaries[index]

        if length == 0:
            continue

        color = segment_color(segment, palette)
        label = safe_label(segment.label)

        # Unicode labels may occupy multiple terminal cells.
        label_width = cell_len(label)

        if label_width + 2 <= length:
            left = (length - label_width) // 2
            right = length - label_width - left

            bar.append("█" * left, style=color)

            bar.append(
                label,
                style=Style(
                    color=LABEL_COLOR,
                    bgcolor=color,
                    bold=True,
                ),
            )

            bar.append("█" * right, style=color)

        else:
            symbol = "░" if segment.pid is None else "█"

            bar.append(
                symbol * length,
                style=color,
            )

    return bar


# ============================================================
# LEGACY TIME AXIS
# ============================================================


def build_time_axis(
    summary: SchedulingSummary,
    width: int,
) -> Text:
    """Build the legacy time axis without overlapping timestamps.

    The initial and final times are prioritized.
    Intermediate timestamps are displayed only when enough
    space is available.
    """
    if width < 1:
        raise ValueError("Width must be positive.")

    final = str(summary.makespan)

    if len(final) + 2 > width:
        return Text(
            f"0 -> {final}",
            style="muted",
        )

    axis = [" "] * width

    final_start = width - len(final)

    axis[0] = "0"
    axis[final_start:] = list(final)

    next_free = 2

    for segment in summary.gantt[1:]:
        position = scaled_position(
            segment.start,
            summary.makespan,
            width,
        )

        label = str(segment.start)
        end = position + len(label)

        # Keep intermediate timestamps separated from each other
        # and from the final completion time.
        if position < next_free or end >= final_start:
            continue

        axis[position:end] = list(label)

        next_free = end + 1

    return Text(
        "".join(axis),
        style="muted",
        no_wrap=True,
        overflow="crop",
    )


# ============================================================
# PROCESS COLOR LEGEND
# ============================================================


def build_legend(
    summary: SchedulingSummary,
    palette: Mapping[str, str] | None = None,
) -> Text:
    """Explain process colors and idle intervals."""
    if palette is None:
        palette = timeline_palette(summary)

    legend = Text()

    for pid, color in palette.items():
        if legend:
            legend.append("   ")

        legend.append("■ ", style=color)
        legend.append(safe_label(pid), style=color)

    if summary.cpu_idle_time:
        legend.append("   ")
        legend.append("░ IDLE", style=IDLE_COLOR)

    return legend


# ============================================================
# EXACT EXECUTION INTERVAL TABLE
# ============================================================


def build_interval_table(
    summary: SchedulingSummary,
    palette: Mapping[str, str] | None = None,
) -> Table:
    """Display every execution interval with exact timing values.

    Unlike the proportional chart, this table preserves every
    interval regardless of its duration or display resolution.
    """
    if palette is None:
        palette = timeline_palette(summary)

    table = Table(
        box=box.SIMPLE,
        header_style="cpu",
        expand=True,
        pad_edge=False,
        padding=(0, 1),
    )

    table.add_column("#", justify="right")
    table.add_column("Process")
    table.add_column("Start", justify="right")
    table.add_column("End", justify="right")
    table.add_column("Duration", justify="right")

    for index, segment in enumerate(summary.gantt, start=1):
        table.add_row(
            Text(f"{index:02}", style="muted"),
            Text(
                safe_label(segment.label),
                style=segment_color(segment, palette),
            ),
            Text(str(segment.start)),
            Text(str(segment.end)),
            Text(str(segment.duration)),
        )

    return table


# ============================================================
# LEGACY TIMELINE PANEL
# ============================================================


def _build_legacy_chart(
    summary: SchedulingSummary,
    width: int,
    palette: Mapping[str, str],
) -> Panel:
    """Build the legacy proportional timeline panel."""
    chart_width = min(
        MAX_LEGACY_CHART_WIDTH,
        width - 4,
    )

    boundaries = timeline_boundaries(
        summary,
        chart_width,
    )

    hidden = sum(
        start == end
        for start, end in zip(
            boundaries,
            boundaries[1:],
        )
    )

    chart_elements = [
        build_timeline_bar(
            summary,
            chart_width,
            palette,
        ),
        build_time_axis(
            summary,
            chart_width,
        ),
        Text(""),
        build_legend(summary, palette),
        Text(
            "Scale: "
            f"{summary.makespan} time units "
            f"/ {chart_width} cells",
            style="muted",
        ),
    ]

    if hidden:
        chart_elements.append(
            Text(
                f"{hidden} short interval(s) below "
                "display resolution. See exact table.",
                style="warning",
            )
        )

    return Panel(
        Group(*chart_elements),
        title=Text(
            "CPU EXECUTION TIMELINE",
            style="cpu",
        ),
        title_align="left",
        border_style="cpu",
        box=box.ROUNDED,
        padding=(0, 1),
    )


# ============================================================
# COMPLETE LEGACY EXECUTION TIMELINE
# ============================================================


def build_execution_timeline(
    summary: SchedulingSummary,
    *,
    width: int = 100,
) -> Group:
    """Build the legacy responsive CPU execution dashboard.

    The proportional chart is displayed only when the terminal
    is sufficiently wide.

    CPU metrics and exact execution intervals remain available
    at smaller widths.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    palette = timeline_palette(summary)

    elements = [
        metric_strip(
            [
                ("CPU Busy", summary.cpu_busy_time),
                ("CPU Idle", summary.cpu_idle_time),
                ("Makespan", summary.makespan),
            ],
            width=width,
            accent="cpu",
        )
    ]

    if width >= MIN_LEGACY_CHART_WIDTH:
        elements.append(
            _build_legacy_chart(
                summary,
                width,
                palette,
            )
        )

    elements.extend(
        [
            section_title(
                "EXECUTION INTERVALS",
                style="cpu",
            ),
            build_interval_table(
                summary,
                palette,
            ),
        ]
    )

    return Group(*elements)


# ============================================================
# LEGACY REPORT INTEGRATION
# ============================================================


def show_execution_timeline(
    summary: SchedulingSummary,
    report: str,
) -> bool:
    """Replace the Gantt section of a legacy report in Rich mode.

    The original report remains unchanged when visual rendering
    is unavailable or its expected section markers are missing.

    Returns:
        True if the visual report was displayed.
        False if the caller must display the original report.
    """
    if not supports_visuals():
        return False

    console = create_console()

    if console.width < MIN_LEGACY_CONSOLE_WIDTH:
        return False

    before, marker, remaining = report.partition(
        "\n\nCPU GANTT\n"
    )

    if not marker:
        return False

    _, marker, statistics = remaining.partition(
        "\n\nSCHEDULING SUMMARY\n"
    )

    if not marker:
        return False

    console.print(Text(before))
    console.print()

    console.print(
        build_execution_timeline(
            summary,
            width=console.width,
        )
    )

    console.print()

    console.print(
        Text("SCHEDULING SUMMARY\n" + statistics)
    )

    return True


# ============================================================
# MODERN SHARED-GRID TIME AXIS
# ============================================================


def _build_aligned_time_axis(
    summary: SchedulingSummary,
    boundaries: Sequence[int],
    chart_width: int,
) -> Text:
    """Build the centered time axis of the modern timeline.

    The axis includes one additional cell for the initial
    boundary separator.

    Intermediate timestamps are centered on their respective
    boundaries whenever sufficient space is available.
    """
    axis = [" "] * (chart_width + 1)

    final = str(summary.makespan)

    if len(final) + 2 > len(axis):
        return Text(
            f"0 - {final}",
            style="muted",
        )

    final_start = len(axis) - len(final)

    axis[0] = "0"
    axis[final_start:] = list(final)

    next_free = 2

    for index, segment in enumerate(summary.gantt[1:], start=1):
        position = boundaries[index]
        timestamp = str(segment.start)

        start = position - len(timestamp) // 2
        end = start + len(timestamp)

        # Preserve readability by skipping overlapping timestamps.
        if start < next_free or end >= final_start:
            continue

        axis[start:end] = list(timestamp)

        next_free = end + 1

    return Text(
        "".join(axis),
        style="muted",
        no_wrap=True,
        overflow="crop",
    )


# ============================================================
# MODERN SHARED-GRID TIMELINE ROWS
# ============================================================


def _build_report_rows(
    summary: SchedulingSummary,
    boundaries: Sequence[int],
    palette: Mapping[str, str],
) -> tuple[Text, Text, Text, int]:
    """Build the aligned graphical and exact execution rows.

    Both graphical rows use the same boundary positions.

    One cell is reserved for each visible interval's ending
    separator. Intervals occupying zero or one cell cannot
    display a meaningful graphical interior.

    Exact timing information is preserved for every interval,
    including those below graphical resolution.
    """
    top = Text(no_wrap=True, overflow="crop")
    labels = Text(no_wrap=True, overflow="crop")
    exact = Text()

    top.append("│", style="muted")
    labels.append("│", style="muted")

    hidden = 0

    for index, segment in enumerate(summary.gantt):
        color = segment_color(segment, palette)
        label = safe_label(segment.label)

        length = boundaries[index + 1] - boundaries[index]

        # Record exact timing before any graphical filtering.
        if index:
            exact.append("  |  ", style="muted")

        exact.append(label, style=color)

        exact.append(
            f" {segment.start}-{segment.end}",
            style="muted",
        )

        if length == 0:
            hidden += 1
            continue

        # Reserve one cell for the next boundary separator.
        interior = length - 1

        if interior == 0:
            hidden += 1

        fill = Style(
            color=color,
            bgcolor=color,
        )

        foreground = Style(
            color=LABEL_COLOR,
            bgcolor=color,
            bold=True,
        )

        top.append(
            "█" * interior,
            style=fill,
        )

        label_width = cell_len(label)

        if label_width <= interior:
            left = (interior - label_width) // 2
            right = interior - label_width - left

            labels.append(
                " " * left + label + " " * right,
                style=foreground,
            )

        else:
            labels.append(
                " " * interior,
                style=foreground,
            )

        # Both rows place their separators on the same grid.
        top.append("│", style="muted")
        labels.append("│", style="muted")

    return top, labels, exact, hidden


# ============================================================
# COMPLETE MODERN REPORT TIMELINE
# ============================================================


def build_report_timeline(
    summary: SchedulingSummary,
    *,
    width: int = 100,
) -> Panel | Table:
    """Render the modern CPU timeline on a shared alignment grid.

    The report combines proportional execution bars, centered
    process labels, aligned timestamps, and exact intervals.

    When the available chart width is too small, an exact
    execution interval table is returned instead.
    """
    from esinos.ui.common.components import make_panel

    palette = timeline_palette(summary)

    chart_width = min(
        MAX_REPORT_CHART_WIDTH,
        width - 7,
    )

    if chart_width < MIN_REPORT_CHART_WIDTH:
        return build_interval_table(
            summary,
            palette,
        )

    boundaries = timeline_boundaries(
        summary,
        chart_width,
    )

    top, labels, exact, hidden = _build_report_rows(
        summary,
        boundaries,
        palette,
    )

    time_axis = _build_aligned_time_axis(
        summary,
        boundaries,
        chart_width,
    )

    content = [
        top,
        labels,
        time_axis,
        Text(""),
        exact,
    ]

    if hidden:
        content.append(
            Text(
                f"{hidden} short interval(s) below "
                "chart resolution; exact times shown above.",
                style="warning",
            )
        )

    return make_panel(
        "01 / CPU EXECUTION TIMELINE",
        Group(*content),
        style="cpu",
    )
