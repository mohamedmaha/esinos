
import random

import pytest

from esinos.memory.paging.page_table import PageTable
from esinos.memory.paging.page_table import PageTableEntry

from esinos.memory.paging.address_translation import AddressTranslator
from esinos.memory.paging.address_translation import TranslationResult
from esinos.memory.paging.address_translation import PageFaultError


def assert_paging_consistent(table, reference):
    """Compare the real table with an independent model."""

    expected_used = set(reference.values())

    expected_free = set(
        range(table.frame_count)
    ) - expected_used

    assert table.mapped_pages == len(reference)

    assert table.unmapped_pages == (
        table.page_count - len(reference)
    )

    assert table.used_frames == tuple(
        sorted(expected_used)
    )

    assert table.free_frames == tuple(
        sorted(expected_free)
    )

    assert (
        len(table.used_frames)
        + len(table.free_frames)
        == table.frame_count
    )

    actual_frames = [
        entry.frame_number
        for entry in table.entries
        if entry.present
    ]

    # Physical frames must not be shared
    assert len(actual_frames) == len(
        set(actual_frames)
    )

    assert len(table.entries) == table.page_count

    # Verify every logical page
    for page in range(table.page_count):

        expected_frame = reference.get(page)

        assert table.get_frame(page) == expected_frame

        assert table.is_present(page) == (
            expected_frame is not None
        )

        assert table.get_entry(page) == PageTableEntry(
            page, expected_frame
        )


def assert_translation_consistent(
    translator,
    reference,
    address,
):
    """Verify translation using independent calculations."""

    size = translator.page_size

    page = address // size
    offset = address - page * size

    frame = reference.get(page)

    if frame is None:

        with pytest.raises(PageFaultError) as error:
            translator.translate(address)

        assert error.value.page_number == page
        assert error.value.offset == offset
        assert error.value.logical_address == address

    else:
        result = translator.translate(address)

        expected_physical = frame * size + offset

        assert result == TranslationResult(
            logical_address=address,
            page_number=page,
            offset=offset,
            frame_number=frame,
            physical_address=expected_physical,
        )

        assert (
            0 <= result.physical_address
            < translator.physical_memory_size
        )

        # Translation preserves the offset
        assert (
            result.physical_address % size
            == address % size
        )

@pytest.mark.parametrize(
    "seed",
    [2026, 2027, 2028],
)
def test_randomized_paging_against_reference(seed):
    """Audit 50 reproducible paging scenarios per seed."""

    rng = random.Random(seed)

    for _ in range(50):

        page_count = rng.randint(1, 20)
        frame_count = rng.randint(1, 12)

        page_size = rng.choice(
            [1, 16, 32, 64, 128, 256, 4096]
        )

        table = PageTable(
            page_count,
            frame_count,
        )

        translator = AddressTranslator(
            table,
            page_size,
        )

        reference = {}

        for _ in range(40):

            operation = rng.choice(
                ["map", "unmap", "translate"]
            )

            page = rng.randrange(page_count)

            before = table.entries

            if operation == "map":

                frame = rng.randrange(frame_count)

                conflict = any(
                    owner != page
                    and mapped_frame == frame
                    for owner, mapped_frame
                    in reference.items()
                )

                if conflict:

                    with pytest.raises(ValueError):
                        table.map_page(page, frame)

                    assert table.entries == before

                else:

                    table.map_page(page, frame)

                    reference[page] = frame

            elif operation == "unmap":

                table.unmap_page(page)

                reference.pop(page, None)

            else:

                address = rng.randrange(
                    translator.logical_memory_size
                )

                assert_translation_consistent(
                    translator,
                    reference,
                    address,
                )

                assert table.entries == before

            # Check all invariants after every operation
            assert_paging_consistent(
                table,
                reference,
            )

            # Verify another address after each operation
            address = rng.randrange(
                translator.logical_memory_size
            )

            assert_translation_consistent(
                translator,
                reference,
                address,
            )

def test_exhaustive_address_translation():
    """Verify every byte in a small logical address space."""

    table = PageTable(4, 6)

    reference = {
        0: 2,
        2: 5,
        3: 1,
    }

    for page, frame in reference.items():
        table.map_page(page, frame)

    translator = AddressTranslator(table, 128)

    for address in range(512):

        assert_translation_consistent(
            translator,
            reference,
            address,
        )


def test_all_unmapped_pages_generate_faults():

    table = PageTable(4, 2)

    translator = AddressTranslator(table, 16)

    before = table.entries

    for address in range(64):

        with pytest.raises(PageFaultError):
            translator.translate(address)

    assert table.entries == before
    assert table.mapped_pages == 0
    assert table.free_frames == (0, 1)


def test_full_physical_memory_replacement_cycle():

    table = PageTable(5, 2)

    table.map_page(0, 0)
    table.map_page(1, 1)

    translator = AddressTranslator(table, 64)

    assert table.free_frames == ()

    before = table.entries

    # A conflicting mapping must be rejected
    with pytest.raises(ValueError):
        table.map_page(2, 0)

    assert table.entries == before

    # Manually replace page 0 with page 2
    table.unmap_page(0)
    table.map_page(2, 0)

    assert table.free_frames == ()

    with pytest.raises(PageFaultError):
        translator.translate(10)

    result = translator.translate(138)

    assert result.page_number == 2
    assert result.offset == 10
    assert result.frame_number == 0
    assert result.physical_address == 10


def test_remapping_never_returns_stale_translation():

    table = PageTable(1, 4)

    translator = AddressTranslator(table, 128)

    previous_results = []

    for frame in (0, 3, 1, 2, 0):

        table.map_page(0, frame)

        result = translator.translate(19)

        assert result.frame_number == frame
        assert result.physical_address == (
            frame * 128 + 19
        )

        previous_results.append(result)

    # Old results remain immutable snapshots
    assert previous_results[0].physical_address == 19
    assert previous_results[1].physical_address == 403

    table.unmap_page(0)

    with pytest.raises(PageFaultError):
        translator.translate(19)


def test_single_byte_page_size():

    table = PageTable(3, 4)

    reference = {
        0: 3,
        1: 0,
        2: 2,
    }

    for page, frame in reference.items():
        table.map_page(page, frame)

    translator = AddressTranslator(table, 1)

    for address in range(3):

        result = translator.translate(address)

        assert result.offset == 0

        assert_translation_consistent(
            translator,
            reference,
            address,
        )


def test_non_power_of_two_page_size():

    table = PageTable(3, 4)

    reference = {
        0: 3,
        1: 1,
        2: 0,
    }

    for page, frame in reference.items():
        table.map_page(page, frame)

    translator = AddressTranslator(table, 100)

    assert translator.logical_memory_size == 300
    assert translator.physical_memory_size == 400

    for address in range(300):

        assert_translation_consistent(
            translator,
            reference,
            address,
        )


def test_invalid_operations_preserve_paging_state():

    table = PageTable(4, 6)

    reference = {
        0: 2,
        2: 5,
    }

    for page, frame in reference.items():
        table.map_page(page, frame)

    translator = AddressTranslator(table, 128)

    before = table.entries

    invalid_operations = [
        lambda: table.map_page(-1, 0),
        lambda: table.map_page(4, 0),
        lambda: table.map_page(1, -1),
        lambda: table.map_page(1, 6),
        lambda: table.map_page(1, 2),
        lambda: table.unmap_page(4),
        lambda: translator.translate(-1),
        lambda: translator.translate(512),
    ]

    for operation in invalid_operations:

        with pytest.raises(ValueError):
            operation()

        assert table.entries == before

        assert_paging_consistent(
            table,
            reference,
        )
