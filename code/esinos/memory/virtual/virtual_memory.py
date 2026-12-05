
"""Virtual memory management and demand paging for ESINOS.

This module coordinates logical-to-physical address translation,
page table management, physical page replacement, and optional
TLB caching.

Supported RAM replacement policies:

    FIFO:
        Replace the oldest loaded page.

    LRU:
        Replace the least recently accessed page.

The optional TLB supports its own independent FIFO or LRU policy.

Physical memory contents are simulated through page-to-frame
mappings rather than actual stored bytes.
"""

from dataclasses import dataclass

from esinos.memory.paging.address_translation import (
    AddressTranslator,
    PageFaultError,
    TranslationResult,
)
from esinos.memory.paging.page_table import PageTable, PageTableEntry
from esinos.memory.tlb.tlb import TLB, TLBEntry


# ============================================================
# MEMORY ACCESS RESULT MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class MemoryAccessResult:
    """Represent an immutable snapshot of one completed memory access.

    Attributes:
        access_number: Sequential memory access number.
        translation: Complete logical-to-physical address translation.
        hit: Whether the requested page was already resident in RAM.
        evicted_page: Replaced physical page, if any.
        frames: Physical memory state after the access.
        tlb_hit: True for a TLB hit, False for a TLB miss,
            or None when the TLB is disabled.
        tlb_entries: TLB contents after the completed access.
        tlb_evicted_entry: Translation removed due to TLB capacity.
        tlb_invalidated_entry: Translation removed because its
            underlying physical page mapping became invalid.
    """

    access_number: int
    translation: TranslationResult
    hit: bool
    evicted_page: int | None
    frames: tuple[int | None, ...]

    # Optional TLB information.
    tlb_hit: bool | None = None
    tlb_entries: tuple[TLBEntry, ...] = ()
    tlb_evicted_entry: TLBEntry | None = None
    tlb_invalidated_entry: TLBEntry | None = None

    @property
    def page_fault(self) -> bool:
        """Return whether the requested page was absent from RAM."""
        return not self.hit

    @property
    def tlb_miss(self) -> bool:
        """Return whether an enabled TLB failed to find a translation."""
        return self.tlb_hit is False


# ============================================================
# VIRTUAL MEMORY MANAGER
# ============================================================


class VirtualMemoryManager:
    """Simulate demand paging with FIFO or LRU page replacement.

    The manager coordinates:

        - Logical address validation and translation.
        - Page table mappings.
        - Physical frame allocation.
        - Page fault handling.
        - FIFO or LRU page replacement.
        - Optional TLB caching and invalidation.
        - Memory access statistics.

    RAM and TLB replacement policies are configured independently.

    The page table is the authoritative source of physical memory
    mappings. Cached TLB translations must remain consistent with it.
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
        """Initialize the virtual memory subsystem.

        Args:
            page_count: Number of logical memory pages.
            frame_count: Number of physical memory frames.
            page_size: Size of each page and frame in bytes.
            strategy: RAM replacement policy.
            tlb_capacity: Maximum number of cached translations,
                or None to disable the TLB.
            tlb_strategy: Independent TLB replacement policy.
        """
        if type(strategy) is not str:
            raise TypeError("strategy must be a string")

        if strategy not in ("FIFO", "LRU"):
            raise ValueError(f"unsupported strategy: {strategy}")

        # Initialize the authoritative page table and translator.
        self._page_table = PageTable(
            page_count=page_count,
            frame_count=frame_count,
        )

        self._translator = AddressTranslator(
            page_table=self._page_table,
            page_size=page_size,
        )

        self._strategy = strategy

        # Maintain resident pages in replacement order:
        #
        # FIFO: oldest loaded to newest loaded.
        # LRU: least recently used to most recently used.
        self._order: list[int] = []

        # Physical memory access counters.
        self._page_hits = 0
        self._page_faults = 0
        self._replacements = 0

        # The TLB is enabled only when a capacity is provided.
        self._tlb = (
            None
            if tlb_capacity is None
            else TLB(tlb_capacity, strategy=tlb_strategy)
        )

    # ========================================================
    # 1. MEMORY CONFIGURATION AND STATE
    # ========================================================

    @property
    def strategy(self) -> str:
        """Return the RAM replacement policy."""
        return self._strategy

    @property
    def page_size(self) -> int:
        """Return the size of each page and frame in bytes."""
        return self._translator.page_size

    @property
    def logical_memory_size(self) -> int:
        """Return the total logical address space in bytes."""
        return self._translator.logical_memory_size

    @property
    def physical_memory_size(self) -> int:
        """Return the total physical memory capacity in bytes."""
        return self._translator.physical_memory_size

    @property
    def page_table_entries(self) -> tuple[PageTableEntry, ...]:
        """Return an immutable snapshot of the page table."""
        return self._page_table.entries

    @property
    def frames(self) -> tuple[int | None, ...]:
        """Return the current physical memory state.

        Each tuple position represents a physical frame.
        Its value is the resident logical page number, or None
        when the frame is unoccupied.
        """
        frames: list[int | None] = [
            None
        ] * self._page_table.frame_count

        # Reconstruct physical memory from the authoritative
        # page table instead of maintaining duplicate state.
        for entry in self._page_table.entries:
            if entry.frame_number is not None:
                frames[entry.frame_number] = entry.page_number

        return tuple(frames)

    # ========================================================
    # 2. PHYSICAL MEMORY STATISTICS
    # ========================================================

    @property
    def page_hits(self) -> int:
        """Return the number of accesses to resident pages."""
        return self._page_hits

    @property
    def page_faults(self) -> int:
        """Return the number of handled page faults."""
        return self._page_faults

    @property
    def replacements(self) -> int:
        """Return the number of physical page evictions."""
        return self._replacements

    @property
    def total_accesses(self) -> int:
        """Return the total number of completed memory accesses."""
        return self.page_hits + self.page_faults

    @property
    def hit_rate(self) -> float:
        """Return the percentage of accesses producing a RAM hit."""
        total = self.total_accesses

        if total == 0:
            return 0.0

        return self.page_hits / total * 100

    @property
    def fault_rate(self) -> float:
        """Return the percentage of accesses causing a page fault."""
        total = self.total_accesses

        if total == 0:
            return 0.0

        return self.page_faults / total * 100

    # ========================================================
    # 3. TLB CONFIGURATION AND STATE
    # ========================================================

    @property
    def tlb_enabled(self) -> bool:
        """Return whether TLB caching is enabled."""
        return self._tlb is not None

    @property
    def tlb_capacity(self) -> int | None:
        """Return the TLB capacity, or None when disabled."""
        if self._tlb is None:
            return None

        return self._tlb.capacity

    @property
    def tlb_strategy(self) -> str | None:
        """Return the TLB replacement policy, or None when disabled."""
        if self._tlb is None:
            return None

        return self._tlb.strategy

    @property
    def tlb_entries(self) -> tuple[TLBEntry, ...]:
        """Return the current cached translations."""
        if self._tlb is None:
            return ()

        return self._tlb.entries

    # ========================================================
    # 4. TLB PERFORMANCE STATISTICS
    # ========================================================

    @property
    def tlb_hits(self) -> int:
        """Return the number of successful TLB lookups."""
        if self._tlb is None:
            return 0

        return self._tlb.hits

    @property
    def tlb_misses(self) -> int:
        """Return the number of unsuccessful TLB lookups."""
        if self._tlb is None:
            return 0

        return self._tlb.misses

    @property
    def tlb_total_lookups(self) -> int:
        """Return the total number of completed TLB lookups."""
        return self.tlb_hits + self.tlb_misses

    @property
    def tlb_hit_rate(self) -> float:
        """Return the TLB hit rate as a percentage."""
        if self._tlb is None:
            return 0.0

        return self._tlb.hit_rate

    @property
    def tlb_miss_rate(self) -> float:
        """Return the TLB miss rate as a percentage."""
        if self._tlb is None:
            return 0.0

        return self._tlb.miss_rate

    # ========================================================
    # 5. PAGE FAULT HANDLING
    # ========================================================

    def _load_page(
        self,
        page_number: int,
    ) -> tuple[int | None, TLBEntry | None]:
        """Load a missing page into physical memory.

        A free frame is preferred whenever one is available.
        Otherwise, the first page in the current replacement
        order is evicted.

        Any stale TLB translation is invalidated before the
        victim's physical frame is reused.

        Returns:
            A tuple containing the evicted page and invalidated
            TLB entry. Either value may be None.
        """
        evicted_page = None
        invalidated_entry = None

        free_frames = self._page_table.free_frames

        if free_frames:
            # Select the lowest-numbered available frame.
            frame_number = free_frames[0]

        else:
            # Both FIFO and LRU select the first page in
            # the maintained RAM replacement order.
            evicted_page = self._order.pop(0)

            frame_number = self._page_table.get_frame(evicted_page)

            # Every page in the replacement order must be resident.
            assert frame_number is not None

            # Remove the cached translation before reusing the frame.
            if self._tlb is not None:
                invalidated_entry = self._tlb.invalidate(evicted_page)

            # Release the victim's page table mapping.
            self._page_table.unmap_page(evicted_page)

            self._replacements += 1

        # Install the requested page in the selected frame.
        self._page_table.map_page(page_number, frame_number)

        # Newly loaded pages become the newest entries.
        self._order.append(page_number)

        self._page_faults += 1

        return evicted_page, invalidated_entry

    # ========================================================
    # 6. PAGE HIT HANDLING
    # ========================================================

    def _record_page_hit(self, page_number: int) -> None:
        """Record a RAM hit and update the replacement order."""
        self._page_hits += 1

        # FIFO preserves the original loading order.
        # LRU refreshes recency after every successful access,
        # including accesses resolved directly through the TLB.
        if self.strategy == "LRU":
            self._order.remove(page_number)
            self._order.append(page_number)

    # ========================================================
    # 7. VIRTUAL MEMORY ACCESS
    # ========================================================

    def access(self, logical_address: int) -> MemoryAccessResult:
        """Process one logical memory access.

        The access pipeline performs:

            1. Optional TLB lookup.
            2. Logical-to-physical address translation.
            3. Page fault handling when necessary.
            4. RAM statistics and replacement order updates.
            5. TLB insertion after a cache miss.
            6. Creation of an immutable access snapshot.

        Invalid logical addresses are rejected before lookup
        counters or physical memory mappings are modified.
        """
        evicted_page = None

        tlb_hit = None
        cached_frame = None

        tlb_evicted_entry = None
        tlb_invalidated_entry = None

        # ----------------------------------------------------
        # Step 1: Optional TLB lookup
        # ----------------------------------------------------

        if self._tlb is not None:
            # Validate and decompose the address before lookup.
            page_number, offset = self._translator.split_address(
                logical_address
            )

            cached_frame = self._tlb.lookup(page_number)

            # Frame zero is valid. Only None represents a miss.
            tlb_hit = cached_frame is not None

        # ----------------------------------------------------
        # Step 2: Address translation
        # ----------------------------------------------------

        try:
            if cached_frame is not None:
                # TLB hit: bypass the page table lookup.
                translation = TranslationResult(
                    logical_address=logical_address,
                    page_number=page_number,
                    offset=offset,
                    frame_number=cached_frame,
                    physical_address=(
                        cached_frame * self.page_size + offset
                    ),
                )

            else:
                # TLB miss or disabled TLB: consult the page table.
                translation = self._translator.translate(logical_address)

        # ----------------------------------------------------
        # Step 3: Page fault handling
        # ----------------------------------------------------

        except PageFaultError as error:
            hit = False

            (
                evicted_page,
                tlb_invalidated_entry,
            ) = self._load_page(error.page_number)

            # Retry translation after installing the missing page.
            translation = self._translator.translate(logical_address)

        # ----------------------------------------------------
        # Step 4: Page hit handling
        # ----------------------------------------------------

        else:
            hit = True

            self._record_page_hit(translation.page_number)

        # ----------------------------------------------------
        # Step 5: TLB insertion
        # ----------------------------------------------------

        # Cache the resolved translation after a TLB miss,
        # regardless of whether a physical page fault occurred.
        if self._tlb is not None and tlb_hit is False:
            tlb_evicted_entry = self._tlb.insert(
                translation.page_number,
                translation.frame_number,
            )

        # ----------------------------------------------------
        # Step 6: Immutable access snapshot
        # ----------------------------------------------------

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
