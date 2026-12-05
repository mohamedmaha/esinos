"""Adaptive visual CPU execution timeline."""

from rich import box
from rich.cells import cell_len
from rich.console import Group
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text

from esinos.scheduling.models.summary import SchedulingSummary

from esinos.ui.common.console import create_console

from esinos.ui.common.layout import (
    process_palette,
    supports_visuals,
    metric_strip,
)

from esinos.ui.common.navigation import section_title


IDLE_COLOR = "#94A3B8"
LABEL_COLOR = "#0B1019"


# --------------------------------------------------
# PROPORTIONAL SCALING
# --------------------------------------------------

def scaled_position(time, total, width):
    """Map a time boundary to a terminal cell."""

    if total <= 0 or width < 1:
        raise ValueError("Invalid timeline dimensions.")

    if not 0 <= time <= total:
        raise ValueError("Time is outside the timeline.")

    return (2 * time * width + total) // (2 * total)


def timeline_boundaries(summary, width):
    """Return proportional execution boundaries."""

    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    if width < 1:
        raise ValueError("Width must be positive.")

    return [
        scaled_position(
            segment.start,
            summary.makespan,
            width,
        )
        for segment in summary.gantt
    ] + [width]


# --------------------------------------------------
# PROCESS COLOR SYSTEM
# --------------------------------------------------

def timeline_palette(summary):
    """Assign colors consistently across algorithms."""

    return process_palette(
        sorted(result.pid for result in summary.results)
    )


def segment_color(segment, palette):
    """Resolve a process or idle interval color."""

    if segment.pid is None:
        return IDLE_COLOR

    return palette[segment.pid]


def safe_label(value):
    """Keep displayed identifiers printable."""

    return "".join(
        character if character.isprintable() else "?"
        for character in str(value)
    )


# --------------------------------------------------
# TIMELINE BAR
# --------------------------------------------------

def build_timeline_bar(summary, width, palette=None):
    """Render the proportional CPU execution bar."""

    if palette is None:
        palette = timeline_palette(summary)

    boundaries = timeline_boundaries(
        summary,
        width,
    )

    bar = Text(
        no_wrap=True,
        overflow="crop",
    )

    for index, segment in enumerate(summary.gantt):

        length = (
            boundaries[index + 1]
            - boundaries[index]
        )

        if length == 0:
            continue

        color = segment_color(segment, palette)

        label = safe_label(segment.label)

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


# --------------------------------------------------
# TIME AXIS
# --------------------------------------------------

def build_time_axis(summary, width):
    """Build readable timestamps without overlapping."""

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

        if position < next_free:
            continue

        if position + len(label) >= final_start:
            continue

        axis[
            position:position + len(label)
        ] = list(label)

        next_free = position + len(label) + 1

    return Text(
        "".join(axis),
        style="muted",
        no_wrap=True,
        overflow="crop",
    )


# --------------------------------------------------
# PROCESS LEGEND
# --------------------------------------------------

def build_legend(summary, palette=None):
    """Explain the colors used in the timeline."""

    if palette is None:
        palette = timeline_palette(summary)

    legend = Text()

    for pid, color in palette.items():

        if legend:
            legend.append("   ")

        legend.append("■ ", style=color)

        legend.append(
            safe_label(pid),
            style=color,
        )

    if summary.cpu_idle_time:

        legend.append("   ")

        legend.append(
            "░ IDLE",
            style=IDLE_COLOR,
        )

    return legend


# --------------------------------------------------
# EXACT EXECUTION DETAILS
# --------------------------------------------------

def build_interval_table(summary, palette=None):
    """Display every execution interval exactly."""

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

    for index, segment in enumerate(
        summary.gantt,
        start=1,
    ):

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


# --------------------------------------------------
# COMPLETE VISUAL TIMELINE
# --------------------------------------------------

def build_execution_timeline(
    summary,
    *,
    width=100,
):
    """Build a responsive CPU timeline dashboard."""

    if not isinstance(summary, SchedulingSummary):
        raise TypeError("Invalid scheduling summary.")

    palette = timeline_palette(summary)

    elements = []

    elements.append(
        metric_strip(
            [
                ("CPU Busy", summary.cpu_busy_time),
                ("CPU Idle", summary.cpu_idle_time),
                ("Makespan", summary.makespan),
            ],
            width=width,
            accent="cpu",
        )
    )

    if width >= 48:

        chart_width = min(96, width - 4)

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

        elements.append(
            Panel(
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
        )

    elements.append(
        section_title(
            "EXECUTION INTERVALS",
            style="cpu",
        )
    )

    elements.append(
        build_interval_table(
            summary,
            palette,
        )
    )

    return Group(*elements)


# --------------------------------------------------
# LEGACY REPORT INTEGRATION
# --------------------------------------------------

def show_execution_timeline(summary, report):
    """Replace only the Gantt section in Rich mode.

    Keep the original report unchanged in plain mode.
    Return False when the caller must print the
    original text report.
    """

    if not supports_visuals():
        return False

    console = create_console()

    if console.width < 40:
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



def build_report_timeline(summary, *, width=100):
    """Render the CPU timeline on a shared alignment grid."""

    from esinos.ui.common.components import make_panel

    palette = timeline_palette(summary)

    chart_width = min(100, width - 7)

    if chart_width < 12:
        return build_interval_table(summary, palette)

    boundaries = timeline_boundaries(
        summary,
        chart_width,
    )

    top = Text(no_wrap=True, overflow="crop")
    labels = Text(no_wrap=True, overflow="crop")
    exact = Text()

    # All rows share the same boundary columns.

    top.append("│", style="muted")
    labels.append("│", style="muted")

    hidden = 0

    for index, segment in enumerate(summary.gantt):

        color = segment_color(segment, palette)
        label = safe_label(segment.label)

        start = boundaries[index]
        end = boundaries[index + 1]

        length = end - start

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

        # Reserve one cell for the next boundary.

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

        # The separator occupies the exact same
        # column in both rows.

        top.append("│", style="muted")
        labels.append("│", style="muted")

    # ----------------------------------------------
    # ALIGNED TIME AXIS
    # ----------------------------------------------

    axis = [" "] * (chart_width + 1)

    final = str(summary.makespan)

    if len(final) + 2 <= len(axis):

        final_start = len(axis) - len(final)

        axis[0] = "0"
        axis[final_start:] = list(final)

        next_free = 2

        for index, segment in enumerate(summary.gantt[1:], 1):

            position = boundaries[index]
            timestamp = str(segment.start)

            start = position - len(timestamp) // 2
            end = start + len(timestamp)

            if start < next_free:
                continue

            if end >= final_start:
                continue

            axis[start:end] = list(timestamp)

            next_free = end + 1

        time_axis = Text(
            "".join(axis),
            style="muted",
            no_wrap=True,
            overflow="crop",
        )

    else:

        time_axis = Text(
            f"0 - {final}",
            style="muted",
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
