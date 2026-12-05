
"""Low-level virtual disk storage for the ESINOS file system.

This module represents a virtual disk as a fixed-size binary file
stored on the host file system.

It provides byte-level read and write operations while enforcing
disk boundaries, image integrity, and binary data requirements.

Higher-level structures, such as the superblock, bitmap, inode table,
and root directory, use this storage layer to access the disk.
"""

# ============================================================
# IMPORTS
# ============================================================

import os
import stat
from pathlib import Path
from typing import BinaryIO


# ============================================================
# DISK CONFIGURATION
# ============================================================

# Default ESINOS disk image capacity, expressed in bytes.
# Kept independent of the superblock module to avoid introducing
# a dependency from the low-level storage layer to metadata.
DEFAULT_DISK_SIZE = 10320


# ============================================================
# VIRTUAL DISK MANAGER
# ============================================================


class VirtualDisk:
    """Represent a fixed-size binary virtual disk image.

    The virtual disk provides low-level storage operations without
    interpreting the contents of the binary image.

    Responsibilities:
        - Create zero-initialized disk images.
        - Open and validate existing disk images.
        - Enforce disk access boundaries.
        - Read and write binary data at specific byte offsets.
        - Flush written data to the host storage system.
    """

    def __init__(
        self,
        path: str | Path,
        size: int = DEFAULT_DISK_SIZE,
    ) -> None:
        """Initialize a virtual disk using an existing binary file.

        Args:
            path: Location of the disk image on the host system.
            size: Expected disk image size in bytes.
        """
        self._validate_size(size)

        # Store an absolute path so subsequent operations are not
        # affected by changes to the working directory.
        self._path = Path(path).absolute()
        self._size = size

        # Reject missing, invalid, or incorrectly sized disk images.
        self._validate_image()

    # ========================================================
    # 1. DISK VALIDATION
    # ========================================================

    @staticmethod
    def _validate_size(size: int) -> None:
        """Ensure that the requested disk capacity is valid."""

        # Reject non-integer values, including boolean values.
        if type(size) is not int:
            raise TypeError("Disk size must be an integer.")

        if size <= 0:
            raise ValueError("Disk size must be positive.")

    def _validate_image(self) -> None:
        """Verify the disk image type and expected binary size."""
        info = self._path.stat()

        # A virtual disk must be backed by a regular file,
        # not a directory or a special device.
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Disk image must be a regular file.")

        # External modifications must not change the fixed capacity.
        if info.st_size != self._size:
            raise ValueError(
                f"Invalid disk image size: "
                f"expected {self._size} bytes, "
                f"got {info.st_size} bytes."
            )

    def _validate_range(self, offset: int, length: int) -> None:
        """Validate a byte range before accessing the disk.

        The requested interval is represented as:

            [offset, offset + length)

        Zero-length operations are permitted, including at the
        end of the disk image.
        """
        if type(offset) is not int:
            raise TypeError("Offset must be an integer.")

        if type(length) is not int:
            raise TypeError("Length must be an integer.")

        # Negative positions and access lengths are invalid.
        if offset < 0:
            raise ValueError("Offset cannot be negative.")

        if length < 0:
            raise ValueError("Length cannot be negative.")

        # Prevent operations from extending beyond disk capacity.
        if offset + length > self._size:
            raise ValueError("Access exceeds disk boundaries.")

    def _validate_handle(self, handle: BinaryIO) -> None:
        """Validate the actual file opened for binary access.

        The disk image may have changed between path validation
        and the opening of the file. Inspecting the open descriptor
        provides an additional defensive check.
        """
        info = os.fstat(handle.fileno())

        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Disk image must be a regular file.")

        if info.st_size != self._size:
            raise ValueError("Disk image size has changed.")

    # ========================================================
    # 2. DISK CREATION AND INITIALIZATION
    # ========================================================

    @classmethod
    def create(
        cls,
        path: str | Path,
        size: int = DEFAULT_DISK_SIZE,
    ) -> "VirtualDisk":
        """Create a new zero-initialized virtual disk image.

        Exclusive creation prevents an existing file from being
        accidentally overwritten.

        Args:
            path: Destination of the new disk image.
            size: Requested disk capacity in bytes.

        Returns:
            A validated VirtualDisk instance.
        """
        cls._validate_size(size)

        disk_path = Path(path).absolute()

        # Binary exclusive mode:
        #   x = create exclusively
        #   b = binary access
        #
        # An existing file causes FileExistsError.
        with disk_path.open("xb") as handle:

            # Extend the new file to the requested logical size.
            # Reading unwritten bytes returns zero values.
            handle.truncate(size)

        return cls(disk_path, size)

    @classmethod
    def open(
        cls,
        path: str | Path,
        expected_size: int = DEFAULT_DISK_SIZE,
    ) -> "VirtualDisk":
        """Open and validate an existing virtual disk image.

        Opening a disk does not create, truncate, or format it.
        """
        return cls(path, expected_size)

    # ========================================================
    # 3. DISK PROPERTIES
    # ========================================================

    @property
    def path(self) -> Path:
        """Return the absolute path of the disk image."""
        return self._path

    @property
    def size(self) -> int:
        """Return the expected disk capacity in bytes."""
        return self._size

    # ========================================================
    # 4. BINARY READ OPERATIONS
    # ========================================================

    def read(self, offset: int, length: int) -> bytes:
        """Read an exact number of bytes from the virtual disk.

        Args:
            offset: Starting byte position in the disk image.
            length: Number of bytes to read.

        Returns:
            Binary data read from the requested disk region.

        Raises:
            TypeError: If the offset or length is not an integer.
            ValueError: If the requested range or disk is invalid.
            OSError: If the disk cannot be read completely.
        """
        # Validate the request before opening the disk image.
        self._validate_range(offset, length)
        self._validate_image()

        # Open the image in read-only binary mode.
        with self._path.open("rb") as handle:
            self._validate_handle(handle)

            # Position the file cursor at the requested byte offset.
            handle.seek(offset)

            data = handle.read(length)

            # Reject incomplete reads instead of returning
            # a partial and potentially inconsistent result.
            if len(data) != length:
                raise IOError("Incomplete disk read.")

            return data

    # ========================================================
    # 5. BINARY WRITE OPERATIONS
    # ========================================================

    def write(self, offset: int, data: bytes) -> None:
        """Write binary data at a specific position on the disk.

        The operation overwrites only the requested byte range.
        It must not extend the fixed-size disk image.

        Args:
            offset: Starting byte position for the write.
            data: Binary contents to write.

        Raises:
            TypeError: If the supplied data or offset is invalid.
            ValueError: If the write exceeds disk boundaries.
            OSError: If the data cannot be written completely.

        This is an in-place storage operation, not an atomic
        replacement of the complete disk image.
        """
        if not isinstance(data, bytes):
            raise TypeError("Disk data must be bytes.")

        # Ensure the write fits entirely inside the disk image.
        self._validate_range(offset, len(data))
        self._validate_image()

        # Open the existing image for binary reading and writing
        # without truncating its contents.
        with self._path.open("r+b") as handle:
            self._validate_handle(handle)

            # Move the cursor to the destination byte offset.
            handle.seek(offset)

            written = handle.write(data)

            # Detect incomplete writes.
            if written != len(data):
                raise IOError("Incomplete disk write.")

            # Transfer Python's buffered data to the operating system.
            handle.flush()

            # Request synchronization of the file descriptor with
            # the underlying storage system.
            os.fsync(handle.fileno())

    # ========================================================
    # 6. DEBUG REPRESENTATION
    # ========================================================

    def __repr__(self) -> str:
        """Return a developer-friendly representation of the disk."""
        return f"VirtualDisk(path={str(self._path)!r}, size={self._size})"
