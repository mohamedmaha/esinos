"""Cross-laboratory responsive and accessibility tests."""

import importlib
import re

from io import StringIO

import pytest

from rich.cells import cell_len

from esinos.ui.common.console import (
    create_console,
    render_plain,
    get_interactive_console,
)

from esinos.ui.common.layout import (
    supports_visuals,
    metric_strip,
)

from esinos.ui.common.feedback import build_feedback

from esinos.scheduling.models.process import Process
from esinos.scheduling.models.summary import SchedulingSummary

from esinos.scheduling.algorithms.fcfs import schedule_fcfs

from esinos.ui.scheduling.reports.report import (
    build_visual_report,
)

from esinos.ui.scheduling.menus.custom_scheduling import (
    build_custom_dashboard,
)

from esinos.memory.allocation.manager import MemoryManager

from esinos.ui.memory.reports.memory_map import (
    build_visual_memory_map,
)

from esinos.memory.replacement.fifo import simulate_fifo

from esinos.memory.virtual.virtual_memory_simulation import (
    simulate_virtual_memory,
)

from esinos.ui.memory.reports.virtual_memory_report import (
    build_visual_virtual_memory,
)

from esinos.memory.tlb.tlb_simulation import simulate_with_tlb

from esinos.ui.memory.reports.tlb_report import (
    build_visual_tlb_report,
)

from esinos.memory.performance.effective_access_time import (
    calculate_eat,
)

from esinos.ui.memory.reports.eat_report import (
    build_visual_eat_report,
)

from esinos.ui.memory.step_explorer import (
    make_trace,
    build_step_dashboard,
)

from esinos.filesystem.core.filesystem import FileSystem

from esinos.filesystem.analysis.consistency import (
    check_filesystem,
)

from esinos.ui.filesystem import filesystem_report as fs_report


main_menu = importlib.import_module(
    "esinos.ui.common.main_menu"
)


WIDTHS = (
    48,
    63,
    64,
    72,
    104,
    112,
    140,
)


# ==================================================
# REPRESENTATIVE WORKLOADS
# ==================================================

@pytest.fixture
def processes():

    return [
        Process("P1", 0, 6),
        Process("P2", 1, 2),
        Process("P3", 2, 4),
        Process("P4", 4, 1),
    ]


@pytest.fixture
def cpu_summary(processes):

    results, gantt = schedule_fcfs(processes)

    return SchedulingSummary(
        results=tuple(results),
        gantt=tuple(gantt),
    )


@pytest.fixture
def memory_manager():

    manager = MemoryManager(1024)

    manager.allocate("P1", 256)
    manager.allocate("P2", 128)

    return manager


@pytest.fixture
def virtual_memory():

    return simulate_virtual_memory(
        (915, 10, 130, 275, 15, 400, 20),
        8, 3, 128, "FIFO",
    )


@pytest.fixture
def tlb_result():

    return simulate_with_tlb(
        (0, 128, 10, 256, 20),
        8, 3, 128, "FIFO", 2, "FIFO",
    )


@pytest.fixture
def eat_result():

    return calculate_eat(
        tlb_hit_rate=0.4,
        memory_access_ns=100,
        tlb_lookup_ns=10,
        page_fault_rate=0,
        page_fault_penalty_ns=1000,
    )


@pytest.fixture
def replacement_trace():

    result = simulate_fifo(
        (7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2),
        3,
    )

    return make_trace(result)


@pytest.fixture
def filesystem(tmp_path):

    fs = FileSystem.create(
        tmp_path / "responsive.disk"
    )

    fs.create_file("notes.txt", b"A" * 120)

    fs.create_file(
        "révision.txt",
        b"B" * 48,
    )

    fs.create_file("empty.txt", b"")

    return fs


# ==================================================
# SHARED RENDER VALIDATOR
# ==================================================

def validate_render(renderable, width, expected=()):

    output = render_plain(
        renderable,
        width=width,
    )

    assert output.strip(), "Empty report"

    assert "\x1b" not in output, "Unexpected ANSI escape"

    maximum = min(width, 112)

    for number, line in enumerate(
        output.splitlines(),
        start=1,
    ):

        actual = cell_len(line.rstrip())

        assert actual <= maximum, (
            f"Line {number}: {actual} columns; "
            f"maximum: {maximum}\n{line!r}"
        )

    for token in expected:

        assert token in output, (
            f"Missing information: {token!r}"
        )

    return output


# ==================================================
# MAIN MENU
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_main_menu(width):

    output = validate_render(
        main_menu.build_main_menu(width=width),
        width,
    )

    for option in range(14):

        assert re.search(
            rf"\[{option}\]",
            output,
        ), f"Missing menu option {option}"


# ==================================================
# CPU SCHEDULING
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_cpu_report(cpu_summary, width):

    validate_render(
        build_visual_report(
            cpu_summary,
            "FCFS",
            width=width,
        ),
        width,
        expected=("FCFS", "P1", "P2", "P3", "P4"),
    )


@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_custom_cpu(processes, width):

    validate_render(
        build_custom_dashboard(
            processes,
            width=width,
        ),
        width,
        expected=("P1", "P2", "P3", "P4"),
    )


# ==================================================
# MEMORY MANAGEMENT
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_physical_memory(
    memory_manager, width
):

    validate_render(
        build_visual_memory_map(
            memory_manager,
            width=width,
        ),
        width,
        expected=("P1", "P2", "FREE"),
    )


@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_virtual_memory(
    virtual_memory, width
):

    validate_render(
        build_visual_virtual_memory(
            virtual_memory,
            width=width,
        ),
        width,
        expected=(
            "ADDRESS TRANSLATION TRACE",
            "FINAL PAGE TABLE",
            "FINAL PHYSICAL MEMORY",
        ),
    )


@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_tlb(tlb_result, width):

    validate_render(
        build_visual_tlb_report(
            tlb_result,
            width=width,
        ),
        width,
        expected=(
            "CACHE EVOLUTION",
            "FINAL TLB CACHE",
            "TLB",
            "MISS",
        ),
    )


@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_eat(eat_result, width):

    validate_render(
        build_visual_eat_report(
            eat_result,
            width=width,
        ),
        width,
        expected=(
            "170.00 ns",
            "200.00 ns",
            "BREAK-EVEN ANALYSIS",
        ),
    )


# ==================================================
# INTERACTIVE STEP EXPLORER
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_step_explorer(
    replacement_trace, width
):

    validate_render(
        build_step_dashboard(
            replacement_trace,
            3,
            width=width,
        ),
        width,
        expected=(
            "STEP 04 / 13",
            "PAGE FAULT",
            "Evict P7",
            "[N]",
            "[P]",
            "[0]",
        ),
    )


# ==================================================
# FILE SYSTEM REPORTS
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize(
    "builder,expected",
    [
        (
            fs_report.build_visual_file_listing,
            ("ROOT DIRECTORY", "notes.txt"),
        ),
        (
            fs_report.build_visual_inode_table,
            ("INODE TABLE", "I00", "I15"),
        ),
        (
            fs_report.build_visual_disk_map,
            ("BINARY DISK LAYOUT", "B127"),
        ),
        (
            fs_report.build_visual_block_bitmap,
            ("BINARY ENCODING", "0x07"),
        ),
        (
            fs_report.build_visual_filesystem_statistics,
            ("ALLOCATED SPACE EFFICIENCY",),
        ),
    ],
)
def test_responsive_filesystem_reports(
    filesystem, width, builder, expected
):

    before = filesystem.path.read_bytes()

    validate_render(
        builder(
            filesystem,
            width=width,
        ),
        width,
        expected=expected,
    )

    assert filesystem.path.read_bytes() == before


@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_integrity(filesystem, width):

    diagnostic = check_filesystem(
        filesystem.path
    )

    assert diagnostic.is_clean

    validate_render(
        fs_report.build_visual_consistency_report(
            diagnostic,
            width=width,
        ),
        width,
        expected=("CLEAN", "READ ONLY"),
    )


# ==================================================
# COMMON DESIGN COMPONENTS
# ==================================================

@pytest.mark.parametrize("width", WIDTHS)
def test_responsive_metric_cards(width):

    metrics = [
        ("Processes", "4"),
        ("CPU Time", "13 u"),
        ("Avg. Waiting", "3.75 u"),
        ("Utilization", "100%"),
    ]

    validate_render(
        metric_strip(
            metrics,
            width=min(width, 112),
            accent="cpu",
        ),
        width,
        expected=(
            "Processes",
            "13 u",
            "3.75 u",
            "100%",
        ),
    )


# ==================================================
# ACCESSIBILITY
# ==================================================

@pytest.mark.parametrize(
    "level",
    ["success", "info", "warning", "error"],
)
def test_feedback_does_not_depend_on_color(level):

    validate_render(
        build_feedback(
            "Example message.",
            level=level,
        ),
        48,
        expected=(
            level.upper(),
            "Example message.",
        ),
    )


class FakeTTY:

    def isatty(self):
        return True


class FakeNonTTY:

    def isatty(self):
        return False


@pytest.mark.parametrize(
    "environment",
    [
        {"NO_COLOR": "1"},
        {"TERM": "dumb"},
    ],
)
def test_accessible_environment_fallback(environment):

    assert not supports_visuals(
        stdin=FakeTTY(),
        stdout=FakeTTY(),
        environ=environment,
    )


@pytest.mark.parametrize(
    "stdin,stdout",
    [
        (FakeNonTTY(), FakeTTY()),
        (FakeTTY(), FakeNonTTY()),
        (FakeNonTTY(), FakeNonTTY()),
    ],
)
def test_redirected_stream_fallback(stdin, stdout):

    assert not supports_visuals(
        stdin=stdin,
        stdout=stdout,
        environ={"TERM": "xterm-256color"},
    )


def test_injected_callbacks_use_plain_mode():

    assert get_interactive_console(
        lambda prompt: "0",
        lambda message: None,
    ) is None


# ==================================================
# NARROW MAIN MENU FALLBACK
# ==================================================

@pytest.mark.parametrize("width", [32, 40, 47])
def test_narrow_main_menu_fallback(
    monkeypatch, width
):

    terminal = create_console(
        file=StringIO(),
        plain=True,
        width=width,
    )

    monkeypatch.setattr(
        main_menu,
        "supports_rich_menu",
        lambda **kwargs: True,
    )

    monkeypatch.setattr(
        main_menu,
        "create_console",
        lambda *args, **kwargs: terminal,
    )

    assert main_menu.show_main_menu() is False


# ==================================================
# UNICODE AND CONTROL CHARACTER SAFETY
# ==================================================

def test_unicode_file_listing(filesystem):

    validate_render(
        fs_report.build_visual_file_listing(
            filesystem,
            width=112,
        ),
        112,
        expected=("révision.txt",),
    )


def test_control_characters_remain_literal():

    output = validate_render(
        fs_report.build_file_content_viewer(
            "example.txt",
            b"Hello\x1b[31m",
            width=48,
        ),
        48,
        expected=("File read successfully.",),
    )

    assert r"\x1b" in output
