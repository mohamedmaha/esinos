
from dataclasses import FrozenInstanceError

import pytest

from esinos.memory.paging.page_table import PageTable
from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.address_translation import TranslationResult
from esinos.memory.paging.address_translation import PageFaultError


def make_translator():
    table = PageTable(
        page_count=4,
        frame_count=6,
    )

    table.map_page(0, 2)
    table.map_page(2, 5)
    table.map_page(3, 1)

    return AddressTranslator(
        page_table=table,
        page_size=128,
    )


def test_translator_initialization():
    translator = make_translator()

    assert translator.page_size == 128
    assert translator.logical_memory_size == 512
    assert translator.physical_memory_size == 768

    assert isinstance(
        translator.page_table,
        PageTable,
    )


def test_rejects_invalid_page_table():
    for invalid in (None, 128, "table", []):
        with pytest.raises(TypeError):
            AddressTranslator(invalid, 128)


def test_rejects_invalid_page_size():
    table = PageTable(4, 6)

    for invalid in (None, True, "128", 1.5):
        with pytest.raises(TypeError):
            AddressTranslator(table, invalid)

    for invalid in (0, -128):
        with pytest.raises(ValueError):
            AddressTranslator(table, invalid)


def test_split_address():
    translator = make_translator()

    assert translator.split_address(275) == (2, 19)
    assert translator.split_address(0) == (0, 0)
    assert translator.split_address(127) == (0, 127)
    assert translator.split_address(128) == (1, 0)
    assert translator.split_address(511) == (3, 127)


def test_reference_address_translation():
    translator = make_translator()

    result = translator.translate(275)

    assert result == TranslationResult(
        logical_address=275,
        page_number=2,
        offset=19,
        frame_number=5,
        physical_address=659,
    )


def test_translation_at_page_boundaries():
    translator = make_translator()

    cases = [
        (0, 256),
        (127, 383),
        (256, 640),
        (383, 767),
        (384, 128),
        (511, 255),
    ]

    for logical, physical in cases:
        result = translator.translate(logical)

        assert result.physical_address == physical


def test_page_fault_contains_details():
    translator = make_translator()

    before = translator.page_table.entries

    with pytest.raises(PageFaultError) as error:
        translator.translate(150)

    exception = error.value

    assert exception.logical_address == 150
    assert exception.page_number == 1
    assert exception.offset == 22

    assert "Page fault" in str(exception)

    # A failed translation must not change mappings
    assert translator.page_table.entries == before


def test_rejects_out_of_range_addresses():
    translator = make_translator()

    for address in (-1, 512, 1000):

        with pytest.raises(ValueError):
            translator.translate(address)

        with pytest.raises(ValueError):
            translator.split_address(address)


def test_rejects_invalid_address_types():
    translator = make_translator()

    for address in (None, True, "275", 2.5):

        with pytest.raises(TypeError):
            translator.translate(address)

        with pytest.raises(TypeError):
            translator.split_address(address)


def test_translation_to_physical_frame_zero():
    table = PageTable(3, 2)

    table.map_page(2, 0)

    translator = AddressTranslator(
        table,
        page_size=64,
    )

    result = translator.translate(135)

    assert result.page_number == 2
    assert result.offset == 7
    assert result.frame_number == 0
    assert result.physical_address == 7


def test_translation_reflects_mapping_changes():
    translator = make_translator()

    table = translator.page_table

    first = translator.translate(275)

    assert first.physical_address == 659

    table.map_page(2, 4)

    second = translator.translate(275)

    assert second.physical_address == 531

    table.unmap_page(2)

    with pytest.raises(PageFaultError):
        translator.translate(275)

    table.map_page(2, 0)

    third = translator.translate(275)

    assert third.physical_address == 19

    # Previous results remain unchanged
    assert first.physical_address == 659


def test_translation_result_is_immutable():
    translator = make_translator()

    before = translator.page_table.entries

    result = translator.translate(275)

    with pytest.raises(FrozenInstanceError):
        result.physical_address = 100

    assert result.physical_address == 659

    assert translator.page_table.entries == before
