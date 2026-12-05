
"""FIFO page replacement algorithm for ESINOS.

First In, First Out (FIFO) replaces the page that has been
resident in physical memory for the longest time.

A queue tracks occupied frames in their loading order.
Page hits do not modify this order.

Each memory access produces an immutable snapshot containing
the frame state and replacement information.
"""

from collections import deque
from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)


# ============================================================
# FIFO PAGE REPLACEMENT SIMULATION
# ============================================================


def simulate_fifo(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """Simulate FIFO page replacement for a reference sequence.

    Free frames are filled in ascending index order.
    When all frames are occupied, the oldest loaded page
    is replaced.

    Args:
        references: Sequence of non-negative logical page numbers.
        frame_count: Number of available physical memory frames.

    Returns:
        A complete simulation result containing every access step.

    Raises:
        TypeError: If the frame count or page references have
            invalid types.
        ValueError: If the frame count is not positive or a page
            number is negative.
    """

    # ========================================================
    # 1. FRAME COUNT VALIDATION
    # ========================================================

    if type(frame_count) is not int:
        raise TypeError("frame_count must be an integer")

    if frame_count <= 0:
        raise ValueError("frame_count must be positive")

    # ========================================================
    # 2. PAGE REFERENCE VALIDATION
    # ========================================================

    # Strings and bytes are not valid page reference sequences.
    if isinstance(references, (str, bytes)):
        raise TypeError("references must contain integers")

    # Materialize the iterable once to support generators
    # and validate the complete sequence before simulation.
    references = tuple(references)

    for page in references:
        if type(page) is not int:
            raise TypeError("page numbers must be integers")

        if page < 0:
            raise ValueError("page numbers cannot be negative")

    # ========================================================
    # 3. SIMULATION INITIALIZATION
    # ========================================================

    # None represents an unoccupied physical memory frame.
    frames: list[int | None] = [None] * frame_count

    # Store frame indices in loading order:
    # leftmost = oldest loaded page
    # rightmost = most recently loaded page
    fifo_queue: deque[int] = deque()

    # Preserve the complete execution history for reporting.
    steps: list[PageReplacementStep] = []

    # ========================================================
    # 4. PAGE REFERENCE PROCESSING
    # ========================================================

    for step_number, page in enumerate(references, start=1):
        evicted_page = None
        hit = page in frames

        # ----------------------------------------------------
        # Case A: Page hit
        # ----------------------------------------------------

        if hit:
            frame_number = frames.index(page)

            # FIFO tracks loading order, not access frequency.
            # A page hit must not change the queue.

        # ----------------------------------------------------
        # Case B: Page fault
        # ----------------------------------------------------

        else:
            if None in frames:
                # Fill the lowest-numbered available frame.
                frame_number = frames.index(None)

            else:
                # Memory is full: remove the oldest loaded page.
                frame_number = fifo_queue.popleft()
                evicted_page = frames[frame_number]

            # Load the requested page into the selected frame.
            frames[frame_number] = page

            # The loaded page becomes the newest FIFO entry.
            fifo_queue.append(frame_number)

        # ====================================================
        # 5. EXECUTION SNAPSHOT
        # ====================================================

        # Convert the mutable frame list into an immutable tuple
        # so subsequent accesses cannot alter previous steps.
        steps.append(
            PageReplacementStep(
                step_number=step_number,
                page=page,
                frame_number=frame_number,
                frames=tuple(frames),
                hit=hit,
                evicted_page=evicted_page,
            )
        )

    # ========================================================
    # 6. FINAL SIMULATION RESULT
    # ========================================================

    return PageReplacementResult(
        algorithm="FIFO",
        frame_count=frame_count,
        steps=tuple(steps),
    )
