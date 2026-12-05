
import pytest

from esinos.ui.memory.menus.eat_menu import run_eat_menu

from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.eat_report import (
    render_eat_comparison,
)


ADDRESSES = [0, 128, 10, 256, 20]

CONFIGURATION = [
    "8",
    "3",
    "128",
    "0 128 10 256 20",
    "1",
    "2",
]


def run_session(commands, *, eof=False):

    iterator = iter(commands)
    outputs = []

    def fake_input(prompt):

        try:

            return next(iterator)

        except StopIteration:

            if eof:

                raise EOFError from None

            raise AssertionError(
                f"Unexpected input request: {prompt}"
            ) from None

    run_eat_menu(
        input_fn=fake_input,
        output_fn=outputs.append,
    )

    assert list(iterator) == []

    return "\n".join(outputs)


# ==========================================
# THEORETICAL MODE
# ==========================================

def test_theoretical_eat_without_memory_configuration():

    output = run_session([
        "1",
        "80",
        "0",
        "0",
    ])

    assert (
        "ESINOS | EFFECTIVE ACCESS TIME REPORT"
        in output
    )

    assert "Memory configuration not set." in output

    assert "TLB Hit Rate: 80.00%" in output

    assert "Page Fault Rate: 0.00%" in output

    assert "EAT without TLB: 200.00 ns" in output

    assert "EAT with TLB: 130.00 ns" in output

    assert "Saved Time: 70.00 ns" in output

    assert "Latency Reduction: 35.00%" in output

    assert "Performance Status: IMPROVEMENT" in output


def test_invalid_probabilities_are_retried():

    output = run_session([
        "1",
        "abc", "nan", "-1", "101", "90",
        "inf", "-1", "101", "20",
        "40", "60",
        "0",
    ])

    assert "Enter a valid number." in output

    assert "Enter a finite number." in output

    assert (
        "Enter a value between 0 and 100."
        in output
    )

    assert (
        "TLB hit rate and page fault rate "
        "cannot exceed 100% together."
        in output
    )

    assert "TLB Hit Rate: 40.00%" in output

    assert "Page Fault Rate: 60.00%" in output

    assert "Resident Page Miss Rate: 0.00%" in output

    assert "EAT with TLB: 770.00 ns" in output


# ==========================================
# SIMULATION MODE
# ==========================================

@pytest.mark.parametrize(
    "choice,strategy,hits,eat,saved",
    [
        ("2", "FIFO", 1, 790, 10),
        ("3", "LRU", 2, 770, 30),
    ],
)
def test_individual_simulation_performance(
    choice,
    strategy,
    hits,
    eat,
    saved,
):

    output = run_session([
        choice,
        *CONFIGURATION,
        "0",
    ])

    assert f"TLB Strategy: {strategy}" in output

    assert "Total Accesses: 5" in output

    assert f"TLB Hits: {hits}" in output

    assert "Page Faults: 3" in output

    assert "Page Fault Rate: 60.00%" in output

    assert (
        f"EAT with TLB: {eat:.2f} ns"
        in output
    )

    assert "EAT without TLB: 800.00 ns" in output

    assert (
        f"Saved Time: {saved:.2f} ns"
        in output
    )


def test_memory_performance_comparison():

    output = run_session([
        "4",
        *CONFIGURATION,
        "0",
    ])

    fifo, lru = compare_tlb_policies(
        addresses=ADDRESSES,
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
    )

    expected = render_eat_comparison(
        fifo,
        lru,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_penalty_ns=1000,
    )

    assert expected in output

    assert "Best configuration: TLB LRU" in output

    assert "Minimum EAT: 770.00 ns" in output

    assert "Maximum saved time: 30.00 ns" in output


# ==========================================
# CONFIGURATION CHANGES
# ==========================================

def test_change_latency_configuration():

    output = run_session([
        "4",
        *CONFIGURATION,
        "5",
        "", "50", "",
        "4",
        "0",
    ])

    assert "Latency configuration updated." in output

    assert "Memory Access Time: 100.00 ns" in output

    assert "TLB Lookup Time: 50.00 ns" in output

    assert "Page Fault Penalty: 1000.00 ns" in output

    assert "Best configuration: TLB LRU" in output

    assert "Best configuration: No TLB\n" in output

    assert "Minimum EAT: 800.00 ns" in output

    assert "Maximum saved time: 0.00 ns" in output


def test_change_memory_configuration():

    output = run_session([
        "3",
        *CONFIGURATION,
        "6",
        "4", "1", "64",
        "0 64 0",
        "2", "3",
        "3",
        "0",
    ])

    assert "Memory configuration updated." in output

    assert "Page Size: 128 B" in output
    assert "Page Size: 64 B" in output

    assert "RAM Strategy: LRU" in output

    assert "TLB Capacity: 3" in output

    assert "Total Accesses: 3" in output

    assert "TLB Hits: 0" in output

    assert "Page Fault Rate: 100.00%" in output

    assert "EAT with TLB: 1210.00 ns" in output

    assert "EAT without TLB: 1200.00 ns" in output

    assert "Performance Status: SLOWDOWN" in output


def test_invalid_latencies_are_retried():

    output = run_session([
        "5",
        "abc", "nan", "-1", "0", "1e13", "200",
        "inf", "-1", "20",
        "-1", "1e13", "0",
        "1",
        "80", "0",
        "0",
    ])

    assert "Enter a valid number." in output

    assert output.count(
        "Enter a finite number."
    ) == 2

    assert "Latency configuration updated." in output

    assert "Memory Access Time: 200.00 ns" in output

    assert "TLB Lookup Time: 20.00 ns" in output

    assert "Page Fault Penalty: 0.00 ns" in output

    assert "EAT with TLB: 260.00 ns" in output

    assert "EAT without TLB: 400.00 ns" in output

    assert "Saved Time: 140.00 ns" in output


# ==========================================
# NAVIGATION AND ROBUSTNESS
# ==========================================

def test_invalid_menu_options():

    output = run_session([
        "99",
        "abc",
        "0",
    ])

    assert output.count(
        "Invalid option."
    ) == 2

    assert "Returning to main menu." in output


def test_eof_and_keyboard_interrupt():

    sessions = [
        [],
        ["1"],
        ["1", "80"],
        ["2"],
        ["4", *CONFIGURATION[:-1]],
        ["5"],
        ["5", "100"],
        ["6"],
        ["4", *CONFIGURATION],
    ]

    for commands in sessions:

        output = run_session(
            commands,
            eof=True,
        )

        assert (
            "Returning to main menu."
            in output
        )

    outputs = []

    def interrupted_input(prompt):

        raise KeyboardInterrupt

    run_eat_menu(
        input_fn=interrupted_input,
        output_fn=outputs.append,
    )

    assert (
        "Returning to main menu."
        in "\n".join(outputs)
    )


def test_repeated_simulations_are_independent():

    output = run_session([
        "4",
        *CONFIGURATION,
        "4",
        "0",
    ])

    fifo, lru = compare_tlb_policies(
        addresses=ADDRESSES,
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
    )

    expected = render_eat_comparison(
        fifo,
        lru,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_penalty_ns=1000,
    )

    assert output.count(expected) == 2

    assert output.count(
        "ESINOS | EAT PERFORMANCE COMPARISON"
    ) == 2


def test_theoretical_probability_boundaries():

    output = run_session([
        "1", "100", "0",
        "1", "0", "100",
        "1", "10", "0",
        "0",
    ])

    assert "EAT with TLB: 110.00 ns" in output

    assert "EAT with TLB: 1210.00 ns" in output

    assert "EAT with TLB: 200.00 ns" in output

    assert "Performance Status: IMPROVEMENT" in output

    assert "Performance Status: SLOWDOWN" in output

    assert "Performance Status: BREAK-EVEN" in output
