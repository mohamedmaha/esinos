
from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import PageReplacementStep
from esinos.memory.replacement.replacement_result import PageReplacementResult


def simulate_lru(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """
    Simulate Least Recently Used page replacement.

    The least recently accessed page is replaced.
    Both hits and faults update access timestamps.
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

    # Step 3: Initialize physical memory
    frames: list[int | None] = [
        None
    ] * frame_count

    last_used: dict[int, int] = {}

    steps: list[PageReplacementStep] = []

    # Step 4: Process each page reference
    for step_number, page in enumerate(
        references, start=1
    ):

        evicted_page = None

        # CASE A: Page Hit
        if page in frames:

            hit = True

            frame_number = frames.index(page)

        # CASE B: Page Fault
        else:

            hit = False

            # Use a free frame when available
            if None in frames:

                frame_number = frames.index(None)

            # Otherwise replace the LRU page
            else:

                evicted_page = min(
                    last_used,
                    key=last_used.__getitem__,
                )

                frame_number = frames.index(
                    evicted_page
                )

                del last_used[evicted_page]

            # Load the requested page
            frames[frame_number] = page

        # Step 5: Update last access timestamp
        last_used[page] = step_number

        # Step 6: Store an immutable snapshot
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

    # Step 7: Return simulation result
    return PageReplacementResult(
        algorithm="LRU",
        frame_count=frame_count,
        steps=tuple(steps),
    )
