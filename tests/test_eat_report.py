
import pytest

from esinos.memory.performance.effective_access_time import calculate_eat

from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.eat_report import (
    render_eat_report,
    render_eat_comparison,
)


ADDRESSES = [0, 128, 10, 256, 20]


def calculate(**overrides):

    parameters = {
        "tlb_hit_rate": 0.8,
        "memory_access_ns": 100,
        "tlb_lookup_ns": 10,
        "page_fault_rate": 0,
        "page_fault_penalty_ns": 0,
    }

    parameters.update(overrides)

    return calculate_eat(**parameters)


def compare(
    addresses=ADDRESSES,
    **overrides,
):

    fifo, lru = compare_tlb_policies(
        addresses=addresses,
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
    )

    parameters = {
        "memory_access_ns": 100,
        "tlb_lookup_ns": 10,
        "page_fault_penalty_ns": 1000,
    }

    parameters.update(overrides)

    return render_eat_comparison(
        fifo,
        lru,
        **parameters,
    )


def test_eat_report_contains_all_sections():

    result = calculate()

    output = render_eat_report(result)

    for section in (
        "ESINOS | EFFECTIVE ACCESS TIME REPORT",
        "LATENCY CONFIGURATION",
        "ACCESS PROBABILITIES",
        "INDIVIDUAL ACCESS COSTS",
        "AVERAGE LATENCY BREAKDOWN",
        "PERFORMANCE ANALYSIS",
        "MODEL ASSUMPTIONS",
    ):

        assert section in output

    assert "TLB Hit Rate: 80.00%" in output
    assert "TLB Miss Rate: 20.00%" in output

    assert "EAT without TLB: 200.00 ns" in output
    assert "EAT with TLB: 130.00 ns" in output

    assert "Saved Time: 70.00 ns" in output
    assert "Latency Reduction: 35.00%" in output
    assert "Speedup: 1.5385x" in output


def test_eat_report_fault_contributions():

    result = calculate(
        tlb_hit_rate=0.4,
        page_fault_rate=0.6,
        page_fault_penalty_ns=1000,
    )

    output = render_eat_report(result)

    assert "Page Fault Rate: 60.00%" in output

    assert "Resident Page Miss Rate: 0.00%" in output

    assert "TLB Contribution: 10.00 ns" in output

    assert "Memory Contribution: 160.00 ns" in output

    assert "Fault Contribution: 600.00 ns" in output

    assert "Page Fault Cost: 1210.00 ns" in output

    assert "EAT with TLB: 770.00 ns" in output

    assert "EAT without TLB: 800.00 ns" in output


@pytest.mark.parametrize(
    "hit_rate,expected_status",
    [
        (0.8, "IMPROVEMENT"),
        (0.1, "BREAK-EVEN"),
        (0.0, "SLOWDOWN"),
    ],
)
def test_eat_report_performance_status(
    hit_rate,
    expected_status,
):

    result = calculate(
        tlb_hit_rate=hit_rate,
    )

    output = render_eat_report(result)

    assert (
        f"Performance Status: {expected_status}"
        in output
    )


def test_eat_report_rejects_invalid_type():

    for invalid in (
        None,
        True,
        100,
        "EAT",
        [],
    ):

        with pytest.raises(TypeError):

            render_eat_report(invalid)


def test_eat_comparison_lru_wins():

    output = compare()

    assert "ESINOS | EAT PERFORMANCE COMPARISON" in output

    assert "PERFORMANCE COMPARISON" in output

    assert "800.00 ns" in output
    assert "790.00 ns" in output
    assert "770.00 ns" in output

    assert "Best configuration: TLB LRU" in output

    assert "Minimum EAT: 770.00 ns" in output

    assert "Maximum saved time: 30.00 ns" in output

    assert "3.75%" in output

    assert "ESINOS | TLB POLICY COMPARISON" in output


def test_eat_comparison_fifo_wins():

    # Pages: 0, 1, 0, 2, 1
    addresses = [
        0, 128, 10, 256, 140
    ]

    output = compare(addresses)

    assert "Best configuration: TLB FIFO" in output

    assert "Minimum EAT: 770.00 ns" in output


def test_eat_comparison_handles_ties():

    addresses = [
        0, 128, 10, 140
    ]

    output = compare(addresses)

    assert (
        "Best configuration: TLB FIFO / TLB LRU"
        in output
    )

    # Both TLB policies become equivalent
    # to the no-TLB baseline.
    output = compare(
        addresses,
        tlb_lookup_ns=50,
    )

    assert (
        "Best configuration: No TLB / TLB FIFO / TLB LRU"
        in output
    )


def test_eat_comparison_without_tlb_wins():

    output = compare(
        tlb_lookup_ns=50,
    )

    assert "Best configuration: No TLB\n" in output

    assert "Minimum EAT: 800.00 ns" in output

    assert "Maximum saved time: 0.00 ns" in output


def test_eat_comparison_rejects_invalid_workloads():

    fifo, lru = compare_tlb_policies(
        ADDRESSES,
        8, 3, 128,
    )

    _, different = compare_tlb_policies(
        [0, 128],
        8, 3, 128,
    )

    parameters = {
        "memory_access_ns": 100,
        "tlb_lookup_ns": 10,
    }

    with pytest.raises(ValueError):

        render_eat_comparison(
            fifo,
            different,
            **parameters,
        )

    with pytest.raises(ValueError):

        render_eat_comparison(
            lru,
            fifo,
            **parameters,
        )

    with pytest.raises(TypeError):

        render_eat_comparison(
            None,
            lru,
            **parameters,
        )


def test_eat_comparison_rejects_invalid_evaluations():

    with pytest.raises(
        ValueError,
        match="empty simulation",
    ):

        compare([])

    with pytest.raises(ValueError):

        compare(memory_access_ns=0)

    with pytest.raises(ValueError):

        compare(tlb_lookup_ns=-1)

    with pytest.raises(ValueError):

        compare(page_fault_penalty_ns=-1)

    with pytest.raises(TypeError):

        compare(memory_access_ns="100")
