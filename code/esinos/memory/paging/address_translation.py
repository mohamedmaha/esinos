
"""Logical-to-physical address translation for ESINOS.

This module simulates the address translation mechanism used
in paged memory management.

A logical address is divided into a page number and an offset.
The page table maps the logical page to a physical memory frame,
allowing the corresponding physical address to be calculated.

If the requested page is not present in physical memory,
a PageFaultError is raised.

The translator does not modify page mappings, load missing pages,
or perform page replacement.
"""

# ============================================================
# IMPORTS
# ============================================================

from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTable


# ============================================================
# PAGE FAULT EXCEPTION
# ============================================================


class PageFaultError(Exception):
    """Indicate that a requested logical page is not present.

    Attributes:
        logical_address: Original address requested by the CPU.
        page_number: Logical page that caused the page fault.
        offset: Byte position within the requested page.

    The stored information allows higher-level memory managers
    to identify and handle the missing page.
    """

    def __init__(
        self,
        logical_address: int,
        page_number: int,
        offset: int,
    ) -> None:
        """Initialize the exception with address translation details."""
        self.logical_address = logical_address
        self.page_number = page_number
        self.offset = offset

        # Initialize the standard exception message.
        super().__init__(
            f"Page fault: page {page_number} is not present "
            f"(logical address: {logical_address})"
        )


# ============================================================
# ADDRESS TRANSLATION RESULT
# ============================================================


@dataclass(frozen=True, slots=True)
class TranslationResult:
    """Represent the result of a successful address translation.

    Attributes:
        logical_address: Original logical address.
        page_number: Page containing the logical address.
        offset: Byte position within the page and frame.
        frame_number: Physical frame mapped to the logical page.
        physical_address: Final translated physical address.

    The result is immutable so that completed translations
    can be safely inspected and reported.
    """

    logical_address: int
    page_number: int
    offset: int
    frame_number: int
    physical_address: int


# ============================================================
# ADDRESS TRANSLATION ENGINE
# ============================================================


class AddressTranslator:
    """Simulate address translation through an existing page table.

    Responsibilities:
        - Validate logical addresses.
        - Extract page numbers and offsets.
        - Resolve page-to-frame mappings.
        - Detect missing pages.
        - Calculate physical memory addresses.

    This component performs translation only. Page allocation,
    replacement, and page fault recovery are managed separately.
    """

    def __init__(
        self,
        page_table: PageTable,
        page_size: int,
    ) -> None:
        """Initialize the translator with a page table and page size.

        Args:
            page_table: Existing logical-to-physical page mappings.
            page_size: Size of each page and frame in bytes.

        Raises:
            TypeError: If an argument has an invalid type.
            ValueError: If the page size is not positive.
        """
        if not isinstance(page_table, PageTable):
            raise TypeError("page_table must be a PageTable")

        # Exact integer comparison also rejects boolean values.
        if type(page_size) is not int:
            raise TypeError("page_size must be an integer")

        if page_size <= 0:
            raise ValueError("page_size must be positive")

        # Keep a reference to the existing page table so that
        # subsequent translations observe its current mappings.
        self._page_table = page_table
        self._page_size = page_size

    # ========================================================
    # 1. TRANSLATOR CONFIGURATION
    # ========================================================

    @property
    def page_size(self) -> int:
        """Return the size of each page and frame in bytes."""
        return self._page_size

    @property
    def page_table(self) -> PageTable:
        """Return the page table used for address translation."""
        return self._page_table

    # ========================================================
    # 2. MEMORY CAPACITY
    # ========================================================

    @property
    def logical_memory_size(self) -> int:
        """Return the total logical address space in bytes.

        Formula:
            logical memory size = number of pages * page size
        """
        return self.page_table.page_count * self.page_size

    @property
    def physical_memory_size(self) -> int:
        """Return the total physical memory capacity in bytes.

        Formula:
            physical memory size = number of frames * page size
        """
        return self.page_table.frame_count * self.page_size

    # ========================================================
    # 3. LOGICAL ADDRESS VALIDATION
    # ========================================================

    def _validate_address(self, logical_address: int) -> None:
        """Ensure that an address belongs to the logical address space.

        The valid logical address interval is:

            [0, logical_memory_size)

        The final valid address is logical_memory_size - 1.
        """
        if type(logical_address) is not int:
            raise TypeError("logical_address must be an integer")

        # Reject negative addresses and addresses beyond
        # the logical memory boundaries.
        if not 0 <= logical_address < self.logical_memory_size:
            raise ValueError("logical_address out of range")

    # ========================================================
    # 4. LOGICAL ADDRESS DECOMPOSITION
    # ========================================================

    def split_address(self, logical_address: int) -> tuple[int, int]:
        """Split a logical address into a page number and an offset.

        Formulas:
            page number = logical address // page size
            offset      = logical address % page size

        Returns:
            A tuple containing the page number and byte offset.
        """
        self._validate_address(logical_address)

        # divmod() returns both the integer quotient and remainder.
        return divmod(logical_address, self.page_size)

    # ========================================================
    # 5. LOGICAL-TO-PHYSICAL ADDRESS TRANSLATION
    # ========================================================

    def translate(self, logical_address: int) -> TranslationResult:
        """Translate a logical address into a physical address.

        Translation follows five steps:

            1. Extract the logical page number and offset.
            2. Consult the page table.
            3. Detect a missing page.
            4. Calculate the physical address.
            5. Return the complete translation result.

        Raises:
            TypeError: If the logical address is not an integer.
            ValueError: If the logical address is out of range.
            PageFaultError: If the requested page is not present.
        """

        # Step 1: Validate and decompose the logical address.
        page_number, offset = self.split_address(logical_address)

        # Step 2: Resolve the logical page to a physical frame.
        frame_number = self.page_table.get_frame(page_number)

        # Step 3: Raise a page fault if no physical frame is mapped.
        # Frame zero is valid, so the check must explicitly use None.
        if frame_number is None:
            raise PageFaultError(
                logical_address=logical_address,
                page_number=page_number,
                offset=offset,
            )

        # Step 4: Calculate the physical address.
        # The offset remains unchanged during translation.
        #
        # Physical address = frame number * page size + offset
        physical_address = frame_number * self.page_size + offset

        # Step 5: Preserve all translation details for reporting
        # and inspection by higher-level memory components.
        return TranslationResult(
            logical_address=logical_address,
            page_number=page_number,
            offset=offset,
            frame_number=frame_number,
            physical_address=physical_address,
        )
