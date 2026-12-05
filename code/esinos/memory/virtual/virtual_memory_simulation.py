
from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTableEntry

from esinos.memory.virtual.virtual_memory import VirtualMemoryManager
from esinos.memory.virtual.virtual_memory import MemoryAccessResult

from esinos.memory.virtual.virtual_memory_optimal import simulate_virtual_memory_optimal


@dataclass(frozen=True, slots=True)
class VirtualMemorySimulation:
    """Unified result for FIFO, LRU and OPT simulations."""

    strategy: str
    page_size: int

    accesses: tuple[MemoryAccessResult, ...]
    page_table_entries: tuple[PageTableEntry, ...]
    frames: tuple[int | None, ...]

    @property
    def page_count(self) -> int:
        return len(self.page_table_entries)

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    @property
    def logical_memory_size(self) -> int:
        return self.page_count * self.page_size

    @property
    def physical_memory_size(self) -> int:
        return self.frame_count * self.page_size

    @property
    def total_accesses(self) -> int:
        return len(self.accesses)

    @property
    def page_hits(self) -> int:
        return sum(
            access.hit for access in self.accesses
        )

    @property
    def page_faults(self) -> int:
        return self.total_accesses - self.page_hits

    @property
    def replacements(self) -> int:
        return sum(
            access.evicted_page is not None
            for access in self.accesses
        )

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


def simulate_virtual_memory(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
    strategy: str = "FIFO",
) -> VirtualMemorySimulation:
    """Run a complete virtual memory simulation."""

    # Step 1: Validate strategy
    if type(strategy) is not str:
        raise TypeError(
            "strategy must be a string"
        )

    if strategy not in ("FIFO", "LRU", "OPT"):
        raise ValueError(
            f"unsupported strategy: {strategy}"
        )

    # Step 2: Validate the address sequence
    if isinstance(addresses, (str, bytes)):
        raise TypeError(
            "addresses must contain integers"
        )

    addresses = tuple(addresses)

    # Step 3: Handle Optimal simulation
    if strategy == "OPT":

        result = simulate_virtual_memory_optimal(
            addresses=addresses,
            page_count=page_count,
            frame_count=frame_count,
            page_size=page_size,
        )

        return VirtualMemorySimulation(
            strategy=strategy,
            page_size=page_size,
            accesses=result.accesses,
            page_table_entries=result.page_table_entries,
            frames=result.frames,
        )

    # Step 4: Handle FIFO and LRU simulations
    manager = VirtualMemoryManager(
        page_count=page_count,
        frame_count=frame_count,
        page_size=page_size,
        strategy=strategy,
    )

    accesses = tuple(
        manager.access(address)
        for address in addresses
    )

    # Step 5: Return a unified immutable result
    return VirtualMemorySimulation(
        strategy=strategy,
        page_size=page_size,
        accesses=accesses,
        page_table_entries=manager.page_table_entries,
        frames=manager.frames,
    )
