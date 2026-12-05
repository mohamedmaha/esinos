
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.paging.page_table import PageTableEntry


def test_unmapped_page():
    entry = PageTableEntry(page_number=2)

    assert entry.page_number == 2
    assert entry.frame_number is None
    assert entry.present is False


def test_page_mapped_to_frame_zero():
    entry = PageTableEntry(
        page_number=3,
        frame_number=0,
    )

    assert entry.present is True
    assert entry.frame_number == 0


def test_page_mapped_to_nonzero_frame():
    entry = PageTableEntry(2, 5)

    assert entry.page_number == 2
    assert entry.frame_number == 5
    assert entry.present is True


def test_rejects_invalid_page_number_types():
    for value in (None, True, "2", 2.5):
        with pytest.raises(TypeError):
            PageTableEntry(value)


def test_rejects_negative_page_number():
    with pytest.raises(ValueError):
        PageTableEntry(-1)


def test_rejects_invalid_frame_numbers():
    for value in (True, "5", 5.5):
        with pytest.raises(TypeError):
            PageTableEntry(2, value)

    with pytest.raises(ValueError):
        PageTableEntry(2, -1)


def test_mapping_and_unmapping_are_immutable():
    original = PageTableEntry(2)

    mapped = original.map_to(5)
    unmapped = mapped.unmap()

    assert original.present is False
    assert mapped == PageTableEntry(2, 5)
    assert unmapped == PageTableEntry(2)

    assert mapped is not original
    assert unmapped is not mapped

    with pytest.raises(ValueError):
        original.map_to(-2)


def test_entry_is_frozen_and_hashable():
    first = PageTableEntry(2, 5)
    second = PageTableEntry(2, 5)

    assert first == second
    assert hash(first) == hash(second)

    with pytest.raises(FrozenInstanceError):
        first.frame_number = 7

    assert first.frame_number == 5
