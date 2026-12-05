
import random

from contextlib import contextmanager
from dataclasses import dataclass

import pytest

from esinos.filesystem.storage import persistence
from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.analysis.consistency import check_image
from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.ui.filesystem.filesystem_menu import run_filesystem_menu


# ==================================================
# INDEPENDENT REFERENCE MODEL
# ==================================================

@dataclass(frozen=True)
class ReferenceFile:
    inode: int
    content: bytes
    blocks: tuple[int, ...]


class ReferenceFileSystem:
    """Independent model using basic Python structures."""

    def __init__(self):
        self.files: dict[str, ReferenceFile] = {}

    def free_blocks(self):
        occupied = {
            block
            for file in self.files.values()
            for block in file.blocks
        }

        return sorted(set(range(128)) - occupied)

    def create(self, name, content):
        if name in self.files:
            raise FileExistsError(name)

        if len(self.files) == 16:
            raise ValueError("No free inode.")

        occupied_inodes = {
            file.inode
            for file in self.files.values()
        }

        inode = min(
            set(range(16)) - occupied_inodes
        )

        count = (len(content) + 63) // 64

        available = self.free_blocks()

        if count > len(available):
            raise ValueError("Not enough blocks.")

        self.files[name] = ReferenceFile(
            inode,
            content,
            tuple(available[:count]),
        )

    def write(self, name, content):
        if name not in self.files:
            raise FileNotFoundError(name)

        old = self.files[name]

        count = (len(content) + 63) // 64

        blocks = old.blocks[:count]

        missing = count - len(blocks)

        available = self.free_blocks()

        if missing > len(available):
            raise ValueError("Not enough blocks.")

        blocks += tuple(available[:missing])

        self.files[name] = ReferenceFile(
            old.inode,
            content,
            blocks,
        )

    def read(self, name):
        if name not in self.files:
            raise FileNotFoundError(name)

        return self.files[name].content

    def delete(self, name):
        if name not in self.files:
            raise FileNotFoundError(name)

        del self.files[name]


# ==================================================
# INDEPENDENT BINARY IMAGE ENCODER
# ==================================================

def uint32(value):
    return value.to_bytes(4, "little")


def reference_image(model):
    """Build the expected disk without ESINOS serializers."""

    image = bytearray(10320)

    header_values = (
        1,       # Version
        64,      # Block size
        128,     # Data block count
        16,      # Inode count
        64,      # Inode size
        8,       # Direct pointers
        64,      # Directory entry size
        48,      # Maximum filename bytes
        64,      # Bitmap offset
        16,      # Bitmap size
        80,      # Inode table offset
        1104,    # Directory offset
        2128,    # Data offset
        10320,   # Disk size
    )

    header = b"ESINOSFS" + b"".join(
        uint32(value)
        for value in header_values
    )

    image[:64] = header

    bitmap = 0

    for name, file in model.files.items():
        size = len(file.content)
        count = len(file.blocks)

        pointers = file.blocks + (
            (0xFFFFFFFF,) * (8 - count)
        )

        inode_record = b"".join(
            uint32(value)
            for value in (1, size, count, *pointers)
        ) + bytes(20)

        start = 80 + file.inode * 64

        image[start:start + 64] = inode_record

        encoded = name.encode("utf-8")

        directory_record = (
            uint32(1)
            + uint32(file.inode)
            + uint32(len(encoded))
            + encoded.ljust(48, b"\x00")
            + bytes(4)
        )

        start = 1104 + file.inode * 64

        image[start:start + 64] = directory_record

        for index, block in enumerate(file.blocks):
            bitmap |= 1 << block

            start = 2128 + block * 64

            chunk = file.content[
                index * 64:(index + 1) * 64
            ]

            image[start:start + 64] = (
                chunk.ljust(64, b"\x00")
            )

    image[64:80] = bitmap.to_bytes(16, "little")

    return bytes(image)


# ==================================================
# GLOBAL INVARIANT VERIFICATION
# ==================================================

def assert_matches_reference(fs, model):
    """Verify logical state and the complete binary image."""

    expected = model.files

    assert fs.file_count == len(expected)

    entries = fs.list_files()

    actual_directory = {
        entry.name: entry.inode_number
        for entry in entries
    }

    assert actual_directory == {
        name: file.inode
        for name, file in expected.items()
    }

    inodes = fs.get_inode_table()

    assert len(inodes) == 16

    owners = [None] * 128

    total_data = 0
    used_blocks = 0

    for name, file in expected.items():
        inode = inodes[file.inode]

        assert inode.allocated
        assert inode.size == len(file.content)
        assert inode.blocks == file.blocks

        assert fs.read_file(name) == file.content

        total_data += len(file.content)
        used_blocks += len(file.blocks)

        for block in file.blocks:
            assert owners[block] is None
            owners[block] = file.inode

    occupied_inodes = {
        file.inode
        for file in expected.values()
    }

    for number, inode in enumerate(inodes):
        if number not in occupied_inodes:
            assert inode.is_free
            assert inode.blocks == ()
            assert inode.size == 0

    assert fs.get_block_owners() == tuple(owners)

    expected_bitmap = tuple(
        owner is not None
        for owner in owners
    )

    assert fs.get_block_bitmap() == expected_bitmap

    stats = fs.get_statistics()

    assert stats.file_count == len(expected)
    assert stats.used_inodes == len(expected)
    assert stats.free_inodes == 16 - len(expected)

    assert stats.used_blocks == used_blocks
    assert stats.free_blocks == 128 - used_blocks

    assert stats.useful_data == total_data
    assert stats.allocated_space == used_blocks * 64
    assert stats.free_space == (128 - used_blocks) * 64

    assert stats.internal_fragmentation == (
        used_blocks * 64 - total_data
    )

    assert stats.block_utilization == pytest.approx(
        used_blocks / 128 * 100
    )

    assert stats.inode_utilization == pytest.approx(
        len(expected) / 16 * 100
    )

    expected_efficiency = (
        total_data / (used_blocks * 64) * 100
        if used_blocks else 0.0
    )

    assert stats.storage_efficiency == pytest.approx(
        expected_efficiency
    )

    # Independent comparison of every disk byte.
    actual_image = fs.path.read_bytes()

    assert len(actual_image) == 10320

    assert actual_image == reference_image(model)

    diagnostic = check_image(actual_image)

    assert diagnostic.is_clean, diagnostic.issues


# ==================================================
# RANDOMIZED MODEL-BASED TESTING
# ==================================================

@pytest.mark.parametrize(
    "seed",
    [2034, 2035, 2036, 2037],
)
def test_randomized_crud_reference_audit(tmp_path, seed):
    rng = random.Random(seed)

    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    model = ReferenceFileSystem()

    names = [
        f"file{i:02d}.bin"
        for i in range(22)
    ] + [
        "résumé.txt",
        "ملف.txt",
    ]

    sizes = [
        0, 1, 63, 64, 65,
        127, 128, 129,
        255, 256, 511, 512,
    ]

    assert_matches_reference(fs, model)

    for step in range(500):
        operation = rng.choices(
            ["create", "read", "write", "delete", "reopen"],
            weights=[30, 15, 30, 20, 5],
            k=1,
        )[0]

        before = path.read_bytes()

        if operation == "reopen":
            fs = FileSystem.open(path)

        else:
            if (
                operation != "create"
                and model.files
                and rng.random() < 0.75
            ):
                name = rng.choice(
                    sorted(model.files)
                )
            else:
                name = rng.choice(names)

            size = (
                rng.choice(sizes)
                if rng.random() < 0.7
                else rng.randint(0, 512)
            )

            content = rng.randbytes(size)

            args = (
                (name, content)
                if operation in ("create", "write")
                else (name,)
            )

            reference_operation = getattr(
                model,
                operation,
            )

            actual_operation = getattr(
                fs,
                f"{operation}_file",
            )

            try:
                expected_result = reference_operation(*args)

            except (ValueError, FileNotFoundError,
                    FileExistsError) as error:

                with pytest.raises(type(error)):
                    actual_operation(*args)

                assert path.read_bytes() == before

            else:
                result = actual_operation(*args)

                if operation == "read":
                    assert result == expected_result
                    assert path.read_bytes() == before

                elif operation in ("create", "write"):
                    reference = model.files[name]

                    assert result.inode_number == reference.inode
                    assert result.blocks == reference.blocks

        try:
            assert_matches_reference(fs, model)

        except AssertionError as error:
            raise AssertionError(
                f"Audit failed: seed={seed}, "
                f"step={step}, operation={operation}"
            ) from error


# ==================================================
# ATOMIC PERSISTENCE FAILURE AUDIT
# ==================================================

@pytest.mark.parametrize(
    "operation",
    ["create", "write", "delete"],
)
@pytest.mark.parametrize(
    "failure",
    ["short_write", "fsync"],
)
def test_persistence_failure_audit(
    tmp_path,
    monkeypatch,
    operation,
    failure,
):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    model = ReferenceFileSystem()

    fs.create_file("target.bin", b"A" * 150)
    model.create("target.bin", b"A" * 150)

    fs.create_file("other.bin", b"B" * 90)
    model.create("other.bin", b"B" * 90)

    before = path.read_bytes()

    if operation == "create":
        args = ("new.bin", b"C" * 250)

    elif operation == "write":
        args = ("target.bin", b"D" * 250)

    else:
        args = ("target.bin",)

    actual_operation = getattr(
        fs,
        f"{operation}_file",
    )

    real_temporary_file = (
        persistence.tempfile.NamedTemporaryFile
    )

    class ShortWriteHandle:
        def __init__(self, handle):
            self.handle = handle

        def __getattr__(self, name):
            return getattr(self.handle, name)

        def write(self, data):
            partial = data[:len(data) // 2]

            return self.handle.write(partial)

    @contextmanager
    def short_write_file(*args, **kwargs):
        with real_temporary_file(
            *args, **kwargs
        ) as handle:
            yield ShortWriteHandle(handle)

    def failed_sync(*args, **kwargs):
        raise OSError("Injected fsync failure.")

    with monkeypatch.context() as patch:

        if failure == "short_write":
            patch.setattr(
                persistence.tempfile,
                "NamedTemporaryFile",
                short_write_file,
            )

        else:
            patch.setattr(
                persistence.os,
                "fsync",
                failed_sync,
            )

        with pytest.raises(OSError):
            actual_operation(*args)

    # Failure must leave the original image intact.
    assert path.read_bytes() == before

    assert list(
        tmp_path.glob(".esinos.disk.*.tmp")
    ) == []

    reopened = FileSystem.open(path)

    assert_matches_reference(reopened, model)

    # Retry the operation normally.
    actual_operation(*args)

    getattr(model, operation)(*args)

    assert_matches_reference(fs, model)


# ==================================================
# TARGETED BINARY CORRUPTION AUDIT
# ==================================================

@pytest.mark.parametrize(
    "offset,replacement,expected_code,structural_error",
    [
        (
            0, b"INVALID!",
            "INVALID_SUPERBLOCK", True,
        ),
        (
            80, b"\x02",
            "INVALID_INODE", True,
        ),
        (
            1104, b"\x02",
            "INVALID_DIRECTORY_ENTRY", True,
        ),
        (
            64, b"\x06",
            "REFERENCED_BLOCK_FREE", True,
        ),
        (
            64, b"\x87",
            "ORPHAN_BLOCK", True,
        ),
        (
            2128 + 9 * 64, b"\xff",
            "DIRTY_FREE_BLOCK", False,
        ),
        (
            2128 + 64 + 1, b"\xff",
            "INVALID_FILE_PADDING", False,
        ),
        (
            1104 + 64 + 12, b"first.bin",
            "DUPLICATE_FILENAME", True,
        ),
    ],
)
def test_targeted_corruption_audit(
    tmp_path,
    offset,
    replacement,
    expected_code,
    structural_error,
):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("first.bin", b"A" * 65)
    fs.create_file("other.bin", b"B" * 64)

    original = path.read_bytes()

    assert check_image(original).is_clean

    modified = bytearray(original)

    modified[
        offset:offset + len(replacement)
    ] = replacement

    corrupted = bytes(modified)

    path.write_bytes(corrupted)

    report = check_filesystem(path)

    assert not report.is_clean
    assert report.status == "CORRUPTED"

    assert report.error_codes == (
        expected_code,
    )

    assert check_image(corrupted) == report

    if structural_error:
        with pytest.raises(ValueError):
            FileSystem.open(path)

    else:
        # Padding and residual free-block data are
        # diagnostic errors, not structural errors.
        reopened = FileSystem.open(path)

        assert reopened.read_file("first.bin") == (
            b"A" * 65
        )

        assert reopened.read_file("other.bin") == (
            b"B" * 64
        )

    assert path.read_bytes() == corrupted

    # Restore the test image explicitly.
    path.write_bytes(original)

    assert check_filesystem(path).is_clean


# ==================================================
# EXHAUSTIVE FILE SIZE AUDIT
# ==================================================

def test_every_supported_file_size(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    model = ReferenceFileSystem()

    fs.create_file("size.bin")
    model.create("size.bin", b"")

    # Test every supported size, from 0 to 512 bytes.
    for size in range(513):
        content = bytes(
            (index * 17 + size) % 256
            for index in range(size)
        )

        fs.write_file("size.bin", content)
        model.write("size.bin", content)

        assert fs.read_file("size.bin") == content

        assert fs.path.read_bytes() == (
            reference_image(model)
        )

        assert check_filesystem(fs.path).is_clean

    fs.write_file("size.bin", b"")
    model.write("size.bin", b"")

    assert_matches_reference(fs, model)


# ==================================================
# RESOURCE EXHAUSTION AND RECOVERY
# ==================================================

def test_full_capacity_recovery_audit(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    model = ReferenceFileSystem()

    for number in range(16):
        name = f"file{number:02d}.bin"
        content = bytes([number + 1]) * 512

        fs.create_file(name, content)
        model.create(name, content)

    assert_matches_reference(fs, model)

    assert fs.get_statistics().data_area_full
    assert fs.get_statistics().inode_table_full

    before = fs.path.read_bytes()

    with pytest.raises(ValueError):
        fs.create_file("extra.bin", b"A")

    assert fs.path.read_bytes() == before

    for number in (0, 3, 7, 15):
        name = f"file{number:02d}.bin"

        fs.delete_file(name)
        model.delete(name)

    assert_matches_reference(fs, model)

    for number in range(4):
        name = f"replacement{number}.bin"
        content = bytes([200 + number]) * 512

        fs.create_file(name, content)
        model.create(name, content)

    assert_matches_reference(fs, model)

    assert fs.get_statistics().data_area_full

    for name in list(model.files):
        fs.delete_file(name)
        model.delete(name)

    assert_matches_reference(fs, model)

    assert fs.file_count == 0

    assert fs.path.read_bytes()[64:] == bytes(10256)


# ==================================================
# UTF-8 AND BINARY CONTENT
# ==================================================

def test_utf8_and_binary_boundaries(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")
    model = ReferenceFileSystem()

    cases = [
        ("é" * 24, bytes(range(256)) * 2),
        ("a" * 48, b"\x00\x00\xff\x00"),
        ("ملف.txt", b"\xff\x80\x00"),
        ("résumé final.txt", b""),
        (".hidden", b"\x00" * 64),
    ]

    for name, content in cases:
        fs.create_file(name, content)
        model.create(name, content)

    assert_matches_reference(fs, model)

    before = fs.path.read_bytes()

    for name in (
        "é" * 25,
        "a" * 49,
        "../invalid.txt",
        "bad\x00name",
    ):
        with pytest.raises(ValueError):
            fs.create_file(name, b"Invalid")

        assert fs.path.read_bytes() == before

    reopened = FileSystem.open(fs.path)

    assert_matches_reference(reopened, model)


# ==================================================
# INDEPENDENT DISK IMAGES
# ==================================================

def test_independent_disk_isolation(tmp_path):
    first = FileSystem.create(
        tmp_path / "first.disk"
    )

    second = FileSystem.create(
        tmp_path / "second.disk"
    )

    first_model = ReferenceFileSystem()
    second_model = ReferenceFileSystem()

    first.create_file("shared.txt", b"A" * 150)
    first_model.create("shared.txt", b"A" * 150)

    second.create_file("shared.txt", b"B" * 90)
    second_model.create("shared.txt", b"B" * 90)

    second_before = second.path.read_bytes()

    first.write_file("shared.txt", b"C" * 512)
    first_model.write("shared.txt", b"C" * 512)

    assert second.path.read_bytes() == second_before

    assert_matches_reference(first, first_model)
    assert_matches_reference(second, second_model)

    first.delete_file("shared.txt")
    first_model.delete("shared.txt")

    assert_matches_reference(first, first_model)
    assert_matches_reference(second, second_model)


# ==================================================
# FORMAT AUDIT
# ==================================================

def run_scripted_menu(path, answers):
    responses = iter(answers)
    output = []

    def fake_input(prompt):
        try:
            return next(responses)

        except StopIteration:
            pytest.fail("Unexpected input request.")

    run_filesystem_menu(
        disk_path=path,
        input_fn=fake_input,
        output_fn=output.append,
    )

    return "\n".join(output)


def test_format_matches_reference_image(tmp_path):
    fs = FileSystem.create(tmp_path / "esinos.disk")

    fs.create_file("first.bin", b"A" * 150)
    fs.create_file("second.bin", b"B" * 512)
    fs.create_file("empty.txt")

    before = fs.path.read_bytes()

    result = run_scripted_menu(
        fs.path,
        ["11", "format", "0"],
    )

    assert "Formatting cancelled." in result

    assert fs.path.read_bytes() == before

    result = run_scripted_menu(
        fs.path,
        ["11", "FORMAT", "10", "0"],
    )

    assert "Virtual disk formatted successfully." in result
    assert "Status: CLEAN" in result

    assert_matches_reference(
        fs,
        ReferenceFileSystem(),
    )


def test_format_failure_preserves_disk(
    tmp_path,
    monkeypatch,
):
    fs = FileSystem.create(tmp_path / "esinos.disk")
    model = ReferenceFileSystem()

    fs.create_file("notes.txt", b"Preserved content")
    model.create("notes.txt", b"Preserved content")

    before = fs.path.read_bytes()

    def failed_replace(*args, **kwargs):
        raise OSError("Injected format failure.")

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "replace",
            failed_replace,
        )

        result = run_scripted_menu(
            fs.path,
            ["11", "FORMAT", "10", "0"],
        )

    assert "Error: Injected format failure." in result

    assert "Virtual disk formatted successfully." not in result

    assert "Status: CLEAN" in result

    assert fs.path.read_bytes() == before

    assert list(
        tmp_path.glob(".esinos.disk.*.tmp")
    ) == []

    assert_matches_reference(fs, model)

    result = run_scripted_menu(
        fs.path,
        ["11", "FORMAT", "0"],
    )

    assert "Virtual disk formatted successfully." in result

    assert_matches_reference(
        fs,
        ReferenceFileSystem(),
    )
