
from collections.abc import Iterable
from dataclasses import dataclass

from esinos.memory.paging.page_table import PageTable
from esinos.memory.paging.page_table import PageTableEntry

from esinos.memory.paging.address_translation import AddressTranslator

from esinos.memory.replacement.optimal import simulate_optimal

from esinos.memory.replacement.replacement_result import PageReplacementResult

from esinos.memory.virtual.virtual_memory import MemoryAccessResult


@dataclass(frozen=True, slots=True)
class OptimalMemoryResult:
    """Represent a complete OPT virtual memory simulation."""

    page_size: int
    replacement: PageReplacementResult
    accesses: tuple[MemoryAccessResult, ...]
    page_table_entries: tuple[PageTableEntry, ...]

    @property
    def strategy(self) -> str:
        return self.replacement.algorithm

    @property
    def total_accesses(self) -> int:
        return len(self.accesses)

    @property
    def page_hits(self) -> int:
        return self.replacement.page_hits

    @property
    def page_faults(self) -> int:
        return self.replacement.page_faults

    @property
    def replacements(self) -> int:
        return self.replacement.replacements

    @property
    def hit_rate(self) -> float:
        return self.replacement.hit_rate

    @property
    def fault_rate(self) -> float:
        return self.replacement.fault_rate

    @property
    def frames(self) -> tuple[int | None, ...]:
        return self.replacement.final_frames

    @property
    def logical_memory_size(self) -> int:
        return (
            len(self.page_table_entries)
            * self.page_size
        )

    @property
    def physical_memory_size(self) -> int:
        return (
            self.replacement.frame_count
            * self.page_size
        )


def simulate_virtual_memory_optimal(
    addresses: Iterable[int],
    page_count: int,
    frame_count: int,
    page_size: int,
) -> OptimalMemoryResult:
    """
    Simulate demand paging using the Optimal policy.

    The complete logical address sequence must
    be known before the simulation starts.
    """

    # Step 1: Initialize paging components
    table = PageTable(
        page_count,
        frame_count,
    )

    translator = AddressTranslator(
        table,
        page_size,
    )

    # Step 2: Validate the address sequence
    if isinstance(addresses, (str, bytes)):
        raise TypeError(
            "addresses must contain integers"
        )

    addresses = tuple(addresses)

    # Step 3: Extract logical page references
    references = tuple(
        translator.split_address(address)[0]
        for address in addresses
    )

    # Step 4: Execute the existing OPT algorithm
    replacement = simulate_optimal(
        references,
        frame_count,
    )

    accesses: list[MemoryAccessResult] = []

    # Step 5: Replay the replacement decisions
    for address, step in zip(
        addresses,
        replacement.steps,
        strict=True,
    ):

        if step.page_fault:

            # Remove the victim if necessary
            if step.evicted_page is not None:

                table.unmap_page(
                    step.evicted_page
                )

            # Load the requested page
            table.map_page(
                step.page,
                step.frame_number,
            )

        # Step 6: Translate the logical address
        translation = translator.translate(
            address
        )

        # Step 7: Save an immutable access result
        accesses.append(
            MemoryAccessResult(
                access_number=step.step_number,
                translation=translation,
                hit=step.hit,
                evicted_page=step.evicted_page,
                frames=step.frames,
            )
        )

    # Step 8: Return the complete simulation
    return OptimalMemoryResult(
        page_size=page_size,
        replacement=replacement,
        accesses=tuple(accesses),
        page_table_entries=table.entries,
    )
