
import os
import stat

from pathlib import Path


DEFAULT_DISK_SIZE = 10320


class VirtualDisk:
    """Fixed-size binary virtual disk image."""

    def __init__(
        self,
        path: str | Path,
        size: int = DEFAULT_DISK_SIZE,
    ) -> None:

        self._validate_size(size)

        self._path = Path(path).absolute()
        self._size = size

        self._validate_image()

    # ==========================================
    # VALIDATION
    # ==========================================

    @staticmethod
    def _validate_size(size: int) -> None:

        if type(size) is not int:

            raise TypeError(
                "Disk size must be an integer."
            )

        if size <= 0:

            raise ValueError(
                "Disk size must be positive."
            )

    def _validate_image(self) -> None:

        info = self._path.stat()

        if not stat.S_ISREG(info.st_mode):

            raise ValueError(
                "Disk image must be a regular file."
            )

        if info.st_size != self._size:

            raise ValueError(
                f"Invalid disk image size: "
                f"expected {self._size} bytes, "
                f"got {info.st_size} bytes."
            )

    def _validate_range(
        self,
        offset: int,
        length: int,
    ) -> None:

        if type(offset) is not int:

            raise TypeError(
                "Offset must be an integer."
            )

        if type(length) is not int:

            raise TypeError(
                "Length must be an integer."
            )

        if offset < 0:

            raise ValueError(
                "Offset cannot be negative."
            )

        if length < 0:

            raise ValueError(
                "Length cannot be negative."
            )

        if offset + length > self._size:

            raise ValueError(
                "Access exceeds disk boundaries."
            )

    def _validate_handle(self, handle) -> None:

        info = os.fstat(handle.fileno())

        if not stat.S_ISREG(info.st_mode):

            raise ValueError(
                "Disk image must be a regular file."
            )

        if info.st_size != self._size:

            raise ValueError(
                "Disk image size has changed."
            )

    # ==========================================
    # DISK CREATION
    # ==========================================

    @classmethod
    def create(
        cls,
        path: str | Path,
        size: int = DEFAULT_DISK_SIZE,
    ) -> "VirtualDisk":
        """Create a new zero-initialized disk image."""

        cls._validate_size(size)

        disk_path = Path(path).absolute()

        # Exclusive creation prevents overwriting
        # an existing disk image.
        with disk_path.open("xb") as handle:

            handle.truncate(size)

        return cls(
            disk_path,
            size,
        )

    # ==========================================
    # OPEN EXISTING DISK
    # ==========================================

    @classmethod
    def open(
        cls,
        path: str | Path,
        expected_size: int = DEFAULT_DISK_SIZE,
    ) -> "VirtualDisk":
        """Open and validate an existing disk image."""

        return cls(
            path,
            expected_size,
        )

    # ==========================================
    # PROPERTIES
    # ==========================================

    @property
    def path(self) -> Path:

        return self._path

    @property
    def size(self) -> int:

        return self._size

    # ==========================================
    # READ OPERATIONS
    # ==========================================

    def read(
        self,
        offset: int,
        length: int,
    ) -> bytes:
        """Read bytes from a specific disk offset."""

        self._validate_range(
            offset,
            length,
        )

        self._validate_image()

        with self._path.open("rb") as handle:

            self._validate_handle(handle)

            handle.seek(offset)

            data = handle.read(length)

            if len(data) != length:

                raise IOError(
                    "Incomplete disk read."
                )

            return data

    # ==========================================
    # WRITE OPERATIONS
    # ==========================================

    def write(
        self,
        offset: int,
        data: bytes,
    ) -> None:
        """Write binary data at a specific offset."""

        if not isinstance(data, bytes):

            raise TypeError(
                "Disk data must be bytes."
            )

        self._validate_range(
            offset,
            len(data),
        )

        self._validate_image()

        with self._path.open("r+b") as handle:

            self._validate_handle(handle)

            handle.seek(offset)

            written = handle.write(data)

            if written != len(data):

                raise IOError(
                    "Incomplete disk write."
                )

            handle.flush()

            os.fsync(handle.fileno())

    # ==========================================
    # REPRESENTATION
    # ==========================================

    def __repr__(self) -> str:

        return (
            f"VirtualDisk("
            f"path={str(self._path)!r}, "
            f"size={self._size}"
            f")"
        )
