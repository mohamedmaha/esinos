
"""Optimal virtual memory simulation for ESINOS.

This module integrates the Optimal (OPT) page replacement algorithm
with demand paging and logical-to-physical address translation.

Unlike online replacement policies such as FIFO and LRU, OPT requires
the complete memory access sequence before the simulation begins.

Replacement decisions are computed by the existing OPT algorithm
and replayed through the page table to reconstruct the corresponding
physical address translations.

This simulation operates without a TLB.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.page_table import PageTable, PageTableEntry
from esinos.memory.replacement.optimal import simulate_optimal
from esinos.memory.replacement.replacement_result import PageReplacementResult
from esinos.memory.virtual.virtual_memory import MemoryAccessResult


# ============================================================
# OPTIMAL VIRTUAL MEMORY RESULT MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class OptimalMemoryResult:
    """Represent a complete Optimal virtual memory simulation.

    Attributes:
        page_size: Size of each page and physical frame in bytes.
        replacement: Complete OPT page replacement result.
        accesses: Ordered history of translated memory accesses.
        page_table_entries: Final snapshot of the page table.

    Replacement statistics are delegated to the underlying
    PageReplacementResult to avoid duplicating calculations.
    """

    page_size: int
    replacement: PageReplacementResult
    accesses: tuple[MemoryAccessResult, ...]
    page_table_entries: tuple[PageTableEntry, ...]

    # ========================================================
    # 1. SIMULATION CONFIGURATION
    # ========================================================

    @property
    def strategy(self) -> str:
        """Return the replacement algorithm identifier."""
        return self.replacement.algorithm

    @property
    def total_accesses(self) -> int:
        """Return the total number of simulated memory accesses."""
        return len(self.accesses)

    # ========================================================
    # 2. PAGE REPLACEMENT STATISTICS
    # ========================================================

    @property
    def page_hits(self) -> int:
        """Return the number of accesses to resident pages."""
        return self.replacement.page_hits

    @property
    def page_faults(self) -> int:
        """Return the number of accesses to non-resident pages."""
        return self.replacement.page_faults

    @property
    def replacements(self) -> int:
        """Return the number of physical page evictions."""
        return self.replacement.replacements

    @property
    def hit_rate(self) -> float:
        """Return the percentage of accesses producing a page hit."""
        return self.replacement.hit_rate

    @property
    def fault_rate(self) -> float:
        """Return the percentage of accesses causing a page fault."""
        return self.replacement.fault_rate

    # ========================================================
    # 3. FINAL PHYSICAL MEMORY STATE
    # ========================================================

    @property
    def frames(self) -> tuple[int | None, ...]:
        """Return the final state of the physical memory frames."""
        return self.replacement.final_frames

    # ========================================================
    # 4. MEMORY CAPACITY
    # ========================================================

    @property
    def logical_memory_size(self) -> int:
        """Return the total logical address space in bytes."""
        return len(self.page_table_entries) * self.page_size

    @property
    def physical_memory_size(self) -> int:
        """Return the total physical memory capacity in bytes."""
        return self.replacement.frame_count * self.page_size


# ============================================================
# OPTIMAL VIRTUAL MEMORY SIMULATION
# ============================================================


def simulate_virtual_memory_optimal(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
) -> OptimalMemoryResult:
    """Simulate demand paging using Optimal page replacement.

    The complete logical address sequence must be available before
    simulation because OPT selects victims using future references.

    Args:
        addresses: Iterable of logical memory addresses.
        page_count: Number of logical pages.
        frame_count: Number of physical memory frames.
        page_size: Size of each page and frame in bytes.

    Returns:
        A complete simulation result containing page replacement
        decisions, address translations, and the final page table.

    Configuration and logical address validation are delegated
    to the page table and address translator.
    """

    # ========================================================
    # 1. PAGING COMPONENT INITIALIZATION
    # ========================================================

    table = PageTable(
        page_count=page_count,
        frame_count=frame_count,
    )

    translator = AddressTranslator(
        page_table=table,
        page_size=page_size,
    )

    # ========================================================
    # 2. LOGICAL ADDRESS SEQUENCE PREPARATION
    # ========================================================

    if isinstance(addresses, (str, bytes)):
        raise TypeError("addresses must contain integers")

    # Materialize the complete workload to support generators
    # and provide the future references required by OPT.
    addresses = tuple(addresses)

    # ========================================================
    # 3. PAGE REFERENCE EXTRACTION
    # ========================================================

    # Convert each logical address into its corresponding page
    # number. split_address() also validates every address.
    references = tuple(
        translator.split_address(address)[0]
        for address in addresses
    )

    # ========================================================
    # 4. OPTIMAL PAGE REPLACEMENT
    # ========================================================

    # Reuse the existing OPT implementation instead of
    # duplicating its future-reference analysis.
    replacement = simulate_optimal(references, frame_count)

    accesses: list[MemoryAccessResult] = []

    # ========================================================
    # 5. REPLAY REPLACEMENT DECISIONS
    # ========================================================

    # strict=True ensures that every logical address has
    # exactly one corresponding replacement step.
    for address, step in zip(
        addresses,
        replacement.steps,
        strict=True,
    ):
        if step.page_fault:
            # Remove the victim mapping before reusing its frame.
            # Loading a page into a free frame requires no eviction.
            if step.evicted_page is not None:
                table.unmap_page(step.evicted_page)

            # Install the mapping selected by the OPT algorithm.
            table.map_page(step.page, step.frame_number)

        # On a page hit, the existing mapping remains unchanged.

        # ====================================================
        # 6. LOGICAL-TO-PHYSICAL ADDRESS TRANSLATION
        # ====================================================

        # Translate only after the requested page is mapped.
        # The original byte offset is preserved.
        translation = translator.translate(address)

        # ====================================================
        # 7. MEMORY ACCESS SNAPSHOT
        # ====================================================

        # Record the translation and replacement information.
        # The frame snapshot is already an immutable tuple.
        accesses.append(
            MemoryAccessResult(
                access_number=step.step_number,
                translation=translation,
                hit=step.hit,
                evicted_page=step.evicted_page,
                frames=step.frames,
            )
        )

    # ========================================================
    # 8. FINAL SIMULATION RESULT
    # ========================================================

    return OptimalMemoryResult(
        page_size=page_size,
        replacement=replacement,
        accesses=tuple(accesses),
        page_table_entries=table.entries,
    )
