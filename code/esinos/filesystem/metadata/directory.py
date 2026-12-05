
import struct

from dataclasses import dataclass

from esinos.filesystem.storage.disk import VirtualDisk

from esinos.filesystem.storage.superblock import INODE_COUNT
from esinos.filesystem.storage.superblock import MAX_FILENAME_BYTES
from esinos.filesystem.storage.superblock import DIRECTORY_ENTRY_SIZE
from esinos.filesystem.storage.superblock import DIRECTORY_OFFSET
from esinos.filesystem.storage.superblock import DIRECTORY_SIZE
from esinos.filesystem.storage.superblock import Superblock


# ==================================================
# BINARY FORMAT
# ==================================================

DIRECTORY_ENTRY_STRUCT = struct.Struct("<III48s4s")

RESERVED_SIZE = 4


# ==================================================
# VALIDATION
# ==================================================

def validate_filename(name: str) -> bytes:
    """Validate a flat UTF-8 filename."""

    if not isinstance(name, str):
        raise TypeError("Filename must be a string.")

    if not name or name != name.strip():
        raise ValueError("Invalid filename.")

    if name in (".", ".."):
        raise ValueError("Invalid filename.")

    if "/" in name or "\\" in name:
        raise ValueError(
            "Directory separators are not allowed."
        )

    if any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise ValueError(
            "Control characters are not allowed."
        )

    try:
        encoded = name.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("Invalid UTF-8 filename.") from error

    if len(encoded) > MAX_FILENAME_BYTES:
        raise ValueError(
            f"Filename exceeds {MAX_FILENAME_BYTES} UTF-8 bytes."
        )

    return encoded


def validate_inode_number(inode_number: int) -> None:
    if type(inode_number) is not int:
        raise TypeError("Inode number must be an integer.")

    if not 0 <= inode_number < INODE_COUNT:
        raise ValueError(
            "Inode number is outside table boundaries."
        )


# ==================================================
# DIRECTORY ENTRY
# ==================================================

@dataclass(frozen=True, slots=True)
class DirectoryEntry:
    """Immutable mapping between a filename and an inode."""

    name: str
    inode_number: int

    def __post_init__(self) -> None:
        validate_filename(self.name)
        validate_inode_number(self.inode_number)

    def to_bytes(self) -> bytes:
        """Serialize an active directory entry."""

        encoded = validate_filename(self.name)

        return DIRECTORY_ENTRY_STRUCT.pack(
            1,
            self.inode_number,
            len(encoded),
            encoded.ljust(MAX_FILENAME_BYTES, b"\x00"),
            bytes(RESERVED_SIZE),
        )

    @classmethod
    def from_bytes(
        cls,
        data: bytes,
    ) -> "DirectoryEntry | None":
        """Restore an active entry or an unused slot."""

        if not isinstance(data, bytes):
            raise TypeError(
                "Directory entry data must be bytes."
            )

        if len(data) != DIRECTORY_ENTRY_SIZE:
            raise ValueError(
                "Invalid directory entry size."
            )

        if data == bytes(DIRECTORY_ENTRY_SIZE):
            return None

        status, number, length, raw_name, reserved = (
            DIRECTORY_ENTRY_STRUCT.unpack(data)
        )

        if status != 1:
            raise ValueError(
                "Invalid directory entry status."
            )

        if not 1 <= length <= MAX_FILENAME_BYTES:
            raise ValueError(
                "Invalid filename length."
            )

        if reserved != bytes(RESERVED_SIZE):
            raise ValueError(
                "Invalid reserved directory bytes."
            )

        if raw_name[length:] != bytes(MAX_FILENAME_BYTES - length):
            raise ValueError(
                "Invalid filename padding."
            )

        try:
            name = raw_name[:length].decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError(
                "Invalid UTF-8 filename."
            ) from error

        return cls(name, number)


# ==================================================
# ROOT DIRECTORY
# ==================================================

class RootDirectory:
    """Manage the fixed-size ESINOS root directory."""

    def __init__(self) -> None:
        self._entries: list[DirectoryEntry | None] = [
            None for _ in range(INODE_COUNT)
        ]

    # ==============================================
    # PROPERTIES
    # ==============================================

    @property
    def capacity(self) -> int:
        return INODE_COUNT

    @property
    def entries(self) -> tuple[DirectoryEntry, ...]:
        """Return active entries in inode-number order."""

        return tuple(
            entry
            for entry in self._entries
            if entry is not None
        )

    @property
    def filenames(self) -> tuple[str, ...]:
        return tuple(entry.name for entry in self.entries)

    @property
    def file_count(self) -> int:
        return len(self.entries)

    @property
    def free_count(self) -> int:
        return self.capacity - self.file_count

    @property
    def is_full(self) -> bool:
        return self.free_count == 0

    # ==============================================
    # FILE LOOKUP
    # ==============================================

    def contains(self, name: str) -> bool:
        validate_filename(name)

        return any(
            entry.name == name
            for entry in self.entries
        )

    def lookup(self, name: str) -> int:
        """Return the inode associated with a filename."""

        validate_filename(name)

        for entry in self.entries:
            if entry.name == name:
                return entry.inode_number

        raise FileNotFoundError(name)

    def get_entry(
        self,
        inode_number: int,
    ) -> DirectoryEntry | None:

        validate_inode_number(inode_number)

        return self._entries[inode_number]

    # ==============================================
    # ADD DIRECTORY ENTRY
    # ==============================================

    def add(
        self,
        name: str,
        inode_number: int,
    ) -> DirectoryEntry:
        """Associate a unique filename with an inode."""

        candidate = DirectoryEntry(name, inode_number)

        if self.contains(name):
            raise FileExistsError(name)

        if self.is_full:
            raise ValueError(
                "Root directory is full."
            )

        if self._entries[inode_number] is not None:
            raise ValueError(
                f"Inode {inode_number} already has a filename."
            )

        self._entries[inode_number] = candidate

        return candidate

    # ==============================================
    # REMOVE DIRECTORY ENTRY
    # ==============================================

    def remove(self, name: str) -> DirectoryEntry:
        """Remove a filename and return its entry."""

        inode_number = self.lookup(name)

        entry = self._entries[inode_number]

        assert entry is not None

        self._entries[inode_number] = None

        return entry

    # ==============================================
    # SERIALIZATION
    # ==============================================

    def to_bytes(self) -> bytes:
        """Serialize the complete root directory."""

        return b"".join(
            entry.to_bytes()
            if entry is not None
            else bytes(DIRECTORY_ENTRY_SIZE)
            for entry in self._entries
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "RootDirectory":
        """Restore and validate the root directory."""

        if not isinstance(data, bytes):
            raise TypeError(
                "Directory data must be bytes."
            )

        if len(data) != DIRECTORY_SIZE:
            raise ValueError(
                f"Directory must contain exactly "
                f"{DIRECTORY_SIZE} bytes."
            )

        directory = cls()

        for index in range(INODE_COUNT):
            start = index * DIRECTORY_ENTRY_SIZE
            end = start + DIRECTORY_ENTRY_SIZE

            entry = DirectoryEntry.from_bytes(
                data[start:end]
            )

            if entry is None:
                continue

            if entry.inode_number != index:
                raise ValueError(
                    "Directory entry does not match its inode slot."
                )

            if directory.contains(entry.name):
                raise ValueError(
                    "Duplicate filename in directory."
                )

            directory.add(
                entry.name,
                entry.inode_number,
            )

        return directory

    # ==============================================
    # DISK INTEGRATION
    # ==============================================

    def write_to(self, disk: VirtualDisk) -> None:
        """Persist the root directory on disk."""

        Superblock.read_from(disk)

        disk.write(
            DIRECTORY_OFFSET,
            self.to_bytes(),
        )

    @classmethod
    def read_from(
        cls,
        disk: VirtualDisk,
    ) -> "RootDirectory":
        """Read and validate the root directory."""

        Superblock.read_from(disk)

        data = disk.read(
            DIRECTORY_OFFSET,
            DIRECTORY_SIZE,
        )

        return cls.from_bytes(data)
