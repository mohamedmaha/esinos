
from esinos.memory.virtual_memory_simulation import (
    VirtualMemorySimulation,
)


def _format_table(headers, rows):
    """Format a table with automatic column widths."""

    rows = [
        tuple(str(value) for value in row)
        for row in rows
    ]

    widths = [
        max(
            [len(header)]
            + [
                len(row[index])
                for row in rows
            ]
        )
        for index, header in enumerate(headers)
    ]

    def format_row(row):

        return " | ".join(
            value.ljust(width)
            for value, width in zip(
                row, widths, strict=True
            )
        )

    separator = "-+-".join(
        "-" * width
        for width in widths
    )

    return [
        format_row(headers),
        separator,
        *[
            format_row(row)
            for row in rows
        ],
    ]


def render_virtual_memory_report(
    result: VirtualMemorySimulation,
) -> str:
    """Render a complete virtual memory report."""

    if not isinstance(
        result, VirtualMemorySimulation
    ):
        raise TypeError(
            "result must be a VirtualMemorySimulation"
        )

    # SECTION 1: Configuration
    lines = [
        "ESINOS | VIRTUAL MEMORY REPORT",
        "=" * 72,
        "",
        "MEMORY CONFIGURATION",
        f"Strategy: {result.strategy}",
        f"Page Size: {result.page_size} B",
        f"Logical Pages: {result.page_count}",
        f"Physical Frames: {result.frame_count}",
        f"Virtual Memory: {result.logical_memory_size} B",
        f"Physical Memory: {result.physical_memory_size} B",
        "",
        "MEMORY ACCESS TIMELINE",
    ]

    # SECTION 2: Access timeline
    headers = (
        "Access",
        "Logical",
        "Page",
        "Offset",
        "Frame",
        "Physical",
        "Status",
        "Victim",
        "Frames",
    )

    rows = []

    for access in result.accesses:

        t = access.translation

        status = "HIT" if access.hit else "FAULT"

        victim = (
            "-"
            if access.evicted_page is None
            else str(access.evicted_page)
        )

        frames = "[" + ", ".join(
            "-" if page is None else str(page)
            for page in access.frames
        ) + "]"

        rows.append((
            access.access_number,
            t.logical_address,
            t.page_number,
            t.offset,
            t.frame_number,
            t.physical_address,
            status,
            victim,
            frames,
        ))

    lines.extend(
        _format_table(headers, rows)
    )

    if not rows:
        lines.append("No memory accesses.")

    # SECTION 3: Final page table
    lines.extend([
        "",
        "FINAL PAGE TABLE",
    ])

    page_rows = []

    for entry in result.page_table_entries:

        page_rows.append((
            entry.page_number,
            (
                "-"
                if entry.frame_number is None
                else entry.frame_number
            ),
            "PRESENT" if entry.present else "ABSENT",
        ))

    lines.extend(
        _format_table(
            ("Page", "Frame", "Status"),
            page_rows,
        )
    )

    # SECTION 4: Physical memory
    lines.extend([
        "",
        "FINAL PHYSICAL MEMORY",
    ])

    for frame_number, page in enumerate(result.frames):

        start = frame_number * result.page_size

        end = start + result.page_size

        owner = (
            "FREE"
            if page is None
            else f"Page {page}"
        )

        lines.append(
            f"Frame {frame_number}: "
            f"[{start}, {end}) | {owner}"
        )

    # SECTION 5: Statistics
    occupied = sum(
        page is not None
        for page in result.frames
    )

    utilization = (
        occupied / result.frame_count * 100
    )

    lines.extend([
        "",
        "MEMORY STATISTICS",
        f"Total Accesses: {result.total_accesses}",
        f"Page Hits: {result.page_hits}",
        f"Page Faults: {result.page_faults}",
        f"Replacements: {result.replacements}",
        f"Hit Rate: {result.hit_rate:.2f}%",
        f"Fault Rate: {result.fault_rate:.2f}%",
        f"Occupied Frames: {occupied}",
        f"Free Frames: {result.frame_count - occupied}",
        f"Memory Utilization: {utilization:.2f}%",
        "",
        "Address ranges: [start, end), end excluded",
    ])

    return "\n".join(lines)
