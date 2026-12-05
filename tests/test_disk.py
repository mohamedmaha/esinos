
import pytest

from esinos.filesystem.storage.disk import DEFAULT_DISK_SIZE
from esinos.filesystem.storage.disk import VirtualDisk


# ==========================================
# DISK CREATION
# ==========================================

def test_create_default_disk(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(path)

    assert isinstance(disk, VirtualDisk)

    assert disk.path == path

    assert disk.size == DEFAULT_DISK_SIZE

    assert disk.size == 10320

    assert path.exists()

    assert path.stat().st_size == 10320

    assert path.read_bytes() == bytes(10320)


def test_create_custom_size_disk(tmp_path):

    path = tmp_path / "custom.disk"

    disk = VirtualDisk.create(
        path,
        size=128,
    )

    assert disk.size == 128

    assert path.stat().st_size == 128

    assert disk.read(0, 128) == bytes(128)

    reopened = VirtualDisk.open(
        path,
        expected_size=128,
    )

    assert reopened.size == 128

    assert reopened.read(0, 128) == bytes(128)


def test_existing_disk_is_not_overwritten(tmp_path):

    path = tmp_path / "esinos.disk"

    disk = VirtualDisk.create(
        path,
        size=64,
    )

    disk.write(0, b"ESINOS")

    original = path.read_bytes()

    with pytest.raises(FileExistsError):

        VirtualDisk.create(
            path,
            size=128,
        )

    assert path.read_bytes() == original

    assert path.stat().st_size == 64


def test_open_missing_disk(tmp_path):

    path = tmp_path / "missing.disk"

    with pytest.raises(FileNotFoundError):

        VirtualDisk.open(path)

    assert not path.exists()


def test_invalid_disk_sizes(tmp_path):

    path = tmp_path / "invalid.disk"

    for size in (0, -1, -100):

        with pytest.raises(ValueError):

            VirtualDisk.create(
                path,
                size=size,
            )

        assert not path.exists()

    for size in (True, False, 1.5, "128", None):

        with pytest.raises(TypeError):

            VirtualDisk.create(
                path,
                size=size,
            )

        assert not path.exists()


def test_open_invalid_disk_image(tmp_path):

    path = tmp_path / "invalid.disk"

    path.write_bytes(b"invalid")

    original = path.read_bytes()

    with pytest.raises(ValueError):

        VirtualDisk.open(path)

    assert path.read_bytes() == original

    with pytest.raises(ValueError):

        VirtualDisk.open(tmp_path)


# ==========================================
# BINARY READ AND WRITE
# ==========================================

def test_binary_read_write_and_persistence(tmp_path):

    path = tmp_path / "binary.disk"

    disk = VirtualDisk.create(
        path,
        size=64,
    )

    payload = b"\x00\xff\x10ESINOS\x00"

    disk.write(
        10,
        payload,
    )

    assert disk.read(
        10,
        len(payload),
    ) == payload

    assert disk.read(0, 10) == bytes(10)

    assert disk.read(
        10 + len(payload),
        64 - 10 - len(payload),
    ) == bytes(64 - 10 - len(payload))

    reopened = VirtualDisk.open(
        path,
        expected_size=64,
    )

    assert reopened.read(
        10,
        len(payload),
    ) == payload

    assert path.stat().st_size == 64

    # Overlapping writes must affect only
    # the requested byte range.
    reopened.write(11, b"AB")

    expected = (
        payload[:1]
        + b"AB"
        + payload[3:]
    )

    assert reopened.read(
        10,
        len(payload),
    ) == expected


def test_first_last_and_empty_access(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "boundaries.disk",
        size=16,
    )

    disk.write(0, b"A")

    disk.write(15, b"Z")

    assert disk.read(0, 1) == b"A"

    assert disk.read(15, 1) == b"Z"

    assert disk.read(16, 0) == b""

    disk.write(16, b"")

    assert disk.read(0, 16) == (
        b"A" + bytes(14) + b"Z"
    )

    assert disk.size == 16


def test_invalid_offset_types(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "offsets.disk",
        size=16,
    )

    for offset in (True, False, 1.5, "0", None):

        with pytest.raises(TypeError):

            disk.read(offset, 1)

        with pytest.raises(TypeError):

            disk.write(offset, b"A")

    assert disk.read(0, 16) == bytes(16)


def test_out_of_bounds_operations(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "bounds.disk",
        size=16,
    )

    disk.write(0, b"ESINOS")

    original = disk.read(0, 16)

    for offset, length in (
        (-1, 1),
        (0, -1),
        (16, 1),
        (15, 2),
        (17, 0),
        (0, 17),
    ):

        with pytest.raises(ValueError):

            disk.read(offset, length)

    for offset, payload in (
        (-1, b"A"),
        (16, b"A"),
        (15, b"AB"),
        (17, b""),
        (0, bytes(17)),
    ):

        with pytest.raises(ValueError):

            disk.write(offset, payload)

    assert disk.read(0, 16) == original

    assert disk.path.stat().st_size == 16


def test_invalid_lengths_and_write_data(tmp_path):

    disk = VirtualDisk.create(
        tmp_path / "types.disk",
        size=16,
    )

    for length in (True, False, 1.5, "1", None):

        with pytest.raises(TypeError):

            disk.read(0, length)

    for payload in (
        "ESINOS",
        123,
        None,
        bytearray(b"ABC"),
        [65, 66, 67],
    ):

        with pytest.raises(TypeError):

            disk.write(0, payload)

    assert disk.read(0, 16) == bytes(16)


def test_external_disk_size_change_is_detected(tmp_path):

    path = tmp_path / "changed.disk"

    disk = VirtualDisk.create(
        path,
        size=64,
    )

    disk.write(0, b"ESINOS")

    # Simulate external disk truncation.
    with path.open("r+b") as handle:

        handle.truncate(32)

    original = path.read_bytes()

    with pytest.raises(ValueError):

        disk.read(0, 1)

    with pytest.raises(ValueError):

        disk.write(0, b"ABC")

    assert path.read_bytes() == original

    assert path.stat().st_size == 32
