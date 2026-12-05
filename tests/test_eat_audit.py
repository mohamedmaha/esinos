
import random

from dataclasses import replace
from math import fsum

import pytest

from esinos.memory.performance.effective_access_time import calculate_eat

from esinos.memory.performance.eat_integration import evaluate_tlb_eat

from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.eat_report import (
    render_eat_report,
    render_eat_comparison,
)


POLICY_COMBINATIONS = [
    ("FIFO", "FIFO"),
    ("FIFO", "LRU"),
    ("LRU", "FIFO"),
    ("LRU", "LRU"),
]


def assert_valid_eat(
    simulation,
    memory_time,
    lookup_time,
    fault_penalty,
):
    """Independently audit simulated access costs."""

    result = evaluate_tlb_eat(
        simulation,
        memory_access_ns=memory_time,
        tlb_lookup_ns=lookup_time,
        page_fault_penalty_ns=fault_penalty,
    )

    costs_with_tlb = []
    costs_without_tlb = []

    hits = 0
    faults = 0
    resident_misses = 0

    for access in simulation.memory.accesses:

        cost = lookup_time

        if access.tlb_hit:

            hits += 1

            cost += memory_time

            assert access.page_fault is False

        else:

            cost += 2 * memory_time

            if not access.page_fault:

                resident_misses += 1

        baseline = 2 * memory_time

        if access.page_fault:

            faults += 1

            cost += fault_penalty

            baseline += fault_penalty

        costs_with_tlb.append(cost)

        costs_without_tlb.append(baseline)

    total = len(costs_with_tlb)

    expected_eat = (
        fsum(costs_with_tlb) / total
    )

    expected_baseline = (
        fsum(costs_without_tlb) / total
    )

    expected_saved = (
        hits / total * memory_time
        - lookup_time
    )

    assert result.tlb_hit_rate == pytest.approx(
        hits / total
    )

    assert result.page_fault_rate == pytest.approx(
        faults / total
    )

    assert result.resident_page_miss_rate == (
        pytest.approx(resident_misses / total)
    )

    assert result.eat_with_tlb_ns == pytest.approx(
        expected_eat
    )

    assert result.eat_without_tlb_ns == pytest.approx(
        expected_baseline
    )

    assert result.saved_time_ns == pytest.approx(
        expected_saved
    )

    assert result.speedup == pytest.approx(
        expected_baseline / expected_eat
    )

    assert result.latency_reduction == pytest.approx(
        expected_saved / expected_baseline * 100
    )

    assert result.is_beneficial == (
        expected_saved > 0
    )

    assert (
        hits + faults + resident_misses
        == total
    )

    return result

@pytest.mark.parametrize(
    "ram_strategy,tlb_strategy",
    POLICY_COMBINATIONS,
)
def test_randomized_eat_integration(
    ram_strategy,
    tlb_strategy,
):

    rng = random.Random(2030)

    for _ in range(50):

        page_count = rng.randint(1, 16)

        frame_count = rng.randint(1, 8)

        tlb_capacity = rng.randint(1, 12)

        page_size = rng.choice([
            1, 16, 64, 100,
            128, 256, 4096,
        ])

        addresses = [
            rng.randrange(
                page_count * page_size
            )
            for _ in range(40)
        ]

        memory_time = rng.randint(10, 300)

        lookup_time = rng.randint(0, 150)

        fault_penalty = rng.choice([
            0,
            1000,
            100_000,
            1_000_000,
            5_000_000,
        ])

        simulation = simulate_with_tlb(
            addresses=addresses,
            page_count=page_count,
            frame_count=frame_count,
            page_size=page_size,
            ram_strategy=ram_strategy,
            tlb_capacity=tlb_capacity,
            tlb_strategy=tlb_strategy,
        )

        assert_valid_eat(
            simulation,
            memory_time,
            lookup_time,
            fault_penalty,
        )

def test_randomized_weighted_formula():

    rng = random.Random(2031)

    for _ in range(500):

        hit_count = rng.randint(0, 999)

        fault_count = rng.randint(
            0,
            999 - hit_count,
        )

        h = hit_count / 1000

        p = fault_count / 1000

        m = rng.randint(1, 1000)

        t = rng.randint(0, 500)

        penalty = rng.randint(
            0,
            10_000_000,
        )

        result = calculate_eat(
            tlb_hit_rate=h,
            memory_access_ns=m,
            tlb_lookup_ns=t,
            page_fault_rate=p,
            page_fault_penalty_ns=penalty,
        )

        weighted = fsum([
            h * (t + m),
            (1 - h - p) * (t + 2 * m),
            p * (t + 2 * m + penalty),
        ])

        assert result.eat_with_tlb_ns == (
            pytest.approx(weighted)
        )

        assert result.saved_time_ns == (
            pytest.approx(h * m - t)
        )

def test_eat_decreases_with_tlb_hit_rate():

    values = []

    for percentage in range(101):

        result = calculate_eat(
            tlb_hit_rate=percentage / 100,
            memory_access_ns=100,
            tlb_lookup_ns=10,
        )

        values.append(
            result.eat_with_tlb_ns
        )

    assert values[0] == 210

    assert values[-1] == 110

    for previous, current in zip(
        values,
        values[1:],
    ):

        assert current < previous

def test_eat_increases_with_fault_cost():

    previous = None

    for percentage in range(51):

        result = calculate_eat(
            tlb_hit_rate=0.5,
            memory_access_ns=100,
            tlb_lookup_ns=10,
            page_fault_rate=percentage / 100,
            page_fault_penalty_ns=1000,
        )

        if previous is not None:

            assert (
                result.eat_with_tlb_ns
                > previous
            )

        previous = result.eat_with_tlb_ns

        # Absolute TLB gain remains constant
        assert result.saved_time_ns == 40

    previous = None

    for penalty in (
        0, 100, 1000, 10_000, 1_000_000
    ):

        result = calculate_eat(
            tlb_hit_rate=0.5,
            memory_access_ns=100,
            tlb_lookup_ns=10,
            page_fault_rate=0.2,
            page_fault_penalty_ns=penalty,
        )

        if previous is not None:

            assert (
                result.eat_with_tlb_ns
                > previous
            )

        previous = result.eat_with_tlb_ns

        assert result.saved_time_ns == 40

def test_eat_increases_with_lookup_time():

    previous = None

    for lookup_time in range(0, 101, 5):

        result = calculate_eat(
            tlb_hit_rate=0.5,
            memory_access_ns=100,
            tlb_lookup_ns=lookup_time,
        )

        assert result.eat_with_tlb_ns == (
            150 + lookup_time
        )

        assert result.saved_time_ns == (
            50 - lookup_time
        )

        assert result.is_beneficial == (
            lookup_time < 50
        )

        if previous is not None:

            assert (
                result.eat_with_tlb_ns
                > previous
            )

        previous = result.eat_with_tlb_ns

def test_saved_time_remains_numerically_stable():

    result = calculate_eat(
        tlb_hit_rate=0.4,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_rate=0.6,
        page_fault_penalty_ns=1e20,
    )

    # Floating-point precision may hide
    # the difference between both EAT values.
    assert result.eat_with_tlb_ns == (
        result.eat_without_tlb_ns
    )

    # The analytical gain remains accurate.
    assert result.saved_time_ns == (
        pytest.approx(30)
    )

    assert result.is_beneficial is True

    assert result.latency_reduction > 0

    report = render_eat_report(result)

    assert "Saved Time: 30.00 ns" in report

    assert (
        "Performance Status: IMPROVEMENT"
        in report
    )

def test_eat_comparison_is_numerically_stable():

    fifo, lru = compare_tlb_policies(
        addresses=[0, 128, 10, 256, 20],
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
    )

    report = render_eat_comparison(
        fifo,
        lru,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_penalty_ns=1e20,
    )

    assert (
        "Best configuration: TLB LRU\n"
        in report
    )

    assert (
        "Maximum saved time: 30.00 ns"
        in report
    )

def test_break_even_and_slowdown_with_large_penalty():

    for lookup_time, saved, status in (
        (30, 10, "IMPROVEMENT"),
        (40, 0, "BREAK-EVEN"),
        (50, -10, "SLOWDOWN"),
    ):

        result = calculate_eat(
            tlb_hit_rate=0.4,
            memory_access_ns=100,
            tlb_lookup_ns=lookup_time,
            page_fault_rate=0.6,
            page_fault_penalty_ns=1e20,
        )

        assert result.saved_time_ns == saved

        assert result.is_beneficial == (
            saved > 0
        )

        output = render_eat_report(result)

        assert (
            f"Performance Status: {status}"
            in output
        )

def test_eat_rejects_inconsistent_simulation():

    simulation = simulate_with_tlb(
        addresses=[0, 128, 10, 256, 20],
        page_count=8,
        frame_count=3,
        page_size=128,
        tlb_capacity=2,
    )

    accesses = simulation.memory.accesses

    # First access causes a page fault.
    assert accesses[0].page_fault is True

    for invalid_status in (True, None):

        # Forge an inconsistent access result.
        corrupted_access = replace(
            accesses[0],
            tlb_hit=invalid_status,
        )

        corrupted_memory = replace(
            simulation.memory,
            accesses=(
                corrupted_access,
                *accesses[1:],
            ),
        )

        corrupted_simulation = replace(
            simulation,
            memory=corrupted_memory,
        )

        with pytest.raises(ValueError):

            evaluate_tlb_eat(
                corrupted_simulation,
                memory_access_ns=100,
                tlb_lookup_ns=10,
                page_fault_penalty_ns=1000,
            )

    # Original simulation remains valid.
    result = evaluate_tlb_eat(
        simulation,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_penalty_ns=1000,
    )

    assert result.eat_with_tlb_ns == (
        pytest.approx(790)
    )
