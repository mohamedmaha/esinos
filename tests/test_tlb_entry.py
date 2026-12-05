
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.tlb.tlb import TLBEntry


def test_tlb_entry_initialization():

    entry = TLBEntry(
        page_number=2,
        frame_number=5,
    )

    assert entry.page_number == 2
    assert entry.frame_number == 5


def test_tlb_entry_accepts_zero():

    entry = TLBEntry(0, 0)

    assert entry.page_number == 0
    assert entry.frame_number == 0


def test_tlb_entry_rejects_invalid_page_types():

    for value in (None, True, "2", 2.5):

        with pytest.raises(TypeError):
            TLBEntry(value, 5)


def test_tlb_entry_rejects_negative_pages():

    for value in (-1, -10, -100):

        with pytest.raises(ValueError):
            TLBEntry(value, 5)


def test_tlb_entry_rejects_invalid_frame_types():

    for value in (None, True, "5", 5.5):

        with pytest.raises(TypeError):
            TLBEntry(2, value)


def test_tlb_entry_rejects_negative_frames():

    for value in (-1, -10, -100):

        with pytest.raises(ValueError):
            TLBEntry(2, value)


def test_tlb_entry_is_immutable():

    entry = TLBEntry(2, 5)

    with pytest.raises(FrozenInstanceError):
        entry.page_number = 3

    with pytest.raises(FrozenInstanceError):
        entry.frame_number = 7

    assert entry.page_number == 2
    assert entry.frame_number == 5


def test_tlb_entry_equality_and_hashing():

    first = TLBEntry(2, 5)
    second = TLBEntry(2, 5)
    third = TLBEntry(2, 7)

    assert first == second
    assert first != third

    assert hash(first) == hash(second)

    entries = {
        first,
        second,
        third,
    }

    assert len(entries) == 2
