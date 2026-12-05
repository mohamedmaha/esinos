
import pytest

from esinos.memory.paging.page_table import PageTable
from esinos.memory.paging.page_table import PageTableEntry


def test_page_table_initialization():
    table = PageTable(
        page_count=4,
        frame_count=6,
    )

    assert table.page_count == 4
    assert table.frame_count == 6

    assert table.entries == (
        PageTableEntry(0),
        PageTableEntry(1),
        PageTableEntry(2),
        PageTableEntry(3),
    )

    assert table.mapped_pages == 0
    assert table.unmapped_pages == 4
    assert table.used_frames == ()
    assert table.free_frames == (0, 1, 2, 3, 4, 5)


def test_rejects_invalid_table_dimensions():
    for invalid in (None, True, "4", 4.5):

        with pytest.raises(TypeError):
            PageTable(invalid, 6)

        with pytest.raises(TypeError):
            PageTable(4, invalid)

    for invalid in (0, -1):

        with pytest.raises(ValueError):
            PageTable(invalid, 6)

        with pytest.raises(ValueError):
            PageTable(4, invalid)


def test_map_single_page():
    table = PageTable(4, 6)

    entry = table.map_page(2, 5)

    assert entry == PageTableEntry(2, 5)
    assert table.get_entry(2) == entry

    assert table.is_present(2)
    assert table.get_frame(2) == 5
    assert table.mapped_pages == 1
    assert table.unmapped_pages == 3


def test_non_contiguous_frame_mappings():
    table = PageTable(4, 6)

    table.map_page(0, 2)
    table.map_page(2, 5)
    table.map_page(3, 1)

    assert table.get_frame(0) == 2
    assert table.get_frame(1) is None
    assert table.get_frame(2) == 5
    assert table.get_frame(3) == 1

    assert table.used_frames == (1, 2, 5)
    assert table.free_frames == (0, 3, 4)
    assert table.mapped_pages == 3


def test_frame_zero_is_valid():
    table = PageTable(2, 2)

    table.map_page(1, 0)

    assert table.is_present(1) is True
    assert table.get_frame(1) == 0
    assert table.used_frames == (0,)
    assert table.free_frames == (1,)


def test_rejects_invalid_page_numbers():
    table = PageTable(4, 6)

    before = table.entries

    for invalid in (None, True, "1", 1.5):

        with pytest.raises(TypeError):
            table.get_entry(invalid)

        with pytest.raises(TypeError):
            table.map_page(invalid, 0)

    for invalid in (-1, 4, 100):

        with pytest.raises(ValueError):
            table.get_entry(invalid)

        with pytest.raises(ValueError):
            table.map_page(invalid, 0)

        with pytest.raises(ValueError):
            table.unmap_page(invalid)

    assert table.entries == before


def test_rejects_invalid_frame_numbers():
    table = PageTable(4, 6)

    before = table.entries

    for invalid in (None, True, "2", 2.5):

        with pytest.raises(TypeError):
            table.map_page(0, invalid)

    for invalid in (-1, 6, 100):

        with pytest.raises(ValueError):
            table.map_page(0, invalid)

    assert table.entries == before


def test_conflicting_mapping_preserves_state():
    table = PageTable(4, 6)

    table.map_page(0, 2)
    table.map_page(1, 3)

    before = table.entries

    with pytest.raises(ValueError):
        table.map_page(1, 2)

    assert table.entries == before
    assert table.get_frame(0) == 2
    assert table.get_frame(1) == 3
    assert table.mapped_pages == 2


def test_unmap_releases_frame():
    table = PageTable(4, 6)

    table.map_page(0, 2)

    entry = table.unmap_page(0)

    assert entry == PageTableEntry(0)
    assert table.is_present(0) is False
    assert table.get_frame(0) is None

    assert 2 in table.free_frames
    assert table.mapped_pages == 0

    # The released frame can be reused
    table.map_page(1, 2)

    assert table.get_frame(1) == 2


def test_remapping_releases_previous_frame():
    table = PageTable(4, 6)

    table.map_page(0, 2)
    table.map_page(0, 5)

    assert table.get_frame(0) == 5
    assert table.mapped_pages == 1
    assert table.used_frames == (5,)
    assert 2 in table.free_frames


def test_repeated_operations_are_idempotent():
    table = PageTable(2, 2)

    first = table.map_page(0, 1)
    second = table.map_page(0, 1)

    assert first == second
    assert table.mapped_pages == 1

    table.unmap_page(0)
    table.unmap_page(0)

    assert table.mapped_pages == 0
    assert table.free_frames == (0, 1)


def test_more_pages_than_physical_frames():
    table = PageTable(
        page_count=8,
        frame_count=3,
    )

    table.map_page(0, 0)
    table.map_page(4, 1)
    table.map_page(7, 2)

    assert table.mapped_pages == 3
    assert table.unmapped_pages == 5
    assert table.free_frames == ()

    snapshot = table.entries

    with pytest.raises(ValueError):
        table.map_page(2, 1)

    assert table.entries == snapshot

    table.unmap_page(4)
    table.map_page(2, 1)

    assert table.is_present(4) is False
    assert table.get_frame(2) == 1
    assert table.mapped_pages == 3

    # The old snapshot remains unchanged
    assert snapshot[4] == PageTableEntry(4, 1)
