
from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTable


class PageFaultError(Exception):
    """Raised when a logical page is not present."""

    def __init__(
        self,
        logical_address: int,
        page_number: int,
        offset: int,
    ) -> None:

        self.logical_address = logical_address
        self.page_number = page_number
        self.offset = offset

        super().__init__(
            f"Page fault: page {page_number} "
            f"is not present "
            f"(logical address: {logical_address})"
        )


@dataclass(frozen=True, slots=True)
class TranslationResult:
    """Represent a successful address translation."""

    logical_address: int
    page_number: int
    offset: int
    frame_number: int
    physical_address: int


class AddressTranslator:
    """
    Simulate logical-to-physical address translation.

    The translator uses an existing PageTable.
    It does not modify mappings or load missing pages.
    """

    def __init__(
        self,
        page_table: PageTable,
        page_size: int,
    ) -> None:

        if not isinstance(page_table, PageTable):
            raise TypeError(
                "page_table must be a PageTable"
            )

        if type(page_size) is not int:
            raise TypeError(
                "page_size must be an integer"
            )

        if page_size <= 0:
            raise ValueError(
                "page_size must be positive"
            )

        self._page_table = page_table
        self._page_size = page_size

    @property
    def page_size(self) -> int:
        return self._page_size

    @property
    def page_table(self) -> PageTable:
        return self._page_table

    @property
    def logical_memory_size(self) -> int:
        return (
            self.page_table.page_count
            * self.page_size
        )

    @property
    def physical_memory_size(self) -> int:
        return (
            self.page_table.frame_count
            * self.page_size
        )

    def _validate_address(
        self,
        logical_address: int,
    ) -> None:

        if type(logical_address) is not int:
            raise TypeError(
                "logical_address must be an integer"
            )

        if not (
            0 <= logical_address
            < self.logical_memory_size
        ):
            raise ValueError(
                "logical_address out of range"
            )

    def split_address(
        self,
        logical_address: int,
    ) -> tuple[int, int]:
        """Split an address into page number and offset."""

        self._validate_address(logical_address)

        return divmod(
            logical_address,
            self.page_size,
        )

    def translate(
        self,
        logical_address: int,
    ) -> TranslationResult:
        """Translate one logical address."""

        # Step 1: Extract page number and offset
        page_number, offset = self.split_address(
            logical_address
        )

        # Step 2: Consult the page table
        frame_number = self.page_table.get_frame(
            page_number
        )

        # Step 3: Detect a page fault
        if frame_number is None:
            raise PageFaultError(
                logical_address=logical_address,
                page_number=page_number,
                offset=offset,
            )

        # Step 4: Calculate physical address
        physical_address = (
            frame_number * self.page_size
            + offset
        )

        # Step 5: Return complete translation details
        return TranslationResult(
            logical_address=logical_address,
            page_number=page_number,
            offset=offset,
            frame_number=frame_number,
            physical_address=physical_address,
        )
