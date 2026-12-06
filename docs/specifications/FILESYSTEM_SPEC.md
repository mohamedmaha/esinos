
# ESINOS — File System Specification

> Educational Operating System Simulator  
> Technical specification of the persistent inode-based file system.

---

## 1. Objective

The ESINOS file system is an educational inode-based
file system simulator implemented in Python.

It operates entirely in user space and reproduces
fundamental operating system storage concepts through
a persistent binary virtual disk.

### Educational Objectives

- Understand file system organization.
- Understand inode-based indexed allocation.
- Understand block allocation and deallocation.
- Understand file system metadata.
- Understand persistent storage.
- Understand storage fragmentation.
- Understand file system consistency and integrity.

The simulator is not intended to replace a real
operating system file system.

---

## 2. Technical Configuration

| Parameter | Value |
|---|---|
| File system magic | ESINOSFS |
| Format version | 1 |
| Binary encoding | Little-endian |
| Data block size | 64 bytes |
| Data block count | 128 |
| Total data capacity | 8,192 bytes |
| Inode count | 16 |
| Inode record size | 64 bytes |
| Direct pointers per inode | 8 |
| Maximum file size | 512 bytes |
| Maximum file count | 16 |
| Maximum filename length | 48 UTF-8 bytes |
| Directory entry size | 64 bytes |
| Total disk image size | 10,320 bytes |
| Default disk image | `esinos.disk` |

### Capacity Calculations

```text
Data capacity
= Data block count × Data block size
= 128 × 64
= 8,192 bytes

Maximum file size
= Direct block pointers × Data block size
= 8 × 64
= 512 bytes

Inode table size
= Inode count × Inode record size
= 16 × 64
= 1,024 bytes
```

The total disk image includes both metadata and
file data storage.

---

## 3. System Architecture

The file system is divided into four logical layers.

```text
File System
│
├── Analysis
│   ├── Consistency checking
│   └── Storage statistics
│
├── Core
│   └── File system operations
│
├── Metadata
│   ├── Root directory
│   ├── Inodes
│   └── Inode table
│
└── Storage
    ├── Virtual disk
    ├── Superblock
    ├── Block bitmap
    └── Persistence
```

The interactive user interface remains separate
from the file system implementation.

---

## 4. Binary Disk Layout

The virtual disk uses a fixed-size binary layout.

All offsets and sizes are expressed in bytes.

| Region | Offset | Size | End offset (exclusive) |
|---|---:|---:|---:|
| Superblock | 0 | 64 | 64 |
| Block Bitmap | 64 | 16 | 80 |
| Inode Table | 80 | 1,024 | 1,104 |
| Root Directory | 1,104 | 1,024 | 2,128 |
| Data Area | 2,128 | 8,192 | 10,320 |

### Physical Organization

```text
Offset 0
┌──────────────────────────────────┐
│ Superblock            64 bytes  │
├──────────────────────────────────┤ 64
│ Block Bitmap          16 bytes  │
├──────────────────────────────────┤ 80
│ Inode Table        1,024 bytes  │
├──────────────────────────────────┤ 1,104
│ Root Directory     1,024 bytes  │
├──────────────────────────────────┤ 2,128
│                                  │
│ Data Area          8,192 bytes  │
│                                  │
│ 128 data blocks × 64 bytes      │
│                                  │
└──────────────────────────────────┘ 10,320
```

### Total Disk Size

```text
64 + 16 + 1,024 + 1,024 + 8,192
= 10,320 bytes
```

---

## 5. File System Components

### 5.1 Superblock

The superblock defines the file system identity,
format version, and storage configuration.

Its information is used to validate and interpret
the virtual disk layout.

### 5.2 Block Bitmap

The block bitmap tracks the allocation state
of each data block.

| Bit value | Meaning |
|---|---|
| 0 | Free block |
| 1 | Allocated block |

The 128 data blocks require a bitmap of 128 bits,
equivalent to 16 bytes.

### 5.3 Inode

An inode stores the metadata required to locate
and access a regular file.

Each inode supports up to eight direct data
block pointers.

File names are maintained separately in the
root directory.

### 5.4 Inode Table

The inode table contains 16 fixed-size inode records.

It manages available and allocated inodes and
provides access to file metadata.

### 5.5 Root Directory

The root directory associates file names with
their corresponding inode references.

The directory uses a flat organization without
nested directories.

### 5.6 Data Area

The data area stores actual file contents.

It contains 128 fixed-size data blocks, providing
a total data capacity of 8,192 bytes.

---

## 6. Allocation Strategy

### Indexed Allocation

The file system uses indexed allocation based
on direct inode pointers.

```text
File name
    │
    ▼
Directory entry
    │
    ▼
Inode
    │
    ├── Direct pointer 0 ──► Data block
    ├── Direct pointer 1 ──► Data block
    ├── Direct pointer 2 ──► Data block
    │
    └── Direct pointer 7 ──► Data block
```

Data blocks belonging to the same file do not
need to be physically contiguous.

### Allocation Rules

- Free data blocks are selected in ascending order.
- Each allocated data block belongs to one file.
- Allocated blocks are marked in the bitmap.
- Released blocks become available for future allocation.
- File data is accessed through its inode pointers.
- A file cannot exceed eight allocated data blocks.

### Internal Fragmentation

A file may not occupy the entire capacity of its
last allocated data block.

```text
Internal fragmentation
= Allocated storage capacity - Actual file size
```

For example, a 100-byte file requires two 64-byte
blocks.

```text
Allocated capacity: 128 bytes
Actual file size:   100 bytes
Fragmentation:       28 bytes
```

---

## 7. Supported Operations

### File Operations

- Create a file.
- Read file contents.
- Replace file contents.
- Delete a file.
- List existing files.

### Storage Inspection

- Display the inode table.
- Display the block allocation bitmap.
- Display the virtual disk map.
- Display file system statistics.
- Inspect allocated and available storage.

### Disk Management

- Create a new virtual disk.
- Reopen an existing disk image.
- Format the virtual disk after explicit confirmation.
- Check file system consistency.

---

## 8. Persistence and Data Integrity

File contents and metadata are stored in the
binary disk image.

The persistence layer supports the publication
and replacement of disk images.

### Persistence Requirements

- File contents remain available across application sessions.
- Metadata remains consistent with stored file contents.
- Failed operations must not leave inconsistent disk images.
- Invalid disk images must not be automatically overwritten.
- Destructive formatting requires explicit confirmation.

Atomic disk image replacement reduces the risk
of exposing partially updated disk images.

Guaranteed power-loss durability is outside
the scope of the simulator.

---

## 9. Consistency Requirements

The file system must maintain the following
structural invariants.

### Directory Integrity

- File names must be unique.
- Directory entries must reference valid allocated inodes.
- Directory and inode references must remain consistent.

### Inode Integrity

- Allocated inodes must contain valid metadata.
- File sizes must remain within supported limits.
- Block pointers must reference valid data blocks.

### Allocation Integrity

- Data blocks must have unique ownership.
- Bitmap allocation states must match inode references.
- Allocated blocks must not become orphaned.
- Referenced blocks must not be marked as free.

### Data Integrity

- Stored file contents must match file metadata.
- File data must remain within allocated block boundaries.
- Failed operations must preserve a consistent disk state.

### Consistency Checker

The consistency checker performs read-only
inspection of the disk image.

It detects structural inconsistencies and reports
identified problems without automatically repairing
or modifying the disk.

---

## 10. User Interface

The file system laboratory is accessible through
the unified ESINOS main menu.

```text
[13] Inode-Based File System
```

The interface provides interactive file operations,
storage inspection, integrity checking, and
disk management.

Both visual terminal reports and plain-text
presentation are supported.

---

## 11. Source Code Organization

```text
code/esinos/filesystem/
├── __init__.py
├── analysis/
│   ├── consistency.py
│   └── statistics.py
├── core/
│   └── filesystem.py
├── metadata/
│   ├── directory.py
│   ├── inode.py
│   └── inode_table.py
└── storage/
    ├── bitmap.py
    ├── disk.py
    ├── persistence.py
    └── superblock.py
```

Package initialization files within subdirectories
are omitted from this diagram for readability.

### Presentation Layer

```text
code/esinos/ui/filesystem/
├── __init__.py
├── filesystem_menu.py
└── filesystem_report.py
```

This separation keeps storage and file system
logic independent from terminal presentation.

---

## 12. Known Limitations

The following restrictions are intentional and
reflect the educational scope of the simulator.

- Fixed disk geometry.
- Maximum data capacity of 8,192 bytes.
- Maximum file size of 512 bytes.
- Maximum of 16 files.
- Flat root directory.
- Regular files only.
- Direct block pointers only.
- No hard links or symbolic links.
- No permissions or ownership model.
- No journaling.
- No concurrent access support.
- No automatic corruption repair.
- No guaranteed power-loss durability.
- No real kernel-level file system integration.

---

## 13. Validation Strategy

The file system is validated through multiple
complementary testing approaches.

| Test category | Objective |
|---|---|
| Unit testing | Validate individual components |
| Serialization testing | Verify binary storage formats |
| Integration testing | Validate component interactions |
| Persistence testing | Verify data across sessions |
| Boundary testing | Verify storage and file size limits |
| Error handling | Verify invalid operation recovery |
| Corruption testing | Detect invalid disk structures |
| Randomized auditing | Verify allocation consistency |
| Fault injection | Verify persistence failure handling |
| CLI testing | Validate interactive file operations |
| Regression testing | Preserve existing functionality |

### Historical Validation Results

| Metric | Recorded result |
|---|---:|
| File system tests | 216 |
| Randomized operations | 2,000 |
| Exhaustive file-size cases | 513 |
| Targeted corruption scenarios | 8 |
| Historical project regression | 878 passed |
| Historical regression failures | 0 |

These figures represent previously recorded
development milestones.

They do not establish the validation status
of the latest source code revision.

---

## 14. Development Status

| Component | Implementation status |
|---|---|
| File system architecture | Implemented |
| Virtual disk manager | Implemented |
| Superblock | Implemented |
| Block bitmap | Implemented |
| Inode management | Implemented |
| Root directory | Implemented |
| File operations | Implemented |
| Persistent storage | Implemented |
| Storage statistics | Implemented |
| Consistency checker | Implemented |
| Interactive laboratory | Implemented |
| Visual storage reports | Implemented |
| Final regression validation | Pending |

The file system has been implemented and
historically validated.

Final regression testing remains necessary
following the source code refinement and
architecture consolidation.

---

## 15. Related Documentation

- [System Specification](SPEC.md)
- [Development Log](../development/DEVLOG.md)
- [Test Plan](../testing/TEST_PLAN.md)
- [Project README](../../README.md)

---

*ESINOS — Educational Operating System Simulator*
