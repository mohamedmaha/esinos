
"""Plain-text CPU scheduling Gantt charts for ESINOS.

This module converts validated scheduling summaries into
formatted execution timelines.

Each segment represents a process execution interval or an
idle CPU period. Segment widths reflect their durations,
with additional space when required for readable labels
and timestamps.

Rendering is read-only and does not modify scheduling results.
"""

from esinos.scheduling.models.summary import SchedulingSummary


def render_gantt(
    summary: SchedulingSummary,
    unit_width: int = 4,
) -> str:
    """Render a scheduling Gantt chart as plain text.

    Segment widths are determined by their execution durations
    and the space required for labels and timestamps.

    Args:
        summary: A validated scheduling summary.
        unit_width: Character width per simulated time unit,
            between 1 and 12 inclusive.

    Returns:
        A multiline string containing the chart and time axis.

    Raises:
        TypeError: If summary is not a SchedulingSummary.
        ValueError: If unit_width is not a valid integer
            between 1 and 12.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("summary must be a SchedulingSummary")

    if type(unit_width) is not int or not 1 <= unit_width <= 12:
        raise ValueError("unit_width must be between 1 and 12")

    blocks: list[str] = []
    boundaries = [0]

    # Allocate enough space for each segment and its labels.
    for segment in summary.gantt:
        label = segment.label

        width = max(
            segment.duration * unit_width,
            len(label) + 2,
            len(str(segment.start)) + 1,
        )

        blocks.append(f"{label:^{width}}")

        # Include the separator following each execution block.
        boundaries.append(boundaries[-1] + width + 1)

    bar = "|" + "|".join(blocks) + "|"

    # Align each starting timestamp with its segment boundary.
    times = [" "] * len(bar)

    for position, segment in zip(boundaries[:-1], summary.gantt):
        timestamp = str(segment.start)
        times[position : position + len(timestamp)] = timestamp

    # Slice assignment extends the axis if the final timestamp
    # exceeds the width of the Gantt bar.
    final_position = boundaries[-1]
    final_time = str(summary.makespan)

    times[final_position : final_position + len(final_time)] = final_time

    timeline = "".join(times).rstrip()

    return f"CPU GANTT\n{bar}\n{timeline}"
