
import pytest

from esinos.ui.memory.menus.replacement_menu import (
    run_replacement_menu,
)


REFERENCES = (
    "7, 0, 1, 2, 0, 3, 0, "
    "4, 2, 3, 0, 3, 2"
)

BELADY = "1 2 3 4 1 2 5 1 2 3 4 5"


def run_session(commands):

    iterator = iter(commands)

    outputs = []

    def fake_input(prompt):

        try:
            return next(iterator)

        except StopIteration:
            raise EOFError from None

    run_replacement_menu(
        input_fn=fake_input,
        output_fn=outputs.append,
    )

    return "\n".join(outputs)


@pytest.mark.parametrize(
    "choice,algorithm,faults,hits,replacements",
    [
        ("1", "FIFO", 10, 3, 7),
        ("2", "LRU", 9, 4, 6),
        ("3", "OPT", 7, 6, 4),
    ],
)
def test_individual_algorithm_simulation(
    choice,
    algorithm,
    faults,
    hits,
    replacements,
):

    output = run_session([
        REFERENCES,
        "3",
        choice,
        "0",
    ])

    assert (
        "ESINOS | PAGE REPLACEMENT REPORT"
        in output
    )

    assert f"Algorithm: {algorithm}" in output

    assert "Physical Frames: 3" in output

    assert "Total References: 13" in output

    assert f"Page Faults: {faults}" in output

    assert f"Page Hits: {hits}" in output

    assert (
        f"Replacements: {replacements}"
        in output
    )

    assert (
        f"Fault Rate: {faults / 13 * 100:.2f}%"
        in output
    )

    assert "PAGE REPLACEMENT TIMELINE" in output

    assert "Final Frames:" in output


def test_compare_all_algorithms():

    from esinos.memory.replacement.replacement_comparison import compare_replacement

    from esinos.ui.memory.reports.replacement_report import (
        render_replacement_comparison,
    )

    references = tuple(
        map(
            int,
            REFERENCES.replace(",", " ").split(),
        )
    )

    expected = render_replacement_comparison(
        compare_replacement(references, 3)
    )

    output = run_session([
        REFERENCES,
        "3",
        "4",
        "0",
    ])

    assert expected in output


def test_capacity_analysis_detects_belady():

    output = run_session([
        BELADY,
        "3",
        "5",
        "3",
        "4",
        "0",
    ])

    assert (
        "ESINOS | FRAME CAPACITY ANALYSIS"
        in output
    )

    assert (
        "Belady anomaly detected: "
        "3 -> 4 frames, 9 -> 10 faults."
        in output
    )


def test_capacity_analysis_without_anomaly():

    output = run_session([
        "0 1 0",
        "2",
        "5",
        "1",
        "2",
        "0",
    ])

    assert (
        "No Belady anomaly detected "
        "in the tested range."
        in output
    )


def test_change_configuration():

    output = run_session([
        "0 1 0",
        "2",
        "1",
        "6",
        "0 1 2 3",
        "1",
        "1",
        "0",
    ])

    assert "Configuration updated." in output

    assert "Total References: 3" in output
    assert "Total References: 4" in output

    assert "Page Faults: 2" in output
    assert "Page Faults: 4" in output

    assert "Page Hits: 1" in output
    assert "Page Hits: 0" in output


def test_invalid_reference_strings():

    oversized = " ".join(
        ["0"] * 129
    )

    output = run_session([
        "",
        "1, x, 3",
        "1, -2, 3",
        oversized,
        "0, 1 2, 0",
        "3",
        "1",
        "0",
    ])

    assert (
        "Enter at least one page reference."
        in output
    )

    assert (
        "Page references must be integers."
        in output
    )

    assert (
        "Page references cannot be negative."
        in output
    )

    assert "Maximum 128 references." in output

    assert "Total References: 4" in output

    assert "Page Faults: 3" in output

    assert "Page Hits: 1" in output


def test_invalid_frame_count():

    output = run_session([
        "0 1 2",
        "abc",
        "0",
        "-1",
        "65",
        "3",
        "1",
        "0",
    ])

    assert "Enter a valid integer." in output

    assert (
        "Enter a value between 1 and 64."
        in output
    )

    assert "Physical Frames: 3" in output

    assert "Page Faults: 3" in output


def test_invalid_capacity_range():

    output = run_session([
        BELADY,
        "3",
        "5",
        "0",
        "65",
        "3",
        "2",
        "abc",
        "65",
        "4",
        "0",
    ])

    assert (
        "Enter a value between 1 and 64."
        in output
    )

    assert (
        "Enter a value between 3 and 64."
        in output
    )

    assert "Enter a valid integer." in output

    assert (
        "Belady anomaly detected: "
        "3 -> 4 frames, 9 -> 10 faults."
        in output
    )


def test_invalid_menu_option():

    output = run_session([
        "0 1 2",
        "3",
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
        ["0 1 2"],
        ["0 1 2", "3"],
        ["0 1 2", "3", "5", "1"],
        ["0 1 2", "3", "6"],
    ]

    for commands in sessions:

        output = run_session(commands)

        assert (
            "Returning to main menu."
            in output
        )

    outputs = []

    def interrupted_input(prompt):

        raise KeyboardInterrupt

    run_replacement_menu(
        input_fn=interrupted_input,
        output_fn=outputs.append,
    )

    assert (
        "Returning to main menu."
        in "\n".join(outputs)
    )
