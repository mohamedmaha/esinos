"""Visual tests for Effective Access Time Analytics."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.performance.effective_access_time import (
    calculate_eat,
)

from esinos.memory.tlb.tlb_simulation import (
    compare_tlb_policies,
    simulate_with_tlb,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    render_plain,
    create_console,
)

from esinos.ui.memory.reports import eat_report as report
from esinos.ui.memory.menus import eat_menu


def calculate(hit=0.4, lookup=10, fault=0, penalty=0):

    return calculate_eat(
        tlb_hit_rate=hit,
        memory_access_ns=100,
        tlb_lookup_ns=lookup,
        page_fault_rate=fault,
        page_fault_penalty_ns=penalty,
    )


def simulations():

    return compare_tlb_policies(
        (0, 128, 10, 256, 20),
        8, 3, 128, "FIFO", 2,
    )


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_dashboard(width):

    output = render_plain(
        report.build_visual_eat_report(
            calculate(), width=width
        ),
        width=width,
    )

    for title in (
        "LATENCY COMPARISON",
        "AVERAGE LATENCY BREAKDOWN",
        "INDIVIDUAL ACCESS COSTS",
        "BREAK-EVEN ANALYSIS",
        "MODEL ASSUMPTIONS",
    ):
        assert title in output

    assert "170.00 ns" in output
    assert "200.00 ns" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


@pytest.mark.parametrize(
    "hit,status",
    [
        (0.4, "IMPROVEMENT"),
        (0.1, "BREAK-EVEN"),
        (0.05, "SLOWDOWN"),
    ],
)
def test_performance_outcomes(hit, status):

    output = render_plain(
        report.build_visual_eat_report(calculate(hit))
    )

    assert f"Performance status: {status}" in output


def test_unreachable_threshold():

    result = calculate(
        hit=0.1,
        lookup=30,
        fault=0.8,
    )

    output = render_plain(
        report.build_break_even(result)
    )

    assert "unreachable" in output
    assert "30.00%" in output
    assert "20.00%" in output


def test_maximum_feasible_threshold():

    result = calculate(
        hit=0.5,
        lookup=50,
        fault=0.5,
    )

    output = render_plain(
        report.build_break_even(result)
    )

    assert "strict improvement is not" in output


def test_latency_decomposition():

    result = calculate(
        hit=0.2,
        fault=0.6,
        penalty=1000,
    )

    contributions = report.latency_contributions(result)

    assert sum(
        value for _, value, _ in contributions
    ) == pytest.approx(result.eat_with_tlb_ns)

    assert result.eat_with_tlb_ns == 790

    assert result.saved_time_ns == 10


def test_simulation_comparison():

    output = render_plain(
        report.build_visual_eat_comparison(
            *simulations(),
            memory_access_ns=100,
            tlb_lookup_ns=10,
            page_fault_penalty_ns=1000,
        )
    )

    assert "800.00 ns" in output
    assert "790.00 ns" in output
    assert "770.00 ns" in output

    assert "Best configuration: TLB LRU" in output
    assert "FIFO LATENCY BREAKDOWN" in output
    assert "LRU LATENCY BREAKDOWN" in output


def test_no_tlb_is_best():

    output = render_plain(
        report.build_visual_eat_comparison(
            *simulations(),
            memory_access_ns=100,
            tlb_lookup_ns=60,
        )
    )

    assert "Best configuration: No TLB" in output


def test_comparison_tie():

    output = render_plain(
        report.build_visual_eat_comparison(
            *simulations(),
            memory_access_ns=100,
            tlb_lookup_ns=40,
        )
    )

    assert "Best configuration: No TLB / TLB LRU" in output


def test_different_workloads_rejected():

    fifo, _ = simulations()

    lru = simulate_with_tlb(
        (0,), 8, 3, 128, "FIFO", 2, "LRU"
    )

    with pytest.raises(ValueError):

        report.build_visual_eat_comparison(
            fifo, lru,
            memory_access_ns=100,
            tlb_lookup_ns=10,
        )


def test_interactive_routes(monkeypatch):

    buffer = StringIO()

    terminal = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        console,
        "get_interactive_console",
        lambda *args: terminal,
    )

    answers = iter([
        "5", "100", "10", "1000",
        "1", "40", "0",
        "2",
        "8", "3", "128",
        "0 128 10 256 20",
        "1", "2",
        "3",
        "4",
        "0",
    ])

    eat_menu.run_eat_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "PERFORMANCE OPERATIONS" in output
    assert "Effective Access Time Analytics" in output
    assert "RAM FIFO / TLB FIFO" in output
    assert "RAM FIFO / TLB LRU" in output
    assert "Memory Performance Comparison" in output


def test_plain_mode_compatibility():

    answers = iter([
        "1", "40", "0",
        "0",
    ])

    messages = []

    eat_menu.run_eat_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=messages.append,
    )

    output = "\n".join(messages)

    assert "ESINOS | EFFECTIVE ACCESS TIME REPORT" in output
    assert "PERFORMANCE ANALYSIS" in output
    assert "Returning to main menu" in output
