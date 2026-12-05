
"""Root directory management for the ESINOS file system.

This module manages filename validation, directory entries, inode
associations, binary serialization, and directory persistence.

ESINOS uses a flat directory structure without subdirectories.
Each existing file has exactly one directory entry associated
with its inode number.
"""

# ============================================================
# IMPORTS
# ============================================================

import struct
from dataclasses import dataclass

from esinos.filesystem.storage.disk import VirtualDisk
from esinos.filesystem.storage.superblock import (
    DIRECTORY_ENTRY_SIZE,
    DIRECTORY_OFFSET,
    DIRECTORY_SIZE,
    INODE_COUNT,
    MAX_FILENAME_BYTES,
    Superblock,
)


# ============================================================
# BINARY FORMAT CONSTANTS
# ============================================================

# Directory entry binary layout (64 bytes, little-endian):
#
# Field             Size        Description
# ------------------------------------------------------------
# Status            4 bytes     1 = active entry
# Inode number      4 bytes     Associated inode index
# Filename length   4 bytes     Actual UTF-8 byte length
# Filename         48 bytes     UTF-8 name with zero padding
# Reserved          4 bytes     Reserved for future extensions
# ------------------------------------------------------------
# Total            64 bytes
#
# An unused directory slot contains only zero bytes.

DIRECTORY_ENTRY_STRUCT = struct.Struct("<III48s4s")

RESERVED_SIZE = 4


# ============================================================
# INPUT VALIDATION
# ============================================================


def validate_filename(name: str) -> bytes:
    """Validate and encode a filename using UTF-8.

    ESINOS supports a flat directory structure. Filenames must
    not contain directory separators, ASCII control characters,
    or leading and trailing whitespace.

    Args:
        name: Filename to validate.

    Returns:
        UTF-8 encoded filename.

    Raises:
        TypeError: If the filename is not a string.
        ValueError: If the filename violates directory constraints.
    """
    if not isinstance(name, str):
        raise TypeError("Filename must be a string.")

    # Reject empty names, surrounding whitespace, and special
    # directory references.
    if not name or name != name.strip() or name in (".", ".."):
        raise ValueError("Invalid filename.")

    # ESINOS does not support nested directories.
    if "/" in name or "\\" in name:
        raise ValueError("Directory separators are not allowed.")

    # Reject ASCII control characters, including NULL and DEL.
    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise ValueError("Control characters are not allowed.")

    # Convert the filename to its binary UTF-8 representation.
    try:
        encoded = name.encode("utf-8")

    except UnicodeEncodeError as error:
        raise ValueError("Invalid UTF-8 filename.") from error

    # The binary format limits the encoded byte length,
    # not the number of Unicode characters.
    if len(encoded) > MAX_FILENAME_BYTES:
        raise ValueError(
            f"Filename exceeds {MAX_FILENAME_BYTES} UTF-8 bytes."
        )

    return encoded


def validate_inode_number(inode_number: int) -> None:
    """Ensure that an inode number identifies a valid table slot.

    Boolean values are rejected because an inode number must
    be an actual integer rather than a logical value.
    """
    if type(inode_number) is not int:
        raise TypeError("Inode number must be an integer.")

    if not 0 <= inode_number < INODE_COUNT:
        raise ValueError("Inode number is outside table boundaries.")


# ============================================================
# DIRECTORY ENTRY MODEL
# ============================================================


@dataclass(frozen=True, slots=True)
class DirectoryEntry:
    """Represent an immutable association between a file and an inode.

    Attributes:
        name: Valid UTF-8 filename.
        inode_number: Index of the associated inode.
    """

    name: str
    inode_number: int

    def __post_init__(self) -> None:
        """Validate directory entry fields during initialization."""
        validate_filename(self.name)
        validate_inode_number(self.inode_number)

    # ========================================================
    # 1. BINARY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Serialize an active directory entry into a binary record."""

        encoded = validate_filename(self.name)

        # Preserve the actual filename length separately from its
        # fixed-size, zero-padded storage field.
        return DIRECTORY_ENTRY_STRUCT.pack(
            1,
            self.inode_number,
            len(encoded),
            encoded.ljust(MAX_FILENAME_BYTES, b"\x00"),
            bytes(RESERVED_SIZE),
        )

    # ========================================================
    # 2. BINARY DESERIALIZATION
    # ========================================================

    @classmethod
    def from_bytes(cls, data: bytes) -> "DirectoryEntry | None":
        """Restore a directory entry from its binary representation.

        An entirely zero-filled record represents an unused slot.

        Returns:
            A validated DirectoryEntry, or None for an empty slot.
        """
        if not isinstance(data, bytes):
            raise TypeError("Directory entry data must be bytes.")

        if len(data) != DIRECTORY_ENTRY_SIZE:
            raise ValueError("Invalid directory entry size.")

        # Empty directory records are represented by zero bytes.
        if data == bytes(DIRECTORY_ENTRY_SIZE):
            return None

        # Extract the fields according to the fixed binary layout.
        status, inode_number, length, raw_name, reserved = (
            DIRECTORY_ENTRY_STRUCT.unpack(data)
        )

        # Every non-empty record must represent an active entry.
        if status != 1:
            raise ValueError("Invalid directory entry status.")

        if not 1 <= length <= MAX_FILENAME_BYTES:
            raise ValueError("Invalid filename length.")

        # Reserved fields must remain zero in the current format.
        if reserved != bytes(RESERVED_SIZE):
            raise ValueError("Invalid reserved directory bytes.")

        # Bytes beyond the actual filename must contain only zeros.
        if raw_name[length:] != bytes(MAX_FILENAME_BYTES - length):
            raise ValueError("Invalid filename padding.")

        # Decode only the meaningful filename bytes.
        try:
            name = raw_name[:length].decode("utf-8")

        except UnicodeDecodeError as error:
            raise ValueError("Invalid UTF-8 filename.") from error

        # The constructor also validates the decoded filename
        # and associated inode number.
        return cls(name, inode_number)


# ============================================================
# ROOT DIRECTORY MANAGER
# ============================================================


class RootDirectory:
    """Manage the fixed-size root directory of ESINOS.

    Directory slots are indexed directly by inode number.

    An occupied slot contains a DirectoryEntry.
    An available slot contains None.

    Filenames are unique and case-sensitive.
    """

    def __init__(self) -> None:
        """Initialize an empty root directory."""

        # Directory slot i corresponds directly to inode i.
        self._entries: list[DirectoryEntry | None] = (
            [None] * INODE_COUNT
        )

    # ========================================================
    # 1. DIRECTORY PROPERTIES
    # ========================================================

    @property
    def capacity(self) -> int:
        """Return the maximum number of directory entries."""
        return INODE_COUNT

    @property
    def entries(self) -> tuple[DirectoryEntry, ...]:
        """Return active entries in inode-number order."""
        return tuple(
            entry for entry in self._entries
            if entry is not None
        )

    @property
    def filenames(self) -> tuple[str, ...]:
        """Return the names of all existing files."""
        return tuple(entry.name for entry in self.entries)

    @property
    def file_count(self) -> int:
        """Return the number of occupied directory slots."""
        return sum(
            entry is not None for entry in self._entries
        )

    @property
    def free_count(self) -> int:
        """Return the number of available directory slots."""
        return self.capacity - self.file_count

    @property
    def is_full(self) -> bool:
        """Return whether every directory slot is occupied."""
        return self.free_count == 0

    # ========================================================
    # 2. FILE LOOKUP
    # ========================================================

    def _find_entry(self, name: str) -> DirectoryEntry | None:
        """Find an entry using an already validated filename.

        Search the internal slots directly to avoid constructing
        a temporary tuple of active entries.
        """
        for entry in self._entries:
            if entry is not None and entry.name == name:
                return entry

        return None

    def contains(self, name: str) -> bool:
        """Return whether the specified filename exists."""
        validate_filename(name)

        return self._find_entry(name) is not None

    def lookup(self, name: str) -> int:
        """Return the inode number associated with a filename.

        Raises:
            FileNotFoundError: If the filename does not exist.
        """
        validate_filename(name)

        entry = self._find_entry(name)

        if entry is None:
            raise FileNotFoundError(name)

        return entry.inode_number

    def get_entry(self, inode_number: int) -> DirectoryEntry | None:
        """Return the entry stored at the specified inode slot."""
        validate_inode_number(inode_number)

        return self._entries[inode_number]

    # ========================================================
    # 3. DIRECTORY ENTRY CREATION
    # ========================================================

    def add(self, name: str, inode_number: int) -> DirectoryEntry:
        """Associate a unique filename with an available inode slot.

        Both the filename and inode number must be valid before
        the directory can be modified.
        """

        # Construct and validate the entry before changing the state.
        candidate = DirectoryEntry(name, inode_number)

        # A filename can appear only once in the root directory.
        if self._find_entry(name) is not None:
            raise FileExistsError(name)

        if self.is_full:
            raise ValueError("Root directory is full.")

        # Each inode can have only one directory entry.
        if self._entries[inode_number] is not None:
            raise ValueError(
                f"Inode {inode_number} already has a filename."
            )

        # Store the entry directly in its corresponding inode slot.
        self._entries[inode_number] = candidate

        return candidate

    # ========================================================
    # 4. DIRECTORY ENTRY REMOVAL
    # ========================================================

    def remove(self, name: str) -> DirectoryEntry:
        """Remove a filename and return its original directory entry.

        This operation releases only the directory slot.
        Inode and data block release are managed by FileSystem.
        """
        validate_filename(name)

        entry = self._find_entry(name)

        if entry is None:
            raise FileNotFoundError(name)

        # Mark the corresponding directory slot as available.
        self._entries[entry.inode_number] = None

        return entry

    # ========================================================
    # 5. DIRECTORY SERIALIZATION
    # ========================================================

    def to_bytes(self) -> bytes:
        """Serialize the complete fixed-size root directory.

        Active entries are encoded as binary directory records.
        Unused slots are encoded as zero-filled records.
        """
        empty_record = bytes(DIRECTORY_ENTRY_SIZE)

        # Preserve every slot, including empty ones, so that
        # directory positions remain aligned with inode numbers.
        return b"".join(
            entry.to_bytes() if entry is not None else empty_record
            for entry in self._entries
        )

    # ========================================================
    # 6. DIRECTORY DESERIALIZATION
    # ========================================================

    @classmethod
    def from_bytes(cls, data: bytes) -> "RootDirectory":
        """Restore and validate a complete root directory.

        Validation ensures that:
            - The directory has the expected binary size.
            - Every active entry is structurally valid.
            - Each entry matches its corresponding inode slot.
            - No duplicate filename exists.
        """
        if not isinstance(data, bytes):
            raise TypeError("Directory data must be bytes.")

        if len(data) != DIRECTORY_SIZE:
            raise ValueError(
                f"Directory must contain exactly {DIRECTORY_SIZE} bytes."
            )

        directory = cls()
        seen_names: set[str] = set()

        # Decode each fixed-size directory record independently.
        for slot_number in range(INODE_COUNT):
            start = slot_number * DIRECTORY_ENTRY_SIZE
            end = start + DIRECTORY_ENTRY_SIZE

            entry = DirectoryEntry.from_bytes(data[start:end])

            # Unused slots remain initialized to None.
            if entry is None:
                continue

            # An entry must occupy the slot corresponding
            # exactly to its inode number.
            if entry.inode_number != slot_number:
                raise ValueError(
                    "Directory entry does not match its inode slot."
                )

            # Track decoded filenames to detect duplicates
            # without repeatedly scanning the directory.
            if entry.name in seen_names:
                raise ValueError("Duplicate filename in directory.")

            seen_names.add(entry.name)

            # The entry has already been constructed and validated.
            # Restore it directly instead of constructing it again.
            directory._entries[slot_number] = entry

        return directory

    # ========================================================
    # 7. VIRTUAL DISK INTEGRATION
    # ========================================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Write the complete root directory to its disk region."""

        # Validate the superblock before accessing the disk layout.
        Superblock.read_from(disk)

        disk.write(DIRECTORY_OFFSET, self.to_bytes())

    @classmethod
    def read_from(cls, disk: VirtualDisk) -> "RootDirectory":
        """Read and validate the root directory from a virtual disk."""

        # Ensure that the disk uses the expected ESINOS format.
        Superblock.read_from(disk)

        data = disk.read(DIRECTORY_OFFSET, DIRECTORY_SIZE)

        return cls.from_bytes(data)
