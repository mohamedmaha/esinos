
from dataclasses import dataclass

from esinos.memory.page_table import (
    PageTable,
    PageTableEntry,
)

from esinos.memory.address_translation import (
    AddressTranslator,
    TranslationResult,
    PageFaultError,
)


@dataclass(frozen=True, slots=True)
class MemoryAccessResult:
    """Represent one completed virtual memory access."""

    access_number: int
    translation: TranslationResult
    hit: bool
    evicted_page: int | None
    frames: tuple[int | None, ...]

    @property
    def page_fault(self) -> bool:
        return not self.hit


class VirtualMemoryManager:
    """
    Simulate demand paging with FIFO or LRU.

    Manage one logical address space and its
    dedicated physical memory frames.
    """

    def __init__(
        self,
        page_count: int,
        frame_count: int,
        page_size: int,
        strategy: str = "FIFO",
    ) -> None:

        # Validate replacement strategy
        if type(strategy) is not str:
            raise TypeError(
                "strategy must be a string"
            )

        if strategy not in ("FIFO", "LRU"):
            raise ValueError(
                f"unsupported strategy: {strategy}"
            )

        # Initialize existing memory components
        self._page_table = PageTable(
            page_count,
            frame_count,
        )

        self._translator = AddressTranslator(
            self._page_table,
            page_size,
        )

        self._strategy = strategy

        # Oldest page first
        self._order: list[int] = []

        # Memory statistics
        self._page_hits = 0
        self._page_faults = 0
        self._replacements = 0

    @property
    def strategy(self) -> str:
        return self._strategy

    @property
    def page_size(self) -> int:
        return self._translator.page_size

    @property
    def logical_memory_size(self) -> int:
        return self._translator.logical_memory_size

    @property
    def physical_memory_size(self) -> int:
        return self._translator.physical_memory_size

    @property
    def page_table_entries(
        self,
    ) -> tuple[PageTableEntry, ...]:

        return self._page_table.entries

    @property
    def frames(self) -> tuple[int | None, ...]:
        """Return a physical memory snapshot."""

        frames: list[int | None] = [
            None
        ] * self._page_table.frame_count

        for entry in self._page_table.entries:

            if entry.frame_number is not None:

                frames[entry.frame_number] = (
                    entry.page_number
                )

        return tuple(frames)

    @property
    def page_hits(self) -> int:
        return self._page_hits

    @property
    def page_faults(self) -> int:
        return self._page_faults

    @property
    def replacements(self) -> int:
        return self._replacements

    @property
    def total_accesses(self) -> int:
        return self.page_hits + self.page_faults

    @property
    def hit_rate(self) -> float:

        if self.total_accesses == 0:
            return 0.0

        return (
            self.page_hits
            / self.total_accesses
            * 100
        )

    @property
    def fault_rate(self) -> float:

        if self.total_accesses == 0:
            return 0.0

        return (
            self.page_faults
            / self.total_accesses
            * 100
        )

    def access(
        self,
        logical_address: int,
    ) -> MemoryAccessResult:
        """Process one logical memory access."""

        evicted_page = None

        # Step 1: Attempt address translation
        try:

            translation = self._translator.translate(
                logical_address
            )

        # Step 2: Handle a page fault
        except PageFaultError as error:

            hit = False

            page = error.page_number

            free_frames = self._page_table.free_frames

            # CASE A: A free frame exists
            if free_frames:

                frame = free_frames[0]

            # CASE B: Physical memory is full
            else:

                evicted_page = self._order.pop(0)

                frame = self._page_table.get_frame(
                    evicted_page
                )

                assert frame is not None

                self._page_table.unmap_page(
                    evicted_page
                )

                self._replacements += 1

            # Load the missing page
            self._page_table.map_page(
                page,
                frame,
            )

            self._order.append(page)

            self._page_faults += 1

            # Retry translation
            translation = self._translator.translate(
                logical_address
            )

        # Step 3: Handle a page hit
        else:

            hit = True

            self._page_hits += 1

            page = translation.page_number

            # LRU updates recency on every hit
            if self.strategy == "LRU":

                self._order.remove(page)

                self._order.append(page)

        # Step 4: Return an immutable snapshot
        return MemoryAccessResult(
            access_number=self.total_accesses,
            translation=translation,
            hit=hit,
            evicted_page=evicted_page,
            frames=self.frames,
        )
