
from collections import OrderedDict
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TLBEntry:
    """Represent a cached virtual-to-physical mapping."""

    page_number: int
    frame_number: int

    def __post_init__(self) -> None:

        if type(self.page_number) is not int:
            raise TypeError(
                "page_number must be an integer"
            )

        if self.page_number < 0:
            raise ValueError(
                "page_number cannot be negative"
            )

        if type(self.frame_number) is not int:
            raise TypeError(
                "frame_number must be an integer"
            )

        if self.frame_number < 0:
            raise ValueError(
                "frame_number cannot be negative"
            )


class TLB:
    """
    Simulate a bounded Translation Lookaside Buffer.

    Supports FIFO and LRU replacement policies.
    """

    def __init__(
        self,
        capacity: int,
        strategy: str = "FIFO",
    ) -> None:

        if type(capacity) is not int:
            raise TypeError(
                "capacity must be an integer"
            )

        if capacity <= 0:
            raise ValueError(
                "capacity must be positive"
            )

        if type(strategy) is not str:
            raise TypeError(
                "strategy must be a string"
            )

        if strategy not in ("FIFO", "LRU"):
            raise ValueError(
                f"unsupported strategy: {strategy}"
            )

        self._capacity = capacity
        self._strategy = strategy

        self._entries: OrderedDict[int, TLBEntry] = (
            OrderedDict()
        )

        self._hits = 0
        self._misses = 0

    # ==========================================
    # CACHE PROPERTIES
    # ==========================================

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def strategy(self) -> str:
        return self._strategy

    @property
    def entries(self) -> tuple[TLBEntry, ...]:
        return tuple(self._entries.values())

    @property
    def size(self) -> int:
        return len(self._entries)

    @property
    def is_full(self) -> bool:
        return self.size == self.capacity

    # ==========================================
    # STATISTICS
    # ==========================================

    @property
    def hits(self) -> int:
        return self._hits

    @property
    def misses(self) -> int:
        return self._misses

    @property
    def total_lookups(self) -> int:
        return self.hits + self.misses

    @property
    def hit_rate(self) -> float:

        if self.total_lookups == 0:
            return 0.0

        return (
            self.hits
            / self.total_lookups
            * 100
        )

    @property
    def miss_rate(self) -> float:

        if self.total_lookups == 0:
            return 0.0

        return (
            self.misses
            / self.total_lookups
            * 100
        )

    # ==========================================
    # VALIDATION
    # ==========================================

    @staticmethod
    def _validate_page(page_number: int) -> None:

        if type(page_number) is not int:
            raise TypeError(
                "page_number must be an integer"
            )

        if page_number < 0:
            raise ValueError(
                "page_number cannot be negative"
            )

    # ==========================================
    # LOOKUP
    # ==========================================

    def lookup(
        self,
        page_number: int,
    ) -> int | None:
        """Return the cached frame, or None on a miss."""

        self._validate_page(page_number)

        entry = self._entries.get(page_number)

        if entry is None:

            self._misses += 1

            return None

        self._hits += 1

        if self.strategy == "LRU":

            self._entries.move_to_end(
                page_number
            )

        return entry.frame_number

    # ==========================================
    # INSERTION AND REPLACEMENT
    # ==========================================

    def insert(
        self,
        page_number: int,
        frame_number: int,
    ) -> TLBEntry | None:
        """
        Insert or update a cached mapping.

        Return the evicted entry, if any.
        """

        entry = TLBEntry(
            page_number,
            frame_number,
        )

        if page_number in self._entries:

            self._entries[page_number] = entry

            if self.strategy == "LRU":

                self._entries.move_to_end(
                    page_number
                )

            return None

        evicted = None

        if self.is_full:

            _, evicted = self._entries.popitem(
                last=False
            )

        self._entries[page_number] = entry

        return evicted

    # ==========================================
    # INVALIDATION
    # ==========================================

    def invalidate(
        self,
        page_number: int,
    ) -> TLBEntry | None:
        """Remove a cached mapping if present."""

        self._validate_page(page_number)

        return self._entries.pop(
            page_number,
            None,
        )

    def clear(self) -> None:
        """Remove all entries, preserving statistics."""

        self._entries.clear()

    def reset_statistics(self) -> None:
        """Reset counters without removing mappings."""

        self._hits = 0
        self._misses = 0
