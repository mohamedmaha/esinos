
import os
import stat
import tempfile

from contextlib import contextmanager
from pathlib import Path
from collections.abc import Iterator

from esinos.filesystem.storage.superblock import DISK_SIZE


def _validate_image(image: bytes) -> None:
    """Validate the binary image size and type."""

    if not isinstance(image, bytes):
        raise TypeError("Disk image must be bytes.")

    if len(image) != DISK_SIZE:
        raise ValueError(
            f"Disk image must contain exactly {DISK_SIZE} bytes."
        )


@contextmanager
def _staged_image(
    path: Path,
    image: bytes,
) -> Iterator[Path]:
    """Prepare a synchronized temporary disk image."""

    _validate_image(image)

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:

            temporary_path = Path(handle.name)

            written = handle.write(image)

            if written != len(image):
                raise OSError("Incomplete temporary image write.")

            handle.flush()
            os.fsync(handle.fileno())

        # The temporary file is closed before publication.
        yield temporary_path

    finally:
        # Remove temporary files after success or failure.
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def create_image(
    path: str | Path,
    image: bytes,
) -> None:
    """Publish a new complete image without overwriting."""

    destination = Path(path).absolute()

    with _staged_image(destination, image) as temporary:
        # Atomic publication without replacing an existing file.
        os.link(temporary, destination)


def replace_image(
    path: str | Path,
    image: bytes,
) -> None:
    """Atomically replace an existing disk image."""

    _validate_image(image)

    destination = Path(path).absolute()

    info = destination.lstat()

    # Reject symbolic links and non-regular files.
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Disk image must be a regular file.")

    if info.st_size != DISK_SIZE:
        raise ValueError("Existing disk image has an invalid size.")

    with _staged_image(destination, image) as temporary:
        os.replace(temporary, destination)
