
from collections import deque
from collections.abc import Iterable

from esinos.memory.replacement.replacement_result import PageReplacementStep
from esinos.memory.replacement.replacement_result import PageReplacementResult


def simulate_fifo(
    references: Iterable[int],
    frame_count: int,
) -> PageReplacementResult:
    """
    Simulate FIFO page replacement.

    The oldest loaded page is replaced first.
    Page hits do not change the FIFO order.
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

    # Step 2: Validate reference sequence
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

    fifo_queue: deque[int] = deque()

    steps: list[PageReplacementStep] = []

    # Step 4: Process every page reference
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

            # A free frame is available
            if None in frames:

                frame_number = frames.index(None)

            # All frames are occupied
            else:

                frame_number = fifo_queue.popleft()

                evicted_page = frames[frame_number]

            # Load the requested page
            frames[frame_number] = page

            # Add the frame to the FIFO queue
            fifo_queue.append(frame_number)

        # Step 5: Save an immutable snapshot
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

    # Step 6: Return the complete simulation
    return PageReplacementResult(
        algorithm="FIFO",
        frame_count=frame_count,
        steps=tuple(steps),
    )
