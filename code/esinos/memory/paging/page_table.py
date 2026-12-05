from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PageTableEntry:
    """
    Represent one page-table entry.

    page_number: logical page index
    frame_number: physical frame index

    frame_number=None means the page is not present.
    """

    page_number: int
    frame_number: int | None = None

    def __post_init__(self) -> None:
        # Validate logical page number
        if type(self.page_number) is not int:
            raise TypeError(
                "page_number must be an integer"
            )

        if self.page_number < 0:
            raise ValueError(
                "page_number cannot be negative"
            )

        # Validate physical frame number
        if self.frame_number is not None:
            if type(self.frame_number) is not int:
                raise TypeError(
                    "frame_number must be an integer"
                )

            if self.frame_number < 0:
                raise ValueError(
                    "frame_number cannot be negative"
                )

    @property
    def present(self) -> bool:
        """Check whether the page is mapped to a frame."""
        return self.frame_number is not None

    def map_to(self, frame_number: int) -> "PageTableEntry":
        """Return a new entry mapped to the given frame."""
        return PageTableEntry(
            page_number=self.page_number,
            frame_number=frame_number,
        )

    def unmap(self) -> "PageTableEntry":
        """Return a new entry without a physical mapping."""
        return PageTableEntry(
            page_number=self.page_number,
        )


class PageTable:
    """
    Simulate a page table for one logical address space.

    Each logical page can be mapped to one physical frame.
    Physical frames cannot be shared between pages.
    """

    def __init__(
        self,
        page_count: int,
        frame_count: int,
    ) -> None:

        if type(page_count) is not int:
            raise TypeError(
                "page_count must be an integer"
            )

        if type(frame_count) is not int:
            raise TypeError(
                "frame_count must be an integer"
            )

        if page_count <= 0:
            raise ValueError(
                "page_count must be positive"
            )

        if frame_count <= 0:
            raise ValueError(
                "frame_count must be positive"
            )

        self._page_count = page_count
        self._frame_count = frame_count

        self._entries = [
            PageTableEntry(page_number)
            for page_number in range(page_count)
        ]

    @property
    def page_count(self) -> int:
        return self._page_count

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def entries(self) -> tuple[PageTableEntry, ...]:
        """Return an immutable snapshot."""
        return tuple(self._entries)

    @property
    def mapped_pages(self) -> int:
        """Return the number of present pages."""
        return sum(
            entry.present
            for entry in self._entries
        )

    @property
    def unmapped_pages(self) -> int:
        return self.page_count - self.mapped_pages

    @property
    def used_frames(self) -> tuple[int, ...]:
        """Return occupied physical frames."""
        return tuple(sorted(
            entry.frame_number
            for entry in self._entries
            if entry.present
        ))

    @property
    def free_frames(self) -> tuple[int, ...]:
        """Return available physical frames."""

        occupied = set(self.used_frames)

        return tuple(
            frame
            for frame in range(self.frame_count)
            if frame not in occupied
        )

    def _validate_page(
        self,
        page_number: int,
    ) -> None:

        if type(page_number) is not int:
            raise TypeError(
                "page_number must be an integer"
            )

        if not 0 <= page_number < self.page_count:
            raise ValueError(
                "page_number out of range"
            )

    def _validate_frame(
        self,
        frame_number: int,
    ) -> None:

        if type(frame_number) is not int:
            raise TypeError(
                "frame_number must be an integer"
            )

        if not 0 <= frame_number < self.frame_count:
            raise ValueError(
                "frame_number out of range"
            )

    def get_entry(
        self,
        page_number: int,
    ) -> PageTableEntry:
        """Retrieve a page-table entry."""

        self._validate_page(page_number)

        return self._entries[page_number]

    def is_present(
        self,
        page_number: int,
    ) -> bool:
        """Check whether a logical page is present."""

        return self.get_entry(page_number).present

    def get_frame(
        self,
        page_number: int,
    ) -> int | None:
        """Return the associated physical frame."""

        return self.get_entry(
            page_number
        ).frame_number

    def map_page(
        self,
        page_number: int,
        frame_number: int,
    ) -> PageTableEntry:
        """Map a logical page to a physical frame."""

        # Step 1: Validate both indices
        self._validate_page(page_number)
        self._validate_frame(frame_number)

        # Step 2: Prevent conflicting mappings
        for entry in self._entries:

            if (
                entry.frame_number == frame_number
                and entry.page_number != page_number
            ):
                raise ValueError(
                    f"frame {frame_number} is already occupied"
                )

        # Step 3: Create the new mapping
        mapped = self._entries[page_number].map_to(
            frame_number
        )

        # Step 4: Update the page table
        self._entries[page_number] = mapped

        return mapped

    def unmap_page(
        self,
        page_number: int,
    ) -> PageTableEntry:
        """Remove a mapping and release its frame."""

        self._validate_page(page_number)

        unmapped = self._entries[
            page_number
        ].unmap()

        self._entries[page_number] = unmapped

        return unmapped
