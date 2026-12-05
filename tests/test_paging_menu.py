
from esinos.ui.memory.menus.paging_menu import run_paging_menu

def run_session(commands):
    """Execute an interactive menu session."""

    iterator = iter(commands)

    outputs = []

    def fake_input(prompt):

        try:

            return next(iterator)

        except StopIteration:

            raise EOFError from None

    run_paging_menu(
        input_fn=fake_input,
        output_fn=outputs.append,
    )

    return "\n".join(outputs)

def test_show_empty_page_table():

    output = run_session([
        "4", "2", "128",
        "3",
        "0",
    ])

    assert "PAGING MENU" in output

    assert "PAGE TABLE" in output

    assert "Page 0 -> - | ABSENT" in output
    assert "Page 3 -> - | ABSENT" in output

    assert "Mapped Pages: 0" in output
    assert "Unmapped Pages: 4" in output

    assert "Used Frames: 0" in output
    assert "Free Frames: 2" in output

def test_map_page_and_translate_frame_zero():

    output = run_session([
        "8", "4", "128",
        "1", "2", "0",
        "4", "275",
        "0",
    ])

    assert "Mapped Page 2 to Frame 0." in output

    assert "Logical Address: 275" in output

    assert "Page Number: 2" in output
    assert "Offset: 19" in output

    assert "Frame Number: 0" in output

    assert "Physical Address: 19" in output

    assert "Calculation: 0 * 128 + 19 = 19" in output

def test_translate_nonzero_frame():

    output = run_session([
        "8", "4", "128",
        "1", "2", "3",
        "4", "275",
        "0",
    ])

    assert "Frame Number: 3" in output

    assert "Physical Address: 403" in output

    assert "Calculation: 3 * 128 + 19 = 403" in output

def test_page_fault_on_unmapped_page():

    output = run_session([
        "8", "4", "128",
        "4", "275",
        "0",
    ])

    assert (
        "Page fault: page 2 is not present."
        in output
    )

    assert "Physical Address:" not in output

def test_unmap_page_causes_page_fault():

    output = run_session([
        "8", "4", "128",
        "1", "2", "0",
        "2", "2",
        "2", "2",
        "4", "275",
        "3",
        "0",
    ])

    assert "Unmapped Page 2." in output

    assert "Page 2 is already unmapped." in output

    assert (
        "Page fault: page 2 is not present."
        in output
    )

    assert "Mapped Pages: 0" in output

    assert "Free Frames: 4" in output

def test_rejects_occupied_frame():

    output = run_session([
        "8", "4", "128",
        "1", "0", "0",
        "1", "1", "0",
        "3",
        "0",
    ])

    assert "Mapping failed:" in output

    assert "Page 0 -> Frame 0 | PRESENT" in output

    assert "Page 1 -> - | ABSENT" in output

    assert "Mapped Pages: 1" in output

def test_remapping_releases_previous_frame():

    output = run_session([
        "8", "4", "128",
        "1", "0", "0",
        "1", "0", "1",
        "1", "2", "0",
        "3",
        "0",
    ])

    assert "Page 0 -> Frame 1 | PRESENT" in output

    assert "Page 2 -> Frame 0 | PRESENT" in output

    assert "Mapped Pages: 2" in output

    assert "Used Frames: 2" in output

    assert "Mapping failed:" not in output

def test_invalid_configuration_is_retried():

    output = run_session([
        "abc", "0", "257", "4",
        "-1", "2",
        "0", "65537", "128",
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

    assert (
        "Configuration: 4 pages | "
        "2 frames | Page size: 128 B"
        in output
    )

def test_invalid_page_and_frame_are_retried():

    output = run_session([
        "4", "2", "128",
        "1",
        "-1", "4", "2",
        "-1", "2", "1",
        "3",
        "0",
    ])

    assert (
        "Enter a value between 0 and 3."
        in output
    )

    assert (
        "Enter a value between 0 and 1."
        in output
    )

    assert "Mapped Page 2 to Frame 1." in output

    assert "Page 2 -> Frame 1 | PRESENT" in output

def test_invalid_logical_address_is_retried():

    output = run_session([
        "4", "2", "128",
        "1", "3", "1",
        "4",
        "-1", "512", "abc", "511",
        "0",
    ])

    assert (
        "Enter a value between 0 and 511."
        in output
    )

    assert "Enter a valid integer." in output

    assert "Logical Address: 511" in output

    assert "Page Number: 3" in output
    assert "Offset: 127" in output

    assert "Physical Address: 255" in output

def test_invalid_menu_option_then_exit():

    output = run_session([
        "4", "2", "128",
        "99",
        "0",
    ])

    assert "Invalid option." in output

    assert "Returning to main menu." in output

def test_eof_and_keyboard_interrupt_exit_safely():

    output = run_session([
        "4", "2", "128",
        "1",
    ])

    assert "Returning to main menu." in output

    outputs = []

    def interrupted_input(prompt):

        raise KeyboardInterrupt

    run_paging_menu(
        input_fn=interrupted_input,
        output_fn=outputs.append,
    )

    assert (
        "Returning to main menu."
        in "\n".join(outputs)
    )