"""Quality tests for the Physical Memory Monitor."""

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.memory.allocation.manager import MemoryManager

from esinos.ui.common.console import (
    create_console,
    render_plain,
)

from esinos.ui.memory.reports import memory_map

from esinos.ui.memory.menus import memory_menu


@pytest.fixture
def fragmented_memory():

    manager = MemoryManager(1024)

    manager.allocate("P1", 256)
    manager.allocate("TEMP", 128)
    manager.allocate("P2", 384)

    manager.release("TEMP")

    return manager


@pytest.mark.parametrize("width", [48, 80, 112])
def test_responsive_dashboard(fragmented_memory, width):

    output = render_plain(
        memory_map.build_visual_memory_map(
            fragmented_memory, width=width
        ),
        width=width,
    )

    assert "PHYSICAL MEMORY LAYOUT" in output
    assert "MEMORY BLOCK INVENTORY" in output
    assert "FRAGMENTATION ANALYSIS" in output

    assert all(
        cell_len(line) <= width
        for line in output.splitlines()
    )

    assert "\x1b" not in output


def test_proportional_boundaries(fragmented_memory):

    boundaries = memory_map.memory_boundaries(
        fragmented_memory, 64
    )

    assert boundaries == [0, 16, 24, 48, 64]

    bar = memory_map.build_memory_bar(
        fragmented_memory, 64
    )

    assert cell_len(bar.plain) == 65

    for position in boundaries:
        assert bar.plain[position] == "│"


def test_fragmentation_metrics(fragmented_memory):

    before = fragmented_memory.blocks

    output = render_plain(
        memory_map.build_visual_memory_map(
            fragmented_memory
        )
    )

    assert "640 B" in output
    assert "384 B" in output
    assert "256 B" in output
    assert "128 B" in output
    assert "62.50%" in output

    assert fragmented_memory.blocks == before


@pytest.mark.parametrize("full", [False, True])
def test_empty_and_full_memory(full):

    manager = MemoryManager(512)

    if full:
        manager.allocate("P1", 512)

    output = render_plain(
        memory_map.build_visual_memory_map(manager)
    )

    if full:

        assert "100.00%" in output
        assert "Memory fully allocated" in output

    else:

        assert "0.00%" in output
        assert "Free memory is contiguous" in output


def test_small_block_resolution():

    manager = MemoryManager(100000)

    manager.allocate("P1", 1)

    output = render_plain(
        memory_map.build_visual_memory_map(manager)
    )

    assert "below chart resolution" in output
    assert "P1" in output


def test_custom_callbacks_preserve_plain_mode():

    assert memory_menu.interactive_memory_console(
        lambda prompt: "0",
        lambda message: None,
    ) is None


def test_interactive_memory_session(monkeypatch):

    buffer = StringIO()

    console = create_console(
        file=buffer,
        plain=True,
        width=100,
    )

    monkeypatch.setattr(
        memory_menu,
        "interactive_memory_console",
        lambda *args: console,
    )

    answers = iter([
        "1024",
        "1", "P1", "256", "1",
        "1", "P2", "384", "2",
        "3",
        "2", "P1",
        "0",
    ])

    memory_menu.run_memory_menu(
        input_fn=lambda prompt: next(answers),
        output_fn=lambda message: None,
    )

    output = buffer.getvalue()

    assert "Physical Memory Monitor" in output
    assert "MEMORY OPERATIONS" in output
    assert "Allocated P1" in output
    assert "Allocated P2" in output
    assert "Released P1" in output
    assert "Returning to main menu" in output
