
"""Page table management for the ESINOS memory subsystem.

This module simulates the mapping between logical pages and
physical memory frames.

Each logical page has a corresponding page table entry.
A page is considered present when it is mapped to a physical frame.

ESINOS uses an exclusive mapping model: a physical frame cannot
be assigned to multiple logical pages simultaneously.

The page table manages mappings only. Address translation,
page replacement, and TLB management are handled separately.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass


# ============================================================
# PAGE TABLE ENTRY MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class PageTableEntry:
    """Represent an immutable page table entry.

    Attributes:
        page_number: Index of the logical page.
        frame_number: Index of the associated physical frame,
            or None if the page is not present in memory.

    A frame number of zero is valid.
    Only None represents an absent page.
    """

    page_number: int
    frame_number: int | None = None

    # ========================================================
    # 1. ENTRY VALIDATION
    # ========================================================

    def __post_init__(self) -> None:
        """Validate the logical page and physical frame indices.

        This model validates types and non-negative indices.
        Upper boundaries are enforced by the PageTable manager.
        """

        # Validate the logical page number.
        # Exact integer comparison also rejects boolean values.
        if type(self.page_number) is not int:
            raise TypeError("page_number must be an integer")

        if self.page_number < 0:
            raise ValueError("page_number cannot be negative")

        # An absent page does not have a physical frame.
        if self.frame_number is not None:
            if type(self.frame_number) is not int:
                raise TypeError("frame_number must be an integer")

            if self.frame_number < 0:
                raise ValueError("frame_number cannot be negative")

    # ========================================================
    # 2. PAGE PRESENCE
    # ========================================================

    @property
    def present(self) -> bool:
        """Return whether the page is mapped to a physical frame."""

        # Frame zero is valid, so presence must be checked
        # explicitly against None.
        return self.frame_number is not None

    # ========================================================
    # 3. IMMUTABLE MAPPING OPERATIONS
    # ========================================================

    def map_to(self, frame_number: int) -> "PageTableEntry":
        """Return a new entry mapped to the specified frame.

        The original entry remains unchanged because page table
        entries are immutable.
        """
        return PageTableEntry(
            page_number=self.page_number,
            frame_number=frame_number,
        )

    def unmap(self) -> "PageTableEntry":
        """Return a new entry without a physical frame mapping."""
        return PageTableEntry(page_number=self.page_number)


# ============================================================
# PAGE TABLE MANAGER
# ============================================================


class PageTable:
    """Manage page-to-frame mappings for one logical address space.

    The page table maintains the following invariants:

        - Each logical page has exactly one table entry.
        - Each present page references a valid physical frame.
        - A physical frame cannot belong to multiple pages.
        - Unmapped pages have no associated physical frame.

    Page and frame indices are zero-based.
    """

    def __init__(
        self,
        page_count: int,
        frame_count: int,
    ) -> None:
        """Initialize an empty page table.

        Args:
            page_count: Number of pages in the logical address space.
            frame_count: Number of available physical memory frames.

        Initially, every logical page is absent from physical memory.
        """

        # Validate both configuration types before their values.
        if type(page_count) is not int:
            raise TypeError("page_count must be an integer")

        if type(frame_count) is not int:
            raise TypeError("frame_count must be an integer")

        if page_count <= 0:
            raise ValueError("page_count must be positive")

        if frame_count <= 0:
            raise ValueError("frame_count must be positive")

        self._page_count = page_count
        self._frame_count = frame_count

        # Entry i corresponds directly to logical page i.
        # All entries are initially unmapped.
        self._entries: list[PageTableEntry] = [
            PageTableEntry(page_number)
            for page_number in range(page_count)
        ]

    # ========================================================
    # 1. PAGE AND FRAME CONFIGURATION
    # ========================================================

    @property
    def page_count(self) -> int:
        """Return the total number of logical pages."""
        return self._page_count

    @property
    def frame_count(self) -> int:
        """Return the total number of physical memory frames."""
        return self._frame_count

    @property
    def entries(self) -> tuple[PageTableEntry, ...]:
        """Return an immutable snapshot of the page table.

        Entries are returned in ascending logical page order.
        """
        return tuple(self._entries)

    # ========================================================
    # 2. PAGE STATISTICS
    # ========================================================

    @property
    def mapped_pages(self) -> int:
        """Return the number of pages currently present in memory."""
        return sum(entry.present for entry in self._entries)

    @property
    def unmapped_pages(self) -> int:
        """Return the number of pages without physical mappings."""
        return self.page_count - self.mapped_pages

    # ========================================================
    # 3. PHYSICAL FRAME INVENTORY
    # ========================================================

    @property
    def used_frames(self) -> tuple[int, ...]:
        """Return occupied physical frames in ascending order."""
        return tuple(
            sorted(
                entry.frame_number
                for entry in self._entries
                if entry.frame_number is not None
            )
        )

    @property
    def free_frames(self) -> tuple[int, ...]:
        """Return available physical frames in ascending order."""

        # Build the occupied frame set directly.
        # Sorting is unnecessary because only membership tests
        # are required when identifying available frames.
        occupied = {
            entry.frame_number
            for entry in self._entries
            if entry.frame_number is not None
        }

        return tuple(
            frame_number
            for frame_number in range(self.frame_count)
            if frame_number not in occupied
        )

    # ========================================================
    # 4. PAGE AND FRAME VALIDATION
    # ========================================================

    def _validate_page(self, page_number: int) -> None:
        """Ensure that a logical page index is valid."""
        if type(page_number) is not int:
            raise TypeError("page_number must be an integer")

        if not 0 <= page_number < self.page_count:
            raise ValueError("page_number out of range")

    def _validate_frame(self, frame_number: int) -> None:
        """Ensure that a physical frame index is valid."""
        if type(frame_number) is not int:
            raise TypeError("frame_number must be an integer")

        if not 0 <= frame_number < self.frame_count:
            raise ValueError("frame_number out of range")

    # ========================================================
    # 5. PAGE TABLE LOOKUP
    # ========================================================

    def get_entry(self, page_number: int) -> PageTableEntry:
        """Retrieve the table entry associated with a logical page."""
        self._validate_page(page_number)

        # Direct indexing provides constant-time page lookup.
        return self._entries[page_number]

    def is_present(self, page_number: int) -> bool:
        """Return whether the requested page is present in memory."""
        return self.get_entry(page_number).present

    def get_frame(self, page_number: int) -> int | None:
        """Return the physical frame associated with a logical page.

        Returns None when the requested page is not present.
        """
        return self.get_entry(page_number).frame_number

    # ========================================================
    # 6. PAGE MAPPING
    # ========================================================

    def map_page(
        self,
        page_number: int,
        frame_number: int,
    ) -> PageTableEntry:
        """Map a logical page to a physical memory frame.

        A page may retain its existing mapping or be remapped
        to another available frame.

        The requested frame must not belong to another page.

        Args:
            page_number: Logical page to map.
            frame_number: Destination physical frame.

        Returns:
            The newly mapped page table entry.

        Raises:
            TypeError: If either index is not an integer.
            ValueError: If an index is invalid or the frame
                is already occupied by another page.
        """

        # Step 1: Validate both indices before modifying the table.
        self._validate_page(page_number)
        self._validate_frame(frame_number)

        # Step 2: Prevent multiple pages from sharing one frame.
        # The page's own mapping is excluded from this check.
        for entry in self._entries:
            if (
                entry.frame_number == frame_number
                and entry.page_number != page_number
            ):
                raise ValueError(
                    f"frame {frame_number} is already occupied"
                )

        # Step 3: Create a new immutable mapped entry.
        mapped = self._entries[page_number].map_to(frame_number)

        # Step 4: Replace the previous entry.
        # If the page was already mapped to another frame,
        # that previous frame becomes available.
        self._entries[page_number] = mapped

        return mapped

    # ========================================================
    # 7. PAGE UNMAPPING
    # ========================================================

    def unmap_page(self, page_number: int) -> PageTableEntry:
        """Remove a page mapping and make its frame available.

        Unmapping an already absent page is permitted.

        This operation changes only the page table mapping.
        It does not erase physical memory contents or invalidate
        external TLB entries.

        Returns:
            The new unmapped page table entry.
        """
        self._validate_page(page_number)

        # Replace the existing entry with an absent page entry.
        unmapped = self._entries[page_number].unmap()
        self._entries[page_number] = unmapped

        return unmapped
