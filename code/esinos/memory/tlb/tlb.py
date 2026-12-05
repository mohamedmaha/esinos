
"""Translation Lookaside Buffer management for ESINOS.

The TLB is a bounded cache of logical page-to-physical frame
translations used to accelerate address translation.

Two replacement policies are supported:

    FIFO:
        Evict the oldest inserted translation.

    LRU:
        Evict the least recently accessed translation.

An OrderedDict maintains the cache ordering and provides efficient
lookup, insertion, replacement, and invalidation operations.

Page table consistency and physical memory management remain the
responsibility of the virtual memory manager.
"""

from collections import OrderedDict
from dataclasses import dataclass


# ============================================================
# INDEX VALIDATION
# ============================================================


def _validate_index(name: str, value: int) -> None:
    """Ensure that a page or frame index is a non-negative integer."""

    # Exact integer comparison also rejects boolean values.
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")

    if value < 0:
        raise ValueError(f"{name} cannot be negative")


# ============================================================
# TLB ENTRY MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class TLBEntry:
    """Represent an immutable cached address translation.

    Attributes:
        page_number: Logical page identifier.
        frame_number: Associated physical memory frame.

    Both indices are zero-based and non-negative.
    Their upper boundaries are enforced by the memory subsystem.
    """

    page_number: int
    frame_number: int

    def __post_init__(self) -> None:
        """Validate the logical page and physical frame indices."""
        _validate_index("page_number", self.page_number)
        _validate_index("frame_number", self.frame_number)


# ============================================================
# TRANSLATION LOOKASIDE BUFFER
# ============================================================


class TLB:
    """Simulate a bounded translation cache with FIFO or LRU.

    Cache entries are indexed by logical page number.

    The internal ordering represents insertion order for FIFO
    and access recency for LRU.

    The leftmost entry is the next replacement candidate,
    while the rightmost entry is the newest or most recently
    accessed translation, depending on the selected policy.
    """

    def __init__(
        self,
        capacity: int,
        strategy: str = "FIFO",
    ) -> None:
        """Initialize an empty TLB with the requested configuration.

        Args:
            capacity: Maximum number of cached translations.
            strategy: Replacement policy, either FIFO or LRU.

        Raises:
            TypeError: If a configuration parameter has an invalid type.
            ValueError: If capacity or strategy is invalid.
        """
        if type(capacity) is not int:
            raise TypeError("capacity must be an integer")

        if capacity <= 0:
            raise ValueError("capacity must be positive")

        if type(strategy) is not str:
            raise TypeError("strategy must be a string")

        if strategy not in ("FIFO", "LRU"):
            raise ValueError(f"unsupported strategy: {strategy}")

        self._capacity = capacity
        self._strategy = strategy

        # Cache entries are ordered from the oldest replacement
        # candidate to the newest or most recently accessed entry.
        self._entries: OrderedDict[int, TLBEntry] = OrderedDict()

        # Only lookup operations update these counters.
        self._hits = 0
        self._misses = 0

    # ========================================================
    # 1. CACHE CONFIGURATION AND STATE
    # ========================================================

    @property
    def capacity(self) -> int:
        """Return the maximum number of cached translations."""
        return self._capacity

    @property
    def strategy(self) -> str:
        """Return the configured replacement policy."""
        return self._strategy

    @property
    def entries(self) -> tuple[TLBEntry, ...]:
        """Return an immutable snapshot in replacement order."""
        return tuple(self._entries.values())

    @property
    def size(self) -> int:
        """Return the current number of cached translations."""
        return len(self._entries)

    @property
    def is_full(self) -> bool:
        """Return whether the cache has reached its capacity."""
        return self.size == self.capacity

    # ========================================================
    # 2. LOOKUP STATISTICS
    # ========================================================

    @property
    def hits(self) -> int:
        """Return the number of successful TLB lookups."""
        return self._hits

    @property
    def misses(self) -> int:
        """Return the number of unsuccessful TLB lookups."""
        return self._misses

    @property
    def total_lookups(self) -> int:
        """Return the total number of completed TLB lookups."""
        return self.hits + self.misses

    @property
    def hit_rate(self) -> float:
        """Return the percentage of successful TLB lookups."""
        total = self.total_lookups

        if total == 0:
            return 0.0

        return self.hits / total * 100

    @property
    def miss_rate(self) -> float:
        """Return the percentage of unsuccessful TLB lookups."""
        total = self.total_lookups

        if total == 0:
            return 0.0

        return self.misses / total * 100

    # ========================================================
    # 3. PAGE VALIDATION
    # ========================================================

    @staticmethod
    def _validate_page(page_number: int) -> None:
        """Validate a logical page index before a cache operation."""
        _validate_index("page_number", page_number)

    # ========================================================
    # 4. TRANSLATION LOOKUP
    # ========================================================

    def lookup(self, page_number: int) -> int | None:
        """Look up the physical frame associated with a logical page.

        A successful lookup increments the hit counter.
        An unsuccessful lookup increments the miss counter.

        LRU refreshes the access recency of a found entry,
        while FIFO preserves its original insertion order.

        Returns:
            The cached physical frame, or None on a TLB miss.
        """
        self._validate_page(page_number)

        entry = self._entries.get(page_number)

        if entry is None:
            self._misses += 1
            return None

        self._hits += 1

        # Only LRU changes replacement order after a hit.
        if self.strategy == "LRU":
            self._entries.move_to_end(page_number)

        return entry.frame_number

    # ========================================================
    # 5. INSERTION AND CACHE REPLACEMENT
    # ========================================================

    def insert(
        self,
        page_number: int,
        frame_number: int,
    ) -> TLBEntry | None:
        """Insert or update a cached page-to-frame translation.

        Updating an existing entry does not consume another slot.

        FIFO preserves the insertion order of an updated entry.
        LRU treats the updated entry as the most recently used.

        When the cache is full, a new translation replaces the
        first entry in the current replacement order.

        Returns:
            The evicted TLBEntry, or None if no eviction occurs.
        """

        # Validate the complete mapping before modifying the cache.
        entry = TLBEntry(page_number, frame_number)

        # Update an existing mapping without evicting another entry.
        if page_number in self._entries:
            self._entries[page_number] = entry

            if self.strategy == "LRU":
                self._entries.move_to_end(page_number)

            return None

        evicted = None

        # Both policies evict the leftmost entry when the cache
        # is full. The maintained ordering determines the victim.
        if self.is_full:
            _, evicted = self._entries.popitem(last=False)

        # Newly inserted mappings are placed at the end.
        self._entries[page_number] = entry

        return evicted

    # ========================================================
    # 6. TRANSLATION INVALIDATION
    # ========================================================

    def invalidate(self, page_number: int) -> TLBEntry | None:
        """Remove a cached translation if it exists.

        Invalidation does not modify lookup statistics.

        This operation allows the virtual memory manager to remove
        translations whose underlying page mappings are no longer
        valid.

        Returns:
            The removed entry, or None if the page was not cached.
        """
        self._validate_page(page_number)

        return self._entries.pop(page_number, None)

    # ========================================================
    # 7. CACHE AND STATISTICS RESET
    # ========================================================

    def clear(self) -> None:
        """Remove all cached translations while preserving counters."""
        self._entries.clear()

    def reset_statistics(self) -> None:
        """Reset lookup counters without removing cached mappings."""
        self._hits = 0
        self._misses = 0
