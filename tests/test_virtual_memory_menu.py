
import pytest

from esinos.ui.memory.menus.virtual_memory_menu import (
    run_virtual_memory_menu,
)

from esinos.memory.virtual.virtual_memory_simulation import simulate_virtual_memory

from esinos.ui.memory.reports.virtual_memory_report import (
    render_virtual_memory_report,
)


ADDRESSES = [915, 10, 130, 275, 15, 400, 20]

ADDRESS_STRING = " ".join(
    map(str, ADDRESSES)
)

CONFIGURATION = [
    "8", "3", "128", ADDRESS_STRING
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

    run_virtual_memory_menu(
        input_fn=fake_input,
        output_fn=outputs.append,
    )

    assert list(iterator) == []

    return "\n".join(outputs)


@pytest.mark.parametrize(
    "choice,strategy,faults,hits,replacements",
    [
        ("1", "FIFO", 6, 1, 3),
        ("2", "LRU", 5, 2, 2),
        ("3", "OPT", 5, 2, 2),
    ],
)
def test_individual_virtual_memory_simulation(
    choice,
    strategy,
    faults,
    hits,
    replacements,
):

    output = run_session([
        *CONFIGURATION,
        choice,
        "0",
    ])

    result = simulate_virtual_memory(
        addresses=ADDRESSES,
        page_count=8,
        frame_count=3,
        page_size=128,
        strategy=strategy,
    )

    expected = render_virtual_memory_report(
        result
    )

    assert expected in output

    assert (
        "ESINOS | VIRTUAL MEMORY REPORT"
        in output
    )

    assert f"Strategy: {strategy}" in output

    assert "Total Accesses: 7" in output

    assert f"Page Faults: {faults}" in output

    assert f"Page Hits: {hits}" in output

    assert (
        f"Replacements: {replacements}"
        in output
    )

    assert "FINAL PAGE TABLE" in output

    assert "FINAL PHYSICAL MEMORY" in output


def test_virtual_memory_comparison():

    output = run_session([
        *CONFIGURATION,
        "4",
        "0",
    ])

    assert (
        "ESINOS | VIRTUAL MEMORY COMPARISON"
        in output
    )

    rows = {}

    for line in output.splitlines():

        if "|" not in line:
            continue

        parts = [
            part.strip()
            for part in line.split("|")
        ]

        if len(parts) == 4:
            rows[parts[0]] = parts[1:]

    assert rows["Page Faults"] == [
        "6", "5", "5"
    ]

    assert rows["Page Hits"] == [
        "1", "2", "2"
    ]

    assert rows["Replacements"] == [
        "3", "2", "2"
    ]

    assert "Best strategy: LRU / OPT" in output

    assert "Minimum page faults: 5" in output


def test_comparison_handles_equal_results():

    output = run_session([
        "4", "3", "128",
        "0 128 256 10",
        "4",
        "0",
    ])

    assert (
        "Best strategy: FIFO / LRU / OPT"
        in output
    )

    assert "Minimum page faults: 3" in output


def test_change_configuration():

    output = run_session([
        *CONFIGURATION,
        "1",
        "5",
        "4", "1", "64",
        "0 64 128",
        "1",
        "0",
    ])

    assert "Configuration updated." in output

    assert "Virtual Memory: 1024 B" in output
    assert "Virtual Memory: 256 B" in output

    assert "Physical Memory: 384 B" in output
    assert "Physical Memory: 64 B" in output

    assert "Total Accesses: 7" in output
    assert "Total Accesses: 3" in output

    assert "Page Faults: 6" in output
    assert "Page Faults: 3" in output


def test_invalid_memory_configuration():

    output = run_session([
        "abc", "0", "257", "8",
        "-1", "257", "3",
        "0", "65537", "128",
        "0 128",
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


def test_invalid_address_sequences():

    oversized = " ".join(
        ["0"] * 129
    )

    output = run_session([
        "8", "3", "128",
        "",
        "0, abc, 128",
        oversized,
        "0, 128 10",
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

    assert "Maximum 128 addresses." in output

    assert "Total Accesses: 3" in output

    assert "Page Faults: 2" in output

    assert "Page Hits: 1" in output


def test_logical_address_boundaries():

    output = run_session([
        "4", "2", "128",
        "-1",
        "512",
        "0 512",
        "0 511",
        "1",
        "0",
    ])

    assert output.count(
        "Logical addresses must be "
        "between 0 and 511."
    ) == 3

    assert "Total Accesses: 2" in output

    assert "Page Faults: 2" in output

    assert "Logical Addresses: 0, 511" in output


def test_invalid_menu_option():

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
        ["8"],
        ["8", "3"],
        ["8", "3", "128"],
        CONFIGURATION,
        [*CONFIGURATION, "5"],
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

    run_virtual_memory_menu(
        input_fn=interrupted_input,
        output_fn=outputs.append,
    )

    assert (
        "Returning to main menu."
        in "\n".join(outputs)
    )


def test_repeated_simulations_start_with_empty_memory():

    output = run_session([
        *CONFIGURATION,
        "1",
        "2",
        "1",
        "0",
    ])

    expected_fifo = render_virtual_memory_report(
        simulate_virtual_memory(
            addresses=ADDRESSES,
            page_count=8,
            frame_count=3,
            page_size=128,
            strategy="FIFO",
        )
    )

    assert output.count(expected_fifo) == 2

    assert output.count(
        "ESINOS | VIRTUAL MEMORY REPORT"
    ) == 3

    assert output.count(
        "Page Faults: 6"
    ) == 2
