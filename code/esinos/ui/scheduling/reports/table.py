
"""Plain-text process result tables for ESINOS.

This module formats individual CPU scheduling results into
a readable table with automatically sized columns.

Process identifiers are left-aligned, while timing metrics
are right-aligned to facilitate numerical comparisons.

All displayed metrics are obtained from validated scheduling
results without recalculating or modifying them.
"""

from collections.abc import Sequence

from esinos.scheduling.models.summary import SchedulingSummary


def render_process_table(summary: SchedulingSummary) -> str:
    """Render individual scheduling results as a plain-text table.

    Column widths adapt to the headers and displayed values.
    Process identifiers are left-aligned, and all timing
    metrics are right-aligned.

    Processes are displayed in the order provided by the summary.

    Args:
        summary: A validated scheduling summary.

    Returns:
        A formatted multiline table containing process results.

    Raises:
        TypeError: If summary is not a SchedulingSummary.
    """
    if not isinstance(summary, SchedulingSummary):
        raise TypeError("summary must be a SchedulingSummary")

    headers = (
        "PID",
        "AT",
        "BT",
        "ST",
        "CT",
        "WT",
        "TAT",
        "RT",
    )

    # Extract recorded process parameters and scheduling metrics.
    rows = [
        (
            result.pid,
            str(result.process.arrival_time),
            str(result.process.burst_time),
            str(result.start_time),
            str(result.completion_time),
            str(result.waiting_time),
            str(result.turnaround_time),
            str(result.response_time),
        )
        for result in summary.results
    ]

    # Size each column according to its longest displayed value.
    widths = [
        max(
            len(header),
            max(len(row[index]) for row in rows),
        )
        for index, header in enumerate(headers)
    ]

    separator = "+" + "+".join(
        "-" * (width + 2)
        for width in widths
    ) + "+"

    def format_row(values: Sequence[str]) -> str:
        """Align process identifiers and numerical values."""
        cells = [
            value.ljust(widths[index])
            if index == 0
            else value.rjust(widths[index])
            for index, value in enumerate(values)
        ]

        return "| " + " | ".join(cells) + " |"

    # Assemble the complete table without altering result order.
    lines = [
        "PROCESS RESULTS",
        separator,
        format_row(headers),
        separator,
        *(format_row(row) for row in rows),
        separator,
    ]

    return "\n".join(lines)
