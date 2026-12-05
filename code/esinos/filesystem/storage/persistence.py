
"""Atomic disk image persistence for the ESINOS file system.

This module publishes complete binary disk images using synchronized
temporary files and atomic file system operations.

Two publication strategies are supported:

    create_image():
        Create a new disk image without overwriting an existing file.

    replace_image():
        Atomically replace an existing, validated disk image.

Preparing the complete image before publication prevents readers
from observing partially written images through the destination path.

This mechanism does not provide concurrent transaction isolation
or complete power-loss recovery guarantees.
"""

# ============================================================
# IMPORTS
# ============================================================

import os
import stat
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from esinos.filesystem.storage.superblock import DISK_SIZE


# ============================================================
# 1. DISK IMAGE VALIDATION
# ============================================================


def _validate_image(image: bytes) -> None:
    """Validate the type and size of a complete disk image.

    Only immutable binary images matching the fixed ESINOS disk
    capacity can be published.

    This function validates the binary container, not the internal
    consistency of its file system metadata.

    Raises:
        TypeError: If the image is not a bytes object.
        ValueError: If the image has an incorrect size.
    """
    if not isinstance(image, bytes):
        raise TypeError("Disk image must be bytes.")

    if len(image) != DISK_SIZE:
        raise ValueError(
            f"Disk image must contain exactly {DISK_SIZE} bytes."
        )


# ============================================================
# 2. TEMPORARY IMAGE STAGING
# ============================================================


@contextmanager
def _staged_image(path: Path, image: bytes) -> Iterator[Path]:
    """Prepare and synchronize a temporary disk image.

    The temporary file is created in the destination directory
    so that publication remains on the same file system.

    The context manager handles the complete staging lifecycle:

        1. Validate the binary image.
        2. Create a temporary file.
        3. Write the complete image.
        4. Flush and synchronize the file.
        5. Close the file before publication.
        6. Remove any remaining temporary file.

    Args:
        path: Final destination of the disk image.
        image: Complete binary contents to publish.

    Yields:
        Path to the synchronized and closed temporary file.
    """
    _validate_image(image)

    temporary_path: Path | None = None

    try:
        # Create the temporary file beside the destination.
        # Keeping both paths on the same file system is necessary
        # for hard-link creation and atomic replacement.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)

            # Write the complete binary image before publication.
            written = handle.write(image)

            if written != len(image):
                raise OSError("Incomplete temporary image write.")

            # Flush Python's buffered data to the operating system.
            handle.flush()

            # Request synchronization of the temporary file with
            # the underlying persistent storage.
            os.fsync(handle.fileno())

        # The file is closed before control is transferred to
        # create_image() or replace_image().
        yield temporary_path

    finally:
        # Attempt cleanup after both successful and failed operations.
        #
        # After os.link(), the temporary pathname still exists.
        # After os.replace(), it normally no longer exists.
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


# ============================================================
# 3. ATOMIC IMAGE CREATION
# ============================================================


def create_image(path: str | Path, image: bytes) -> None:
    """Publish a new disk image without overwriting existing files.

    The complete image is staged before its destination pathname
    is created.

    Args:
        path: Destination of the new disk image.
        image: Complete binary disk contents.

    Raises:
        FileExistsError: If the destination already exists.
        TypeError: If the image has an invalid type.
        ValueError: If the image has an invalid size.
        OSError: If staging or publication fails.
    """
    destination = Path(path).absolute()

    with _staged_image(destination, image) as temporary:
        # Create a hard link to the fully prepared temporary file.
        #
        # Unlike os.replace(), os.link() does not overwrite an
        # existing destination. It provides exclusive publication.
        os.link(temporary, destination)

        # The context manager removes the temporary pathname.
        # The destination remains linked to the published file.


# ============================================================
# 4. ATOMIC IMAGE REPLACEMENT
# ============================================================


def replace_image(path: str | Path, image: bytes) -> None:
    """Atomically replace an existing ESINOS disk image.

    The destination must be a regular file with the expected
    disk image size. Symbolic links are rejected.

    The complete replacement image is prepared and synchronized
    before the original destination is replaced.

    Args:
        path: Path to the existing disk image.
        image: Complete replacement binary image.

    Raises:
        FileNotFoundError: If the destination does not exist.
        TypeError: If the replacement image has an invalid type.
        ValueError: If the image or destination is invalid.
        OSError: If staging or replacement fails.
    """
    # Validate the replacement before accessing the destination.
    _validate_image(image)

    destination = Path(path).absolute()

    # Unlike stat(), lstat() inspects a symbolic link itself
    # instead of following it to its target.
    info = destination.lstat()

    # Reject symbolic links, directories, and special files.
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Disk image must be a regular file.")

    # Prevent replacement of incorrectly sized disk images.
    if info.st_size != DISK_SIZE:
        raise ValueError("Existing disk image has an invalid size.")

    with _staged_image(destination, image) as temporary:
        # Atomically replace the destination with the fully
        # written and synchronized temporary image.
        os.replace(temporary, destination)
