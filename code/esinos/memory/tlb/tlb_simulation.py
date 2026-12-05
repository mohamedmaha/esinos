
"""TLB-enabled virtual memory simulation for ESINOS.

This module integrates the Translation Lookaside Buffer (TLB)
with the virtual memory manager.

It provides complete simulation results, TLB performance statistics,
and comparative analysis of FIFO and LRU TLB replacement policies.

The RAM replacement strategy and the TLB replacement policy
are configured independently.

All reported hit and miss rates are expressed as percentages.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.tlb.tlb import TLBEntry
from esinos.memory.virtual.virtual_memory import VirtualMemoryManager
from esinos.memory.virtual.virtual_memory_simulation import VirtualMemorySimulation


# ============================================================
# TLB SIMULATION RESULT MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class TLBSimulationResult:
    """Represent a complete TLB-enabled virtual memory simulation.

    Attributes:
        memory: Complete virtual memory simulation result.
        tlb_capacity: Maximum number of cached translations.
        tlb_strategy: TLB replacement policy.
        tlb_entries: Final snapshot of the TLB entries.

    TLB statistics are derived from the recorded memory accesses
    rather than maintained as separate counters.
    """

    memory: VirtualMemorySimulation
    tlb_capacity: int
    tlb_strategy: str
    tlb_entries: tuple[TLBEntry, ...]

    # ========================================================
    # 1. ACCESS STATISTICS
    # ========================================================

    @property
    def total_accesses(self) -> int:
        """Return the total number of simulated memory accesses."""
        return self.memory.total_accesses

    @property
    def tlb_hits(self) -> int:
        """Return the number of successful TLB lookups."""

        # Explicit comparison distinguishes TLB hits from
        # accesses performed without an enabled TLB.
        return sum(
            access.tlb_hit is True
            for access in self.memory.accesses
        )

    @property
    def tlb_misses(self) -> int:
        """Return the number of unsuccessful TLB lookups."""

        # None represents an access without TLB participation.
        # Only False represents an actual TLB miss.
        return sum(
            access.tlb_hit is False
            for access in self.memory.accesses
        )

    # ========================================================
    # 2. TLB REPLACEMENT AND INVALIDATION STATISTICS
    # ========================================================

    @property
    def tlb_evictions(self) -> int:
        """Return the number of capacity-driven TLB evictions.

        An eviction occurs when a cached translation is removed
        to make room for another translation.
        """
        return sum(
            access.tlb_evicted_entry is not None
            for access in self.memory.accesses
        )

    @property
    def tlb_invalidations(self) -> int:
        """Return the number of invalidated TLB translations.

        An invalidation occurs when a cached translation is
        removed because its underlying page mapping is no
        longer valid.
        """
        return sum(
            access.tlb_invalidated_entry is not None
            for access in self.memory.accesses
        )

    # ========================================================
    # 3. TLB PERFORMANCE RATES
    # ========================================================

    @property
    def tlb_hit_rate(self) -> float:
        """Return the percentage of accesses producing a TLB hit."""
        total = self.total_accesses

        if total == 0:
            return 0.0

        return self.tlb_hits / total * 100

    @property
    def tlb_miss_rate(self) -> float:
        """Return the percentage of accesses producing a TLB miss."""
        total = self.total_accesses

        if total == 0:
            return 0.0

        return self.tlb_misses / total * 100

    # ========================================================
    # 4. RESIDENT PAGE MISS STATISTICS
    # ========================================================

    @property
    def resident_page_misses(self) -> int:
        """Return TLB misses that do not cause physical page faults.

        The requested translation is absent from the TLB,
        but the corresponding page is already resident in RAM.

        This statistic distinguishes page table lookups from
        accesses requiring page fault handling.
        """
        return sum(
            access.tlb_miss and access.hit
            for access in self.memory.accesses
        )


# ============================================================
# TLB-ENABLED VIRTUAL MEMORY SIMULATION
# ============================================================


def simulate_with_tlb(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    ram_strategy: str = "FIFO",
    tlb_capacity: int = 2,
    tlb_strategy: str = "FIFO",
) -> TLBSimulationResult:
    """Execute a complete virtual memory simulation with a TLB.

    Args:
        addresses: Iterable of logical memory addresses.
        page_count: Number of logical pages.
        frame_count: Number of physical memory frames.
        page_size: Size of each page and frame in bytes.
        ram_strategy: Physical memory replacement strategy.
        tlb_capacity: Maximum number of cached translations.
        tlb_strategy: TLB replacement policy.

    Returns:
        A complete simulation result containing the memory access
        history, final memory state, and final TLB contents.

    Detailed configuration and address validation are delegated
    to the virtual memory manager and its underlying components.
    """

    # Validate the TLB capacity type before processing addresses.
    if type(tlb_capacity) is not int:
        raise TypeError("tlb_capacity must be an integer")

    if isinstance(addresses, (str, bytes)):
        raise TypeError("addresses must contain integers")

    # Materialize the iterable once to support generators.
    addresses = tuple(addresses)

    # Create an independent memory manager with an enabled TLB.
    manager = VirtualMemoryManager(
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        strategy=ram_strategy,
        tlb_capacity=tlb_capacity,
        tlb_strategy=tlb_strategy,
    )

    # Execute every logical memory access in workload order.
    # Each access records RAM and TLB events.
    accesses = tuple(
        manager.access(address)
        for address in addresses
    )

    # Capture the complete virtual memory simulation state.
    memory = VirtualMemorySimulation(
        strategy=ram_strategy,
        page_size=page_size,
        accesses=accesses,
        page_table_entries=manager.page_table_entries,
        frames=manager.frames,
    )

    # Combine the memory simulation with its TLB configuration
    # and final cached translations.
    return TLBSimulationResult(
        memory=memory,
        tlb_capacity=tlb_capacity,
        tlb_strategy=tlb_strategy,
        tlb_entries=manager.tlb_entries,
    )


# ============================================================
# TLB POLICY COMPARISON
# ============================================================


def compare_tlb_policies(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    ram_strategy: str = "FIFO",
    tlb_capacity: int = 2,
) -> tuple[TLBSimulationResult, TLBSimulationResult]:
    """Compare FIFO and LRU TLB replacement policies.

    Both simulations use the same logical addresses, page size,
    physical memory capacity, RAM replacement strategy, and
    TLB capacity.

    Only the TLB replacement policy changes.

    Each simulation starts with an independent memory manager
    and an empty TLB.

    Returns:
        A tuple containing the FIFO result followed by the
        LRU result.
    """
    if isinstance(addresses, (str, bytes)):
        raise TypeError("addresses must contain integers")

    # Preserve the same workload for both simulations,
    # including when the input is a single-use generator.
    addresses = tuple(addresses)

    fifo = simulate_with_tlb(
        addresses=addresses,
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        ram_strategy=ram_strategy,
        tlb_capacity=tlb_capacity,
        tlb_strategy="FIFO",
    )

    lru = simulate_with_tlb(
        addresses=addresses,
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        ram_strategy=ram_strategy,
        tlb_capacity=tlb_capacity,
        tlb_strategy="LRU",
    )

    return fifo, lru
