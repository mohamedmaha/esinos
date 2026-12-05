
"""Optimal page replacement algorithm for ESINOS.

The Optimal (OPT) algorithm replaces the resident page whose next
reference occurs farthest in the future.

Pages that will never be accessed again receive the highest
replacement priority.

Future reference positions are precomputed to avoid repeatedly
scanning the remaining reference sequence.

OPT provides a theoretical minimum number of page faults for a
known reference sequence and serves as a performance benchmark
for other page replacement algorithms.
"""

from collections import defaultdict, deque
from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import (
    PageReplacementResult,
    PageReplacementStep,
)


# ============================================================
# OPTIMAL PAGE REPLACEMENT SIMULATION
# ============================================================


def simulate_optimal(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """Simulate optimal page replacement for a reference sequence.

    Free frames are filled in ascending index order.

    When memory is full, the algorithm replaces the page whose
    next reference is farthest in the future. Pages that are
    never referenced again are preferred.

    Ties are resolved using the lowest physical frame index.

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

    # OPT requires the complete reference sequence to determine
    # the future accesses of every page.
    references = tuple(references)

    for page in references:
        if type(page) is not int:
            raise TypeError("page numbers must be integers")

        if page < 0:
            raise ValueError("page numbers cannot be negative")

    # ========================================================
    # 3. FUTURE REFERENCE PREPROCESSING
    # ========================================================

    # Associate each page with an ordered queue containing
    # all its reference positions.
    future_positions: dict[int, deque[int]] = defaultdict(deque)

    for index, page in enumerate(references):
        future_positions[page].append(index)

    # Valid reference positions range from zero to len(references)-1.
    # This sentinel represents a page that will never be used again.
    never_used = len(references)

    # ========================================================
    # 4. SIMULATION INITIALIZATION
    # ========================================================

    # None represents an unoccupied physical memory frame.
    frames: list[int | None] = [None] * frame_count

    # Preserve the complete execution history for reporting.
    steps: list[PageReplacementStep] = []

    def next_use(frame_index: int) -> int:
        """Return the next reference position of a resident page.

        A page without future references receives the sentinel
        value, making it a preferred replacement candidate.
        """
        resident_page = frames[frame_index]

        # Victim selection is performed only when memory is full.
        # This guard also makes the optional frame type explicit.
        if resident_page is None:
            return never_used

        positions = future_positions[resident_page]

        return positions[0] if positions else never_used

    # ========================================================
    # 5. PAGE REFERENCE PROCESSING
    # ========================================================

    for index, page in enumerate(references):

        # Remove the current access so that each queue contains
        # only reference positions strictly in the future.
        future_positions[page].popleft()

        evicted_page = None
        hit = page in frames

        # Case A: Page hit.
        if hit:
            frame_number = frames.index(page)

        # Case B: Page fault.
        else:
            if None in frames:
                # Fill the lowest-numbered available frame.
                frame_number = frames.index(None)

            else:
                # Select the frame whose resident page has the
                # farthest future reference.
                #
                # max() retains the first candidate in case of
                # equality, preserving the lowest-frame tie-break.
                frame_number = max(
                    range(frame_count),
                    key=next_use,
                )

                evicted_page = frames[frame_number]

            # Load the requested page into the selected frame.
            frames[frame_number] = page

        # Preserve the current frame state independently of
        # subsequent memory accesses.
        steps.append(
            PageReplacementStep(
                step_number=index + 1,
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
        algorithm="OPT",
        frame_count=frame_count,
        steps=tuple(steps),
    )
