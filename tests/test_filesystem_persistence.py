
from pathlib import Path

import pytest

from esinos.filesystem.storage import persistence
from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.storage.superblock import Superblock
from esinos.filesystem.storage.superblock import DISK_SIZE


# ==============================================
# TEST HELPERS
# ==============================================

def assert_no_temporary_files(path):
    pattern = f".{path.name}.*.tmp"

    assert list(path.parent.glob(pattern)) == []


def simulate_failure(*args, **kwargs):
    raise OSError("Simulated persistence failure.")


# ==============================================
# ATOMIC INITIALIZATION
# ==============================================

def test_atomic_initialization(tmp_path, monkeypatch):
    path = tmp_path / "esinos.disk"

    real_link = persistence.os.link

    observations = []

    def observe_link(source, destination):
        source = Path(source)
        destination = Path(destination)

        assert source.parent == destination.parent
        assert not destination.exists()

        # The temporary image must already be valid.
        staged = FileSystem.open(source)

        assert staged.file_count == 0
        assert staged.superblock == Superblock()
        assert source.stat().st_size == DISK_SIZE

        observations.append(True)

        return real_link(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(persistence.os, "link", observe_link)

        fs = FileSystem.create(path)

    assert observations == [True]
    assert fs.file_count == 0
    assert fs.path == path

    assert_no_temporary_files(path)


def test_existing_image_is_never_overwritten(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Original content")

    before = path.read_bytes()

    with pytest.raises(FileExistsError):
        FileSystem.create(path)

    assert path.read_bytes() == before

    assert fs.read_file("notes.txt") == b"Original content"

    assert_no_temporary_files(path)


def test_initial_publication_failure(tmp_path, monkeypatch):
    path = tmp_path / "esinos.disk"

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "link",
            simulate_failure,
        )

        with pytest.raises(OSError, match="Simulated"):
            FileSystem.create(path)

    assert not path.exists()

    assert_no_temporary_files(path)

    # Creation can be retried after the failure.
    fs = FileSystem.create(path)

    assert fs.file_count == 0


def test_initial_sync_failure(tmp_path, monkeypatch):
    path = tmp_path / "esinos.disk"

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "fsync",
            simulate_failure,
        )

        with pytest.raises(OSError, match="Simulated"):
            FileSystem.create(path)

    assert not path.exists()

    assert_no_temporary_files(path)


# ==============================================
# ATOMIC IMAGE REPLACEMENT
# ==============================================

def test_atomic_replacement_uses_complete_image(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    real_replace = persistence.os.replace

    observations = []

    def observe_replace(source, destination):
        source = Path(source)
        destination = Path(destination)

        assert source.parent == destination.parent

        # Original image remains unchanged before commit.
        assert destination.read_bytes() == before

        original = FileSystem.open(destination)

        assert original.read_file("notes.txt") == b"Original"

        # New image must already contain all changes.
        staged = FileSystem.open(source)

        assert staged.read_file("notes.txt") == b"A" * 150

        assert staged.get_statistics().used_blocks == 3

        assert source.stat().st_size == DISK_SIZE

        observations.append(True)

        return real_replace(source, destination)

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "replace",
            observe_replace,
        )

        fs.write_file("notes.txt", b"A" * 150)

    assert observations == [True]

    assert fs.read_file("notes.txt") == b"A" * 150

    assert FileSystem.open(path).read_file(
        "notes.txt"
    ) == b"A" * 150

    assert_no_temporary_files(path)


# ==============================================
# CRUD FAILURE INJECTION
# ==============================================

@pytest.mark.parametrize(
    "operation",
    ["create", "write", "delete"],
)
def test_failed_replacement_preserves_original(
    tmp_path,
    monkeypatch,
    operation,
):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("notes.txt", b"A" * 150)
    fs.create_file("other.txt", b"Preserved")

    before = path.read_bytes()

    original_stats = fs.get_statistics()

    def perform_operation():
        if operation == "create":
            return fs.create_file("new.txt", b"New content")

        if operation == "write":
            return fs.write_file("notes.txt", b"B" * 250)

        return fs.delete_file("notes.txt")

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "replace",
            simulate_failure,
        )

        with pytest.raises(OSError, match="Simulated"):
            perform_operation()

        # All original bytes must remain unchanged.
        assert path.read_bytes() == before

        assert fs.get_statistics() == original_stats

        assert fs.read_file("notes.txt") == b"A" * 150

        assert fs.read_file("other.txt") == b"Preserved"

        assert not fs.exists("new.txt")

        reopened = FileSystem.open(path)

        assert reopened.get_statistics() == original_stats

        assert reopened.read_file("notes.txt") == b"A" * 150

        assert_no_temporary_files(path)

    # Retry after restoring normal persistence.
    perform_operation()

    if operation == "create":
        assert fs.read_file("new.txt") == b"New content"

    elif operation == "write":
        assert fs.read_file("notes.txt") == b"B" * 250

    else:
        assert not fs.exists("notes.txt")

    assert fs.read_file("other.txt") == b"Preserved"

    assert_no_temporary_files(path)


# ==============================================
# TEMPORARY IMAGE SYNC FAILURE
# ==============================================

def test_sync_failure_preserves_original(
    tmp_path,
    monkeypatch,
):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    def unexpected_replace(*args, **kwargs):
        pytest.fail("Replacement must not occur after sync failure.")

    with monkeypatch.context() as patch:
        patch.setattr(
            persistence.os,
            "fsync",
            simulate_failure,
        )

        patch.setattr(
            persistence.os,
            "replace",
            unexpected_replace,
        )

        with pytest.raises(OSError, match="Simulated"):
            fs.write_file("notes.txt", b"Replacement")

    assert path.read_bytes() == before

    assert fs.read_file("notes.txt") == b"Original"

    assert_no_temporary_files(path)

    fs.write_file("notes.txt", b"Replacement")

    assert fs.read_file("notes.txt") == b"Replacement"


# ==============================================
# FILE DESCRIPTOR SEMANTICS
# ==============================================

def test_old_descriptor_preserves_old_image(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    fs.create_file("notes.txt", b"Original")

    before = path.read_bytes()

    # Keep an open descriptor to the original host file.
    with path.open("rb") as old_handle:
        fs.write_file("notes.txt", b"Replacement")

        after = path.read_bytes()

        assert after != before

        # POSIX replacement does not change the file
        # referenced by an already open descriptor.
        old_handle.seek(0)

        assert old_handle.read() == before

        assert fs.read_file("notes.txt") == b"Replacement"

    assert FileSystem.open(path).read_file(
        "notes.txt"
    ) == b"Replacement"

    assert_no_temporary_files(path)


# ==============================================
# INVALID PERSISTENCE REQUESTS
# ==============================================

def test_invalid_images_and_destinations(tmp_path):
    path = tmp_path / "esinos.disk"

    fs = FileSystem.create(path)

    before = path.read_bytes()

    for image in (
        None,
        "image",
        bytearray(DISK_SIZE),
    ):
        with pytest.raises(TypeError):
            persistence.replace_image(path, image)

        assert path.read_bytes() == before

    for size in (0, 64, DISK_SIZE - 1, DISK_SIZE + 1):
        with pytest.raises(ValueError):
            persistence.replace_image(path, bytes(size))

        assert path.read_bytes() == before

    missing = tmp_path / "missing.disk"

    with pytest.raises(FileNotFoundError):
        persistence.replace_image(missing, before)

    assert not missing.exists()

    invalid = tmp_path / "small.disk"
    invalid.write_bytes(b"Invalid image")

    with pytest.raises(ValueError):
        persistence.replace_image(invalid, before)

    assert invalid.read_bytes() == b"Invalid image"

    assert fs.file_count == 0

    assert_no_temporary_files(path)
    assert_no_temporary_files(invalid)


# ==============================================
# SYMBOLIC LINK PROTECTION
# ==============================================

def test_symbolic_link_replacement_is_rejected(tmp_path):
    path = tmp_path / "original.disk"

    fs = FileSystem.create(path)
    fs.create_file("notes.txt", b"Original")

    alias = tmp_path / "alias.disk"
    alias.symlink_to(path)

    before = path.read_bytes()

    linked_fs = FileSystem.open(alias)

    assert linked_fs.read_file("notes.txt") == b"Original"

    with pytest.raises(ValueError, match="regular file"):
        linked_fs.write_file(
            "notes.txt",
            b"Replacement",
        )

    assert alias.is_symlink()

    assert path.read_bytes() == before

    assert fs.read_file("notes.txt") == b"Original"

    assert_no_temporary_files(alias)
