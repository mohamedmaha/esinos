
from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTable
from esinos.memory.paging.page_table import PageTableEntry

from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.address_translation import TranslationResult
from esinos.memory.paging.address_translation import PageFaultError

from esinos.memory.tlb.tlb import TLB
from esinos.memory.tlb.tlb import TLBEntry


@dataclass(frozen=True, slots=True)
class MemoryAccessResult:
    """Represent one completed virtual memory access."""

    access_number: int
    translation: TranslationResult
    hit: bool
    evicted_page: int | None
    frames: tuple[int | None, ...]

    # Optional TLB information
    tlb_hit: bool | None = None
    tlb_entries: tuple[TLBEntry, ...] = ()
    tlb_evicted_entry: TLBEntry | None = None
    tlb_invalidated_entry: TLBEntry | None = None

    @property
    def page_fault(self) -> bool:
        return not self.hit

    @property
    def tlb_miss(self) -> bool:
        return self.tlb_hit is False


class VirtualMemoryManager:
    """
    Simulate demand paging with FIFO or LRU.

    Optionally use a TLB with an independent
    FIFO or LRU replacement policy.
    """

    def __init__(
        self,
        page_count: int,
        frame_count: int,
        page_size: int,
        strategy: str = "FIFO",
        *,
        tlb_capacity: int | None = None,
        tlb_strategy: str = "FIFO",
    ) -> None:

        # Validate RAM replacement strategy
        if type(strategy) is not str:
            raise TypeError(
                "strategy must be a string"
            )

        if strategy not in ("FIFO", "LRU"):
            raise ValueError(
                f"unsupported strategy: {strategy}"
            )

        # Initialize paging components
        self._page_table = PageTable(
            page_count,
            frame_count,
        )

        self._translator = AddressTranslator(
            self._page_table,
            page_size,
        )

        self._strategy = strategy

        # RAM replacement order
        self._order: list[int] = []

        # Memory statistics
        self._page_hits = 0
        self._page_faults = 0
        self._replacements = 0

        # Optional TLB
        self._tlb = (
            None
            if tlb_capacity is None
            else TLB(
                tlb_capacity,
                strategy=tlb_strategy,
            )
        )

    # ==========================================
    # MEMORY PROPERTIES
    # ==========================================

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

        frames: list[int | None] = [
            None
        ] * self._page_table.frame_count

        for entry in self._page_table.entries:

            if entry.frame_number is not None:

                frames[entry.frame_number] = (
                    entry.page_number
                )

        return tuple(frames)

    # ==========================================
    # MEMORY STATISTICS
    # ==========================================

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

    # ==========================================
    # TLB PROPERTIES AND STATISTICS
    # ==========================================

    @property
    def tlb_enabled(self) -> bool:
        return self._tlb is not None

    @property
    def tlb_capacity(self) -> int | None:

        if self._tlb is None:
            return None

        return self._tlb.capacity

    @property
    def tlb_strategy(self) -> str | None:

        if self._tlb is None:
            return None

        return self._tlb.strategy

    @property
    def tlb_entries(self) -> tuple[TLBEntry, ...]:

        if self._tlb is None:
            return ()

        return self._tlb.entries

    @property
    def tlb_hits(self) -> int:

        if self._tlb is None:
            return 0

        return self._tlb.hits

    @property
    def tlb_misses(self) -> int:

        if self._tlb is None:
            return 0

        return self._tlb.misses

    @property
    def tlb_total_lookups(self) -> int:
        return self.tlb_hits + self.tlb_misses

    @property
    def tlb_hit_rate(self) -> float:

        if self._tlb is None:
            return 0.0

        return self._tlb.hit_rate

    @property
    def tlb_miss_rate(self) -> float:

        if self._tlb is None:
            return 0.0

        return self._tlb.miss_rate

    # ==========================================
    # MEMORY ACCESS
    # ==========================================

    def access(
        self,
        logical_address: int,
    ) -> MemoryAccessResult:
        """Process one logical memory access."""

        evicted_page = None

        tlb_hit = None
        cached_frame = None

        tlb_evicted_entry = None
        tlb_invalidated_entry = None

        # Step 1: TLB lookup
        if self._tlb is not None:

            # Validate address before changing counters
            page, offset = self._translator.split_address(
                logical_address
            )

            cached_frame = self._tlb.lookup(page)

            tlb_hit = cached_frame is not None

        # Step 2: Address translation
        try:

            if cached_frame is not None:

                # TLB HIT: direct translation
                translation = TranslationResult(
                    logical_address=logical_address,
                    page_number=page,
                    offset=offset,
                    frame_number=cached_frame,
                    physical_address=(
                        cached_frame * self.page_size
                        + offset
                    ),
                )

            else:

                # TLB MISS or disabled TLB
                translation = self._translator.translate(
                    logical_address
                )

        # Step 3: Handle page fault
        except PageFaultError as error:

            hit = False

            page = error.page_number

            free_frames = self._page_table.free_frames

            if free_frames:

                frame = free_frames[0]

            else:

                evicted_page = self._order.pop(0)

                frame = self._page_table.get_frame(
                    evicted_page
                )

                assert frame is not None

                # Invalidate stale TLB mapping
                # BEFORE reusing the physical frame
                if self._tlb is not None:

                    tlb_invalidated_entry = (
                        self._tlb.invalidate(
                            evicted_page
                        )
                    )

                self._page_table.unmap_page(
                    evicted_page
                )

                self._replacements += 1

            # Load the requested page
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

        # Step 4: Handle page hit
        else:

            hit = True

            self._page_hits += 1

            page = translation.page_number

            # RAM LRU must also update on TLB hits
            if self.strategy == "LRU":

                self._order.remove(page)

                self._order.append(page)

        # Step 5: Update TLB after a miss
        if self._tlb is not None and tlb_hit is False:

            tlb_evicted_entry = self._tlb.insert(
                translation.page_number,
                translation.frame_number,
            )

        # Step 6: Return an immutable snapshot
        return MemoryAccessResult(
            access_number=self.total_accesses,
            translation=translation,
            hit=hit,
            evicted_page=evicted_page,
            frames=self.frames,
            tlb_hit=tlb_hit,
            tlb_entries=self.tlb_entries,
            tlb_evicted_entry=tlb_evicted_entry,
            tlb_invalidated_entry=tlb_invalidated_entry,
        )
