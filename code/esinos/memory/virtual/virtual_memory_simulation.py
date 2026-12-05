
"""Unified virtual memory simulation for ESINOS.

This module provides a common simulation interface for FIFO, LRU,
and Optimal (OPT) page replacement strategies.

FIFO and LRU process memory accesses sequentially through the
virtual memory manager. OPT uses the complete reference sequence
to determine optimal replacement decisions before replaying them.

All strategies produce a unified result containing address
translations, memory snapshots, page table mappings, and
performance statistics.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTableEntry
from esinos.memory.virtual.virtual_memory import (
    MemoryAccessResult,
    VirtualMemoryManager,
)
from esinos.memory.virtual.virtual_memory_optimal import (
    simulate_virtual_memory_optimal,
)


# ============================================================
# VIRTUAL MEMORY SIMULATION RESULT
# ============================================================


@dataclass(frozen=True, slots=True)
class VirtualMemorySimulation:
    """Represent a unified virtual memory simulation result.

    Attributes:
        strategy: Page replacement algorithm identifier.
        page_size: Size of each page and frame in bytes.
        accesses: Ordered history of simulated memory accesses.
        page_table_entries: Final snapshot of the page table.
        frames: Final physical memory state.

    Performance statistics are derived from the recorded access
    history rather than maintained as separate counters.

    All hit and fault rates are expressed as percentages.
    """

    strategy: str
    page_size: int

    accesses: tuple[MemoryAccessResult, ...]
    page_table_entries: tuple[PageTableEntry, ...]
    frames: tuple[int | None, ...]

    # ========================================================
    # 1. MEMORY CONFIGURATION
    # ========================================================

    @property
    def page_count(self) -> int:
        """Return the number of logical memory pages."""
        return len(self.page_table_entries)

    @property
    def frame_count(self) -> int:
        """Return the number of physical memory frames."""
        return len(self.frames)

    @property
    def logical_memory_size(self) -> int:
        """Return the total logical address space in bytes."""
        return self.page_count * self.page_size

    @property
    def physical_memory_size(self) -> int:
        """Return the total physical memory capacity in bytes."""
        return self.frame_count * self.page_size

    # ========================================================
    # 2. MEMORY ACCESS STATISTICS
    # ========================================================

    @property
    def total_accesses(self) -> int:
        """Return the total number of simulated memory accesses."""
        return len(self.accesses)

    @property
    def page_hits(self) -> int:
        """Return the number of accesses to resident pages."""
        return sum(access.hit for access in self.accesses)

    @property
    def page_faults(self) -> int:
        """Return the number of accesses to non-resident pages."""
        return self.total_accesses - self.page_hits

    @property
    def replacements(self) -> int:
        """Return the number of physical page evictions.

        Loading a page into a free frame causes a page fault
        but does not count as a replacement.
        """
        # Page zero is valid and must be counted when evicted.
        return sum(
            access.evicted_page is not None
            for access in self.accesses
        )

    # ========================================================
    # 3. PERFORMANCE RATES
    # ========================================================

    @property
    def hit_rate(self) -> float:
        """Return the percentage of accesses producing a page hit."""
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


# ============================================================
# UNIFIED VIRTUAL MEMORY SIMULATION
# ============================================================


def simulate_virtual_memory(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    strategy: str = "FIFO",
) -> VirtualMemorySimulation:
    """Execute a complete virtual memory simulation.

    Supported replacement strategies:
        FIFO: Replace the oldest loaded page.
        LRU: Replace the least recently accessed page.
        OPT: Replace the page whose next access is farthest away.

    Args:
        addresses: Iterable of logical memory addresses.
        page_count: Number of logical memory pages.
        frame_count: Number of physical memory frames.
        page_size: Size of each page and frame in bytes.
        strategy: Page replacement strategy.

    Returns:
        A unified simulation result containing the complete
        access history, final page table, and physical frames.

    Configuration and address validation are delegated to the
    corresponding simulation components.

    This function runs simulations without an enabled TLB.
    """

    # ========================================================
    # 1. REPLACEMENT STRATEGY VALIDATION
    # ========================================================

    if type(strategy) is not str:
        raise TypeError("strategy must be a string")

    if strategy not in ("FIFO", "LRU", "OPT"):
        raise ValueError(f"unsupported strategy: {strategy}")

    # ========================================================
    # 2. LOGICAL ADDRESS SEQUENCE PREPARATION
    # ========================================================

    if isinstance(addresses, (str, bytes)):
        raise TypeError("addresses must contain integers")

    # Materialize the workload once to support generators and
    # provide the complete sequence required by OPT.
    addresses = tuple(addresses)

    # ========================================================
    # 3. OPTIMAL VIRTUAL MEMORY SIMULATION
    # ========================================================

    if strategy == "OPT":
        # OPT requires future knowledge of the complete workload
        # and therefore uses a dedicated simulation engine.
        result = simulate_virtual_memory_optimal(
            addresses=addresses,
            page_count=page_count,
            frame_count=frame_count,
            page_size=page_size,
        )

        # Adapt the specialized OPT result to the common interface
        # used by reports and other application components.
        return VirtualMemorySimulation(
            strategy=strategy,
            page_size=page_size,
            accesses=result.accesses,
            page_table_entries=result.page_table_entries,
            frames=result.frames,
        )

    # ========================================================
    # 4. FIFO AND LRU VIRTUAL MEMORY SIMULATION
    # ========================================================

    # FIFO and LRU process references sequentially without
    # requiring knowledge of future memory accesses.
    manager = VirtualMemoryManager(
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        strategy=strategy,
    )

    # Execute every logical address in workload order and
    # preserve its translation and replacement information.
    accesses = tuple(
        manager.access(address)
        for address in addresses
    )

    # ========================================================
    # 5. FINAL SIMULATION RESULT
    # ========================================================

    return VirtualMemorySimulation(
        strategy=strategy,
        page_size=page_size,
        accesses=accesses,
        page_table_entries=manager.page_table_entries,
        frames=manager.frames,
    )
