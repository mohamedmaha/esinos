
from esinos.memory.allocation.manager import MemoryManager


def render_memory_map(manager: MemoryManager) -> str:
    """
    Render a readable physical memory map.

    Address intervals use [start, end).
    The function never modifies memory.
    """

    # Step 1: Validate input
    if not isinstance(manager, MemoryManager):
        raise TypeError(
            "manager must be a MemoryManager"
        )

    # Step 2: Prepare memory block rows
    rows = []

    for block in manager.blocks:
        rows.append(
            (
                f"[{block.start}, {block.end})",
                "FREE" if block.is_free else block.pid,
                str(block.size),
                "FREE" if block.is_free else "USED",
            )
        )

    # Step 3: Calculate column widths
    headers = (
        "ADDRESS RANGE",
        "OWNER",
        "SIZE (B)",
        "STATUS",
    )

    widths = [
        max(
            len(headers[index]),
            *(len(row[index]) for row in rows),
        )
        for index in range(len(headers))
    ]

    def format_row(values):
        cells = []

        for index, value in enumerate(values):
            if index == 2:
                cells.append(
                    value.rjust(widths[index])
                )
            else:
                cells.append(
                    value.ljust(widths[index])
                )

        return " | ".join(cells)

    separator = "-+-".join(
        "-" * width for width in widths
    )

    # Step 4: Calculate memory utilization
    utilization = (
        manager.used_memory
        / manager.total_size
        * 100
    )

    # Step 5: Build the memory layout
    layout = " ".join(
        (
            f"[{'FREE' if block.is_free else block.pid}"
            f":{block.size}B]"
        )
        for block in manager.blocks
    )

    # Step 6: Generate the report
    lines = [
        "ESINOS | PHYSICAL MEMORY MAP",
        "=" * len(separator),
        f"Total Memory: {manager.total_size} B",
        "",
        "MEMORY LAYOUT (not to scale)",
        layout,
        "",
        "MEMORY BLOCKS",
        format_row(headers),
        separator,
    ]

    for row in rows:
        lines.append(format_row(row))

    lines.extend([
        separator,
        "",
        "MEMORY STATISTICS",
        f"Used Memory: {manager.used_memory} B",
        f"Free Memory: {manager.free_memory} B",
        (
            "Largest Free Block: "
            f"{manager.largest_free_block} B"
        ),
        (
            "External Fragmentation: "
            f"{manager.external_fragmentation} B"
        ),
        f"Memory Utilization: {utilization:.2f}%",
        "",
        "Address ranges: [start, end), end excluded",
    ])

    return "\n".join(lines)
