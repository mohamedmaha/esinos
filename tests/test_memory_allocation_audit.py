
import random

import pytest

from esinos.memory.allocation.block import MemoryBlock
from esinos.memory.allocation.manager import MemoryManager


class ReferenceMemory:
    """
    Independent byte-by-byte memory reference.

    Each cell contains a PID or None.
    Used only by the automated tests.
    """

    def __init__(self, capacity: int):
        self.cells = [None] * capacity

    def free_holes(self):
        """Return (start, size) for every free region."""
        holes = []
        index = 0

        while index < len(self.cells):
            if self.cells[index] is not None:
                index += 1
                continue

            start = index

            while (
                index < len(self.cells)
                and self.cells[index] is None
            ):
                index += 1

            holes.append((start, index - start))

        return holes

    def allocate(self, pid, size, strategy):
        """Allocate using a byte-level reference model."""

        candidates = [
            (start, length)
            for start, length in self.free_holes()
            if length >= size
        ]

        if not candidates:
            return None

        if strategy == "first_fit":
            start, _ = candidates[0]

        elif strategy == "best_fit":
            start, _ = min(
                candidates,
                key=lambda hole: (hole[1], hole[0]),
            )

        elif strategy == "worst_fit":
            start, _ = min(
                candidates,
                key=lambda hole: (-hole[1], hole[0]),
            )

        else:
            raise ValueError("unknown strategy")

        self.cells[start:start + size] = [pid] * size

        return MemoryBlock(start, size, pid)

    def release(self, pid):
        """Free all bytes belonging to the PID."""

        for index, owner in enumerate(self.cells):
            if owner == pid:
                self.cells[index] = None

    def blocks(self):
        """Convert individual bytes into contiguous blocks."""

        result = []
        start = 0

        while start < len(self.cells):
            owner = self.cells[start]
            end = start + 1

            while (
                end < len(self.cells)
                and self.cells[end] == owner
            ):
                end += 1

            result.append(
                MemoryBlock(
                    start=start,
                    size=end - start,
                    pid=owner,
                )
            )

            start = end

        return tuple(result)


def assert_memory_consistent(manager, reference):
    """Check the complete physical memory layout."""

    # The two implementations must agree
    assert manager.blocks == reference.blocks()

    # Every byte is either free or allocated
    expected_free = reference.cells.count(None)

    assert manager.free_memory == expected_free
    assert manager.used_memory == (
        manager.total_size - expected_free
    )

    # The blocks cover the complete address space
    assert sum(
        block.size for block in manager.blocks
    ) == manager.total_size

    assert manager.blocks[0].start == 0
    assert manager.blocks[-1].end == manager.total_size

    for previous, current in zip(
        manager.blocks,
        manager.blocks[1:],
    ):
        assert previous.end == current.start

        # Adjacent free blocks must be merged
        assert not (
            previous.is_free and current.is_free
        )

    holes = reference.free_holes()

    largest = max(
        (size for _, size in holes),
        default=0,
    )

    assert manager.largest_free_block == largest

    assert manager.external_fragmentation == (
        expected_free - largest
    )

@pytest.mark.parametrize(
    "strategy",
    ["first_fit", "best_fit", "worst_fit"],
)
def test_randomized_memory_against_reference(strategy):
    """Audit 50 reproducible scenarios per strategy."""

    seeds = {
        "first_fit": 2026,
        "best_fit": 2027,
        "worst_fit": 2028,
    }

    rng = random.Random(seeds[strategy])

    for _ in range(50):
        capacity = rng.randint(24, 128)

        manager = MemoryManager(capacity)
        reference = ReferenceMemory(capacity)

        active = set()
        next_pid = 0

        for _ in range(45):

            # Sometimes release a process
            if active and rng.random() < 0.38:
                pid = rng.choice(sorted(active))

                manager.release(pid)
                reference.release(pid)

                active.remove(pid)

            # Otherwise attempt an allocation
            else:
                pid = f"P{next_pid}"
                next_pid += 1

                size = rng.randint(1, capacity)

                before = manager.blocks

                actual = manager.allocate(
                    pid,
                    size,
                    strategy=strategy,
                )

                expected = reference.allocate(
                    pid,
                    size,
                    strategy,
                )

                assert actual == expected

                if actual is None:
                    # Failed allocations must be atomic
                    assert manager.blocks == before
                else:
                    active.add(pid)

            # Verify invariants after EVERY operation
            assert_memory_consistent(
                manager,
                reference,
            )


def make_fragmented_manager():
    """Create free holes of sizes 40, 20 and 60."""

    manager = MemoryManager(150)

    for pid, size in (
        ("A", 40),
        ("SEP1", 10),
        ("B", 20),
        ("SEP2", 10),
        ("C", 60),
        ("SEP3", 10),
    ):
        manager.allocate(pid, size)

    for pid in ("A", "B", "C"):
        manager.release(pid)

    return manager


def test_three_strategies_choose_different_holes():
    expected_addresses = {
        "first_fit": 0,
        "best_fit": 50,
        "worst_fit": 80,
    }

    for strategy, expected_start in expected_addresses.items():
        manager = make_fragmented_manager()

        allocated = manager.allocate(
            "P4", 18, strategy=strategy
        )

        assert allocated.start == expected_start
        assert allocated.size == 18
        assert allocated.pid == "P4"


def test_release_order_fully_coalesces_memory():
    manager = MemoryManager(100)

    manager.allocate("A", 20)
    manager.allocate("B", 25)
    manager.allocate("C", 15)
    manager.allocate("D", 10)

    for pid in ("B", "D", "A", "C"):
        manager.release(pid)

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )

    assert manager.free_memory == 100
    assert manager.external_fragmentation == 0


def test_fragmentation_prevents_allocation():
    manager = MemoryManager(100)

    manager.allocate("A", 30)
    manager.allocate("B", 30)
    manager.allocate("C", 30)

    manager.release("A")
    manager.release("C")

    assert manager.free_memory == 70
    assert manager.largest_free_block == 40

    for strategy in (
        "first_fit",
        "best_fit",
        "worst_fit",
    ):
        before = manager.blocks

        assert manager.allocate(
            "D", 50, strategy=strategy
        ) is None

        assert manager.blocks == before

    # Freeing the separator merges everything
    manager.release("B")

    assert manager.blocks == (
        MemoryBlock(0, 100),
    )

    assert manager.allocate(
        "D", 50, strategy="best_fit"
    ) == MemoryBlock(0, 50, "D")


def test_failed_allocation_then_recovery():
    for strategy in (
        "first_fit",
        "best_fit",
        "worst_fit",
    ):
        manager = MemoryManager(32)

        manager.allocate("A", 20)

        before = manager.blocks

        assert manager.allocate(
            "B", 20, strategy=strategy
        ) is None

        assert manager.blocks == before

        manager.release("A")

        result = manager.allocate(
            "B", 20, strategy=strategy
        )

        assert result == MemoryBlock(0, 20, "B")


def test_repeated_allocation_release_cycles():
    manager = MemoryManager(64)

    for _ in range(25):
        manager.allocate(
            "P1", 17, strategy="first_fit"
        )

        manager.allocate(
            "P2", 13, strategy="best_fit"
        )

        manager.allocate(
            "P3", 7, strategy="worst_fit"
        )

        manager.release("P2")
        manager.release("P1")
        manager.release("P3")

        assert manager.blocks == (
            MemoryBlock(0, 64),
        )

        assert manager.used_memory == 0
        assert manager.free_memory == 64
        assert manager.external_fragmentation == 0
