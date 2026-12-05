
import pytest

from esinos.ui.memory.menus.tlb_menu import run_tlb_menu

from esinos.memory.tlb.tlb_simulation import simulate_with_tlb
from esinos.memory.tlb.tlb_simulation import compare_tlb_policies

from esinos.ui.memory.reports.tlb_report import (
    render_tlb_report,
    render_tlb_comparison,
)


ADDRESSES = [0, 128, 10, 256, 20]

ADDRESS_STRING = " ".join(
    map(str, ADDRESSES)
)

CONFIGURATION = [
    "8",
    "3",
    "128",
    ADDRESS_STRING,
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

    run_tlb_menu(
        input_fn=fake_input,
        output_fn=outputs.append,
    )

    assert list(iterator) == []

    return "\n".join(outputs)


@pytest.mark.parametrize(
    "choice,strategy,hits,misses,evictions",
    [
        ("1", "FIFO", 1, 4, 2),
        ("2", "LRU", 2, 3, 1),
    ],
)
def test_individual_tlb_simulation(
    choice,
    strategy,
    hits,
    misses,
    evictions,
):

    output = run_session([
        *CONFIGURATION,
        choice,
        choice,
        "0",
    ])

    expected = simulate_with_tlb(
        addresses=ADDRESSES,
        page_count=8,
        frame_count=3,
        page_size=128,
        ram_strategy="FIFO",
        tlb_capacity=2,
        tlb_strategy=strategy,
    )

    expected_report = render_tlb_report(
        expected
    )

    # Repeated simulations must be independent
    assert output.count(expected_report) == 2

    assert (
        "ESINOS | TLB SIMULATION REPORT"
        in output
    )

    assert f"TLB Strategy: {strategy}" in output

    assert f"TLB Hits: {hits}" in output

    assert f"TLB Misses: {misses}" in output

    assert f"TLB Evictions: {evictions}" in output

    assert "TLB Invalidations: 0" in output

    assert "Page Faults: 3" in output

    assert "FINAL TLB CACHE" in output


def test_compare_tlb_policies():

    output = run_session([
        *CONFIGURATION,
        "3",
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

    expected = render_tlb_comparison(
        fifo,
        lru,
    )

    assert expected in output

    assert "Best TLB strategy: LRU" in output

    assert "Maximum TLB hits: 2" in output


def test_change_ram_strategy():

    output = run_session([
        "8", "2", "128",
        ADDRESS_STRING,
        "1", "2",
        "2",
        "4", "2",
        "2",
        "0",
    ])

    assert "RAM strategy updated: LRU" in output

    assert "RAM Strategy: FIFO" in output
    assert "RAM Strategy: LRU" in output

    assert "Page Faults: 4" in output

    assert "Page Faults: 3" in output

    assert "TLB Hits: 1" in output
    assert "TLB Hits: 2" in output


def test_change_tlb_capacity():

    output = run_session([
        "8", "3", "128",
        ADDRESS_STRING,
        "1", "1",
        "2",
        "5", "2",
        "2",
        "0",
    ])

    assert "TLB capacity updated: 2" in output

    assert "TLB Capacity: 1" in output
    assert "TLB Capacity: 2" in output

    assert "TLB Hits: 0" in output
    assert "TLB Hits: 2" in output

    assert output.count(
        "Page Faults: 3"
    ) == 2


def test_change_full_configuration():

    output = run_session([
        *CONFIGURATION,
        "1",
        "6",
        "4", "1", "64",
        "0 64 0",
        "2", "3",
        "2",
        "0",
    ])

    assert "Configuration updated." in output

    assert "Page Size: 128 B" in output
    assert "Page Size: 64 B" in output

    assert "RAM Strategy: LRU" in output

    assert "TLB Capacity: 3" in output

    assert "Total Accesses: 3" in output

    assert "TLB Invalidations: 2" in output

    assert "TLB Evictions: 0" in output

    assert "Invalidated: P0->F0" in output


def test_invalid_memory_configuration():

    output = run_session([
        "abc", "0", "257", "8",
        "-1", "257", "3",
        "0", "65537", "128",
        ADDRESS_STRING,
        "1", "2",
        "0",
    ])

    assert "Enter a valid integer." in output

    assert (
        "Enter a value between 1 and 256."
        in output
    )

    assert (
        "Enter a value between 1 and 65536."
        in output
    )

    assert "Logical Pages: 8" in output

    assert "Physical Frames: 3" in output

    assert "Page Size: 128 B" in output


def test_invalid_logical_addresses():

    oversized = " ".join(
        ["0"] * 129
    )

    output = run_session([
        "8", "3", "128",
        "",
        "0 abc",
        "-1",
        "1024",
        oversized,
        "0, 128 10",
        "1", "2",
        "1",
        "0",
    ])

    assert (
        "Enter at least one logical address."
        in output
    )

    assert (
        "Logical addresses must be integers."
        in output
    )

    assert output.count(
        "Logical addresses must be "
        "between 0 and 1023."
    ) == 2

    assert "Maximum 128 addresses." in output

    assert "Logical Addresses: 0, 128, 10" in output

    assert "TLB Hits: 1" in output

    assert "Page Faults: 2" in output


def test_invalid_ram_strategy_and_default():

    output = run_session([
        "8", "3", "128",
        ADDRESS_STRING,
        "99", "abc", "",
        "2",
        "1",
        "0",
    ])

    assert output.count(
        "Invalid RAM strategy."
    ) == 2

    assert "RAM Strategy: FIFO" in output

    assert "TLB Strategy: FIFO" in output


def test_invalid_tlb_capacity():

    output = run_session([
        "8", "3", "128",
        ADDRESS_STRING,
        "1",
        "abc", "0", "-1", "65", "2",
        "5",
        "0", "65", "4",
        "1",
        "0",
    ])

    assert "Enter a valid integer." in output

    assert output.count(
        "Enter a value between 1 and 64."
    ) == 5

    assert "TLB capacity updated: 4" in output

    assert "TLB Capacity: 4" in output

    assert "TLB Hits: 2" in output


def test_invalid_menu_options():

    output = run_session([
        *CONFIGURATION,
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
        ["8", "3", "128"],
        CONFIGURATION[:-1],
        CONFIGURATION,
        [*CONFIGURATION, "4"],
        [*CONFIGURATION, "5"],
        [*CONFIGURATION, "6"],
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

    run_tlb_menu(
        input_fn=interrupted_input,
        output_fn=outputs.append,
    )

    assert (
        "Returning to main menu."
        in "\n".join(outputs)
    )
