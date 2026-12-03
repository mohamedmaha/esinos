
from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.tlb import TLBEntry

from esinos.memory.virtual_memory import (
    VirtualMemoryManager,
)

from esinos.memory.virtual_memory_simulation import (
    VirtualMemorySimulation,
)


@dataclass(frozen=True, slots=True)
class TLBSimulationResult:
    """Represent a complete TLB-enabled simulation."""

    memory: VirtualMemorySimulation
    tlb_capacity: int
    tlb_strategy: str
    tlb_entries: tuple[TLBEntry, ...]

    @property
    def total_accesses(self) -> int:
        return self.memory.total_accesses

    @property
    def tlb_hits(self) -> int:
        return sum(
            access.tlb_hit is True
            for access in self.memory.accesses
        )

    @property
    def tlb_misses(self) -> int:
        return sum(
            access.tlb_hit is False
            for access in self.memory.accesses
        )

    @property
    def tlb_evictions(self) -> int:
        return sum(
            access.tlb_evicted_entry is not None
            for access in self.memory.accesses
        )

    @property
    def tlb_invalidations(self) -> int:
        return sum(
            access.tlb_invalidated_entry is not None
            for access in self.memory.accesses
        )

    @property
    def tlb_hit_rate(self) -> float:

        if self.total_accesses == 0:
            return 0.0

        return (
            self.tlb_hits
            / self.total_accesses
            * 100
        )

    @property
    def tlb_miss_rate(self) -> float:

        if self.total_accesses == 0:
            return 0.0

        return (
            self.tlb_misses
            / self.total_accesses
            * 100
        )

    @property
    def resident_page_misses(self) -> int:
        """TLB misses without a physical page fault."""

        return sum(
            access.tlb_miss and access.hit
            for access in self.memory.accesses
        )


def simulate_with_tlb(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    ram_strategy: str = "FIFO",
    tlb_capacity: int = 2,
    tlb_strategy: str = "FIFO",
) -> TLBSimulationResult:
    """Execute a complete memory simulation with TLB."""

    if type(tlb_capacity) is not int:
        raise TypeError(
            "tlb_capacity must be an integer"
        )

    if isinstance(addresses, (str, bytes)):
        raise TypeError(
            "addresses must contain integers"
        )

    addresses = tuple(addresses)

    manager = VirtualMemoryManager(
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        strategy=ram_strategy,
        tlb_capacity=tlb_capacity,
        tlb_strategy=tlb_strategy,
    )

    accesses = tuple(
        manager.access(address)
        for address in addresses
    )

    memory = VirtualMemorySimulation(
        strategy=ram_strategy,
        page_size=page_size,
        accesses=accesses,
        page_table_entries=manager.page_table_entries,
        frames=manager.frames,
    )

    return TLBSimulationResult(
        memory=memory,
        tlb_capacity=tlb_capacity,
        tlb_strategy=tlb_strategy,
        tlb_entries=manager.tlb_entries,
    )


def compare_tlb_policies(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    ram_strategy: str = "FIFO",
    tlb_capacity: int = 2,
) -> tuple[TLBSimulationResult, TLBSimulationResult]:
    """Compare FIFO and LRU TLB policies."""

    if isinstance(addresses, (str, bytes)):
        raise TypeError(
            "addresses must contain integers"
        )

    addresses = tuple(addresses)

    fifo = simulate_with_tlb(
        addresses,
        page_count,
        frame_count,
        page_size,
        ram_strategy,
        tlb_capacity,
        "FIFO",
    )

    lru = simulate_with_tlb(
        addresses,
        page_count,
        frame_count,
        page_size,
        ram_strategy,
        tlb_capacity,
        "LRU",
    )

    return fifo, lru
