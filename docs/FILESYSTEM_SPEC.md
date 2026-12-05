
# ESINOS — File System Specification

## 1. Objective

Implement a persistent inode-based file system
simulator in Python, running entirely in user space.

## 2. Technical Configuration

- File system magic: ESINOSFS
- Format version: 1
- Binary encoding: little-endian
- Data block size: 64 bytes
- Data block count: 128
- Data capacity: 8192 bytes
- Inode count: 16
- Inode record size: 64 bytes
- Direct block pointers: 8
- Maximum file size: 512 bytes
- Maximum file count: 16
- Maximum filename length: 48 UTF-8 bytes
- Directory entry size: 64 bytes
- Default disk image: esinos.disk

## 3. Binary Disk Layout

| Region | Offset | Size |
|---|---:|---:|
| Superblock | 0 | 64 |
| Block Bitmap | 64 | 16 |
| Inode Table | 80 | 1024 |
| Root Directory | 1104 | 1024 |
| Data Area | 2128 | 8192 |

Total disk image size: 10320 bytes.

## 4. Allocation Strategy

Indexed allocation using direct inode pointers.

Free data blocks are selected in ascending order.

The allocation bitmap uses:
- 0 for free blocks
- 1 for allocated blocks

## 5. Supported Operations

- Create file
- Read file
- Replace file content
- Delete file
- List files
- Display inode table
- Display allocation bitmap
- Display disk map
- Display storage statistics
- Check file system consistency
- Format virtual disk with explicit confirmation
- Reopen an existing disk image

## 6. Consistency Requirements

- Unique file names
- Valid inode references
- Unique block ownership
- Bitmap and inode consistency
- Correct file sizes
- Valid block boundaries
- Persistent file contents
- No orphan allocated blocks
- Safe handling of failed operations
- Invalid disk images must not be overwritten

## 7. Limitations

- Flat root directory
- Regular files only
- Direct block pointers only
- No hard links or symbolic links
- No permissions or ownership model
- No journaling
- No concurrent access support
- Educational simulation, not a real kernel file system

## 8. Validation Strategy

- Unit tests
- Integration tests
- Binary serialization tests
- Persistence tests
- Error handling tests
- Randomized consistency audits
- CLI end-to-end tests

## 9. Regression Baseline

Existing ESINOS baseline:
662 passing tests.

All existing functionality must remain operational.

## 10. Development Status

FS.1 — Theory and Architecture: Completed.

Next:
FS.2 — Virtual Disk Manager.
