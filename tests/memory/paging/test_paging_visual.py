"""Visual quality tests for the paging laboratory."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.paging.page_table import PageTable

from esinos.memory.paging.address_translation import (
    AddressTranslator,
    PageFaultError,
)

from esinos.ui.common import console

from esinos.ui.common.console import (
    render_plain,
    create_console,
    get_interactive_console,
)

from esinos.ui.memory.reports import paging_report
from esinos.ui.memory.menus import paging_menu


@pytest.fixture
def table():

    result = PageTable(8, 4)

    result.map_page(0, 0)
    result.map_page(2, 3)
    result.map_page(5, 1)

    return result


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_paging_dashboard(table, width):

    output = render_plain(
        paging_report.build_paging_dashboard(
            table,
            128,
            width=width,
        ),
        width=width,
    )

    assert "LOGICAL PAGE SPACE" in output
    assert "PHYSICAL FRAME OCCUPANCY" in output
    assert "PAGE TABLE" in output
    assert "75.00%" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_successful_translation(table):

    translator = AddressTranslator(table, 128)

    result = translator.translate(275)

    output = render_plain(
        paging_report.build_translation_report(
            result, 128
        )
    )

    assert "Page 2 -> Frame 3" in output
    assert "3 * 128 + 19 = 403" in output
    assert "Translation completed successfully" in output


def test_page_fault_translation(table):

    translator = AddressTranslator(table, 128)

    before = table.entries

    with pytest.raises(PageFaultError) as caught:

        translator.translate(400)

    output = render_plain(
        paging_report.build_translation_report(
            caught.value,
            128,
        )
    )

    assert "PAGE FAULT" in output
    assert "Page 3 is not present" in output
    assert "Physical address cannot be resolved" in output

    assert table.entries == before


@pytest.mark.parametrize("full", [False, True])
def test_empty_and_full_frames(full):

    table = PageTable(4, 4)

    if full:

        for page in range(4):
            table.map_page(page, page)

    output = render_plain(
        paging_report.build_paging_dashboard(
            table, 128
        )
    )

    assert (
        "100.00%" if full else "0.00%"
    ) in output


def test_dashboard_is_read_only(table):

    before = table.entries

    render_plain(
        paging_report.build_paging_dashboard(
            table, 128
        )
    )

    assert table.entries == before


def test_large_configuration_summary():

    table = PageTable(256, 256)

    output = render_plain(
        paging_report.build_paging_dashboard(
            table,
            128,
            details=False,
        )
    )

    assert "complete page table" in output
    assert "01 / LOGICAL PAGE SPACE" not in output
    assert "02 / PHYSICAL FRAME OCCUPANCY" not in output


def test_injected_callbacks_preserve_plain_mode():

    assert get_interactive_console(
        lambda prompt: "0",
        lambda message: None,
    ) is None


def test_interactive_paging_session(monkeypatch):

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
        "8", "4", "128",
        "1", "2", "3",
        "3",
        "4", "275",
        "4", "400",
        "2", "2",
        "4", "275",
        "0",
    ])

    paging_menu.run_paging_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "Mapped Page 2 to Frame 3" in output
    assert "3 * 128 + 19 = 403" in output
    assert "Unmapped Page 2" in output
    assert output.count("03 / PAGE FAULT") == 2
    assert "Returning to main menu" in output
