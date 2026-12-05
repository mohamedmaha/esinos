
"""Least Recently Used page replacement algorithm for ESINOS.

LRU replaces the resident page whose most recent access occurred
earliest in the reference sequence.

A dictionary records the last access timestamp of each resident
page. Both page hits and page faults update these timestamps.

Each memory access produces an immutable snapshot of the physical
frames and the associated replacement information.
"""

from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)


# ============================================================
# LRU PAGE REPLACEMENT SIMULATION
# ============================================================


def simulate_lru(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """Simulate LRU page replacement for a reference sequence.

    Free frames are filled in ascending index order.
    When all frames are occupied, the least recently accessed
    page is replaced.

    Args:
        references: Iterable of non-negative logical page numbers.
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

    if isinstance(references, (str, bytes)):
        raise TypeError("references must contain integers")

    # Materialize the iterable once to support generators and
    # validate all references before starting the simulation.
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

    # Map each resident page to its most recent access timestamp.
    # The simulation step number acts as a logical clock.
    last_used: dict[int, int] = {}

    # Store the complete execution history for reporting.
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

        # ----------------------------------------------------
        # Case B: Page fault
        # ----------------------------------------------------

        else:
            if None in frames:
                # Fill the lowest-numbered available frame.
                frame_number = frames.index(None)

            else:
                # Select the resident page with the oldest
                # last-access timestamp.
                evicted_page = min(
                    last_used,
                    key=last_used.__getitem__,
                )

                frame_number = frames.index(evicted_page)

                # Remove the evicted page from the access history
                # so only resident pages remain tracked.
                del last_used[evicted_page]

            # Load the requested page into the selected frame.
            frames[frame_number] = page

        # ====================================================
        # 5. ACCESS TIMESTAMP UPDATE
        # ====================================================

        # Unlike FIFO, LRU updates access recency after both
        # hits and faults.
        last_used[page] = step_number

        # ====================================================
        # 6. EXECUTION SNAPSHOT
        # ====================================================

        # Preserve the current frame state independently of
        # subsequent memory accesses.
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
    # 7. FINAL SIMULATION RESULT
    # ========================================================

    return PageReplacementResult(
        algorithm="LRU",
        frame_count=frame_count,
        steps=tuple(steps),
    )
