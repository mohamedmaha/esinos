
from collections import defaultdict, deque
from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import PageReplacementStep
from esinos.memory.replacement.replacement_result import PageReplacementResult


def simulate_optimal(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """
    Simulate Optimal page replacement.

    Replace the page whose next reference is
    farthest in the future.

    Ties are resolved using the lowest frame index.
    """

    # Step 1: Validate frame count
    if type(frame_count) is not int:
        raise TypeError(
            "frame_count must be an integer"
        )

    if frame_count <= 0:
        raise ValueError(
            "frame_count must be positive"
        )

    # Step 2: Validate page references
    if isinstance(references, (str, bytes)):
        raise TypeError(
            "references must contain integers"
        )

    references = tuple(references)

    for page in references:

        if type(page) is not int:
            raise TypeError(
                "page numbers must be integers"
            )

        if page < 0:
            raise ValueError(
                "page numbers cannot be negative"
            )

    # Step 3: Precompute future access positions
    future_positions: dict[int, deque[int]] = (
        defaultdict(deque)
    )

    for index, page in enumerate(references):
        future_positions[page].append(index)

    # Step 4: Initialize physical memory
    frames: list[int | None] = [
        None
    ] * frame_count

    steps: list[PageReplacementStep] = []

    # Sentinel for pages never used again
    never_used = len(references)

    # Step 5: Process every page reference
    for index, page in enumerate(references):

        # Remove the current reference
        future_positions[page].popleft()

        evicted_page = None

        # CASE A: Page Hit
        if page in frames:

            hit = True
            frame_number = frames.index(page)

        # CASE B: Page Fault
        else:

            hit = False

            # Use a free frame first
            if None in frames:

                frame_number = frames.index(None)

            # Otherwise select the optimal victim
            else:

                def next_use(frame_index: int) -> int:

                    resident_page = frames[frame_index]

                    positions = future_positions[
                        resident_page
                    ]

                    if positions:
                        return positions[0]

                    return never_used

                frame_number = max(
                    range(frame_count),
                    key=next_use,
                )

                evicted_page = frames[frame_number]

            # Load the requested page
            frames[frame_number] = page

        # Step 6: Save an immutable snapshot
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

    # Step 7: Return the complete simulation
    return PageReplacementResult(
        algorithm="OPT",
        frame_count=frame_count,
        steps=tuple(steps),
    )
