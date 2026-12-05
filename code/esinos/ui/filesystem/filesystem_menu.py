
"""Interactive inode-based file system laboratory for ESINOS.

This module connects the file system engine to the terminal
interface and provides access to:

    - File creation, reading, writing, and deletion.
    - Inode table and block bitmap inspection.
    - Disk allocation maps and storage statistics.
    - File system consistency diagnostics.
    - Explicitly confirmed virtual disk formatting.

Both Rich-based visual rendering and plain-text interaction
are supported.

File system operations and persistence remain delegated to
the underlying file system engine.
"""

from collections.abc import Callable
from pathlib import Path

from esinos.filesystem.analysis.consistency import check_filesystem
from esinos.filesystem.core.filesystem import FileSystem
from esinos.filesystem.metadata.inode import Inode
from esinos.filesystem.storage.persistence import replace_image
from esinos.filesystem.storage.superblock import (
    DISK_SIZE,
    SUPERBLOCK_SIZE,
    Superblock,
)
from esinos.ui.common.feedback import emit_feedback as _esinos_feedback
from esinos.ui.common.prompts import read_prompt as _esinos_prompt
from esinos.ui.filesystem.filesystem_report import (
    render_block_bitmap,
    render_consistency_report,
    render_disk_map,
    render_file_listing,
    render_filesystem_statistics,
    render_inode_table,
)


# ============================================================
# MENU CONFIGURATION
# ============================================================


DEFAULT_DISK_PATH = Path("esinos.disk")
MENU_WIDTH = 64

InputCallback = Callable[[str], str]
OutputCallback = Callable[[str], object]
VisualCallback = Callable[..., None]


# ============================================================
# PLAIN-TEXT MENU
# ============================================================


def _show_menu(
    path: Path,
    output_fn: OutputCallback,
) -> None:
    """Display the plain-text file system laboratory menu."""
    output_fn("\n" + "=" * MENU_WIDTH)
    output_fn("ESINOS | INODE-BASED FILE SYSTEM LABORATORY")
    output_fn("=" * MENU_WIDTH)
    output_fn(f"Disk: {path}")

    output_fn("\nFILE OPERATIONS")
    output_fn("[1] Create File")
    output_fn("[2] Read File")
    output_fn("[3] Write File")
    output_fn("[4] Delete File")
    output_fn("[5] List Files")

    output_fn("\nDISK INSPECTION")
    output_fn("[6] Show Inode Table")
    output_fn("[7] Show Block Bitmap")
    output_fn("[8] Show Disk Map")
    output_fn("[9] Disk Statistics")
    output_fn("[10] Check File System Consistency")

    output_fn("\nDISK ADMINISTRATION")
    output_fn("[11] Format Virtual Disk")
    output_fn("[0] Back to Main Menu")
    output_fn("=" * MENU_WIDTH)


# ============================================================
# DISK INITIALIZATION
# ============================================================


def _initialize_disk(
    path: Path,
    output_fn: OutputCallback,
) -> None:
    """Open an existing virtual disk or create a missing image.

    Invalid existing images are not automatically overwritten.
    Initialization errors are reported without preventing
    access to the independent consistency diagnostic.
    """
    try:
        try:
            FileSystem.open(path)

        except FileNotFoundError:
            FileSystem.create(path)
            output_fn("New virtual disk created.")

        else:
            output_fn("Existing virtual disk opened.")

    except (OSError, ValueError) as error:
        output_fn(f"Disk initialization error: {error}")
        output_fn("Use option 10 to diagnose the disk.")


# ============================================================
# INODE METADATA PRESENTATION
# ============================================================


def _show_inode(
    inode: Inode,
    output_fn: OutputCallback,
) -> None:
    """Display inode metadata after a successful file operation."""
    output_fn(f"Inode: {inode.inode_number}")
    output_fn(f"File Size: {inode.size} B")
    output_fn(f"Blocks: {inode.blocks}")
    output_fn(f"Allocated Space: {inode.allocated_space} B")


# ============================================================
# FILE CREATION
# ============================================================


def _create_file(
    fs: FileSystem,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    *,
    visual: VisualCallback | None = None,
) -> None:
    """Create a file containing UTF-8 encoded user input."""
    name = _esinos_prompt(
        input_fn, output_fn, "filesystem", "Filename: "
    )

    content = _esinos_prompt(
        input_fn, output_fn, "filesystem", "File content: "
    ).encode("utf-8")

    # Delegate allocation and persistence to the file system engine.
    inode = fs.create_file(name, content)

    if visual is not None:
        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(build_file_operation_result, "create", name, inode)
        return

    _esinos_feedback(
        input_fn, output_fn, "success", "File created successfully."
    )

    _show_inode(inode, output_fn)


# ============================================================
# FILE READING
# ============================================================


def _read_file(
    fs: FileSystem,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    *,
    visual: VisualCallback | None = None,
) -> None:
    """Read and display the exact contents of an existing file.

    UTF-8 content is displayed as a literal representation.
    Content that cannot be decoded as UTF-8 is displayed
    in hexadecimal form.
    """
    name = _esinos_prompt(
        input_fn, output_fn, "filesystem", "Filename: "
    )

    content = fs.read_file(name)

    if visual is not None:
        from esinos.ui.filesystem.filesystem_report import (
            build_file_content_viewer,
        )

        visual(build_file_content_viewer, name, content)
        return

    output_fn(f"File Size: {len(content)} B")

    if not content:
        _esinos_feedback(
            input_fn, output_fn, "info", "File is empty."
        )
        return

    try:
        text = content.decode("utf-8")

    except UnicodeDecodeError:
        # Preserve arbitrary binary content through hexadecimal output.
        output_fn("Binary content (hexadecimal):")
        output_fn(content.hex(" "))

    else:
        # Escape control characters instead of printing them directly.
        output_fn("File content (UTF-8):")
        output_fn(repr(text))


# ============================================================
# FILE WRITING
# ============================================================


def _write_file(
    fs: FileSystem,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    *,
    visual: VisualCallback | None = None,
) -> None:
    """Replace the contents of an existing file."""
    name = _esinos_prompt(
        input_fn, output_fn, "filesystem", "Filename: "
    )

    content = _esinos_prompt(
        input_fn, output_fn, "filesystem", "New file content: "
    ).encode("utf-8")

    # The engine handles block allocation and metadata updates.
    inode = fs.write_file(name, content)

    if visual is not None:
        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(build_file_operation_result, "write", name, inode)
        return

    _esinos_feedback(
        input_fn, output_fn, "success", "File updated successfully."
    )

    _show_inode(inode, output_fn)


# ============================================================
# FILE DELETION
# ============================================================


def _delete_file(
    fs: FileSystem,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    *,
    visual: VisualCallback | None = None,
) -> None:
    """Delete an existing file after explicit user confirmation.

    Successful deletion releases the file's inode and allocated
    data blocks through the file system engine.
    """
    name = _esinos_prompt(
        input_fn, output_fn, "filesystem", "Filename: "
    )

    # Reject nonexistent files before requesting confirmation.
    fs.get_inode(name)

    if visual is not None:
        from esinos.ui.filesystem.filesystem_report import (
            build_operation_notice,
        )

        visual(
            build_operation_notice,
            "DELETE FILE",
            f"Delete {name!r} and release its inode and blocks.",
            "warning",
        )

    confirmation = _esinos_prompt(
        input_fn,
        output_fn,
        "filesystem",
        f"Delete {name!r}? [y/N]: ",
    ).strip().lower()

    # Any response other than an explicit yes cancels deletion.
    if confirmation != "y":
        if visual is None:
            _esinos_feedback(
                input_fn, output_fn, "warning", "Deletion cancelled."
            )
        else:
            visual(
                build_operation_notice,
                "OPERATION CANCELLED",
                "Deletion cancelled.",
                "warning",
            )

        return

    # Modify the disk only after confirmation.
    inode = fs.delete_file(name)

    if visual is not None:
        from esinos.ui.filesystem.filesystem_report import (
            build_file_operation_result,
        )

        visual(build_file_operation_result, "delete", name, inode)
        return

    _esinos_feedback(
        input_fn, output_fn, "success", "File deleted successfully."
    )

    output_fn(f"Released Inode: {inode.inode_number}")
    output_fn(f"Released Blocks: {inode.blocks}")
    output_fn(f"Recovered Space: {inode.allocated_space} B")


# ============================================================
# VIRTUAL DISK FORMATTING
# ============================================================


def _format_disk(
    fs: FileSystem,
    input_fn: InputCallback,
    output_fn: OutputCallback,
    *,
    visual: VisualCallback | None = None,
) -> None:
    """Reset an existing virtual disk after explicit confirmation.

    Formatting creates an empty ESINOS image containing a valid
    superblock followed by zero-initialized metadata and data areas.

    The current disk is checked before confirmation and again
    before atomic image replacement.
    """
    # Verify the current file system before requesting confirmation.
    fs.get_statistics()

    if visual is None:
        output_fn(
            "WARNING: All files on this virtual disk will be deleted."
        )
    else:
        from esinos.ui.filesystem.filesystem_report import (
            build_operation_notice,
        )

        visual(
            build_operation_notice,
            "FORMAT VIRTUAL DISK",
            f"WARNING: All files on {str(fs.path)!r} will be deleted.",
            "error",
        )

    confirmation = _esinos_prompt(
        input_fn,
        output_fn,
        "filesystem",
        "Type FORMAT to confirm: ",
    )

    # Require the exact confirmation token without normalization.
    if confirmation != "FORMAT":
        if visual is None:
            _esinos_feedback(
                input_fn, output_fn, "warning", "Formatting cancelled."
            )
        else:
            visual(
                build_operation_notice,
                "OPERATION CANCELLED",
                "Formatting cancelled.",
                "warning",
            )

        return

    # Construct the canonical binary representation of an empty disk.
    image = (
        Superblock().to_bytes()
        + bytes(DISK_SIZE - SUPERBLOCK_SIZE)
    )

    # Revalidate the current disk before replacing its contents.
    fs.get_statistics()

    # Publish the complete image through the atomic persistence layer.
    replace_image(fs.path, image)

    if visual is None:
        _esinos_feedback(
            input_fn,
            output_fn,
            "success",
            "Virtual disk formatted successfully.",
        )
    else:
        visual(
            build_operation_notice,
            "FORMAT COMPLETE",
            "Virtual disk formatted successfully.",
            "success",
        )


# ============================================================
# INTERACTIVE FILE SYSTEM LABORATORY
# ============================================================


def run_filesystem_menu(
    *,
    disk_path: str | Path = DEFAULT_DISK_PATH,
    input_fn: InputCallback = input,
    output_fn: OutputCallback = print,
) -> None:
    """Run the interactive ESINOS file system laboratory.

    Args:
        disk_path: Path to the persistent virtual disk image.
        input_fn: Input callback used by the menu.
        output_fn: Plain-text output callback.

    The menu automatically selects Rich-based or plain-text
    rendering according to terminal capabilities.

    Each operation reopens the current disk image. Diagnostics
    remain accessible even when normal file system opening fails.

    EOF and keyboard interruptions return control to the main menu.
    """
    # Preserve lazy imports for the visual presentation layer.
    from esinos.ui.common.console import get_interactive_console
    from esinos.ui.filesystem.filesystem_report import (
        build_filesystem_home,
        build_operation_notice,
        build_visual_block_bitmap,
        build_visual_consistency_report,
        build_visual_disk_map,
        build_visual_file_listing,
        build_visual_filesystem_statistics,
        build_visual_inode_table,
    )

    console = get_interactive_console(input_fn, output_fn)

    # --------------------------------------------------------
    # Visual rendering helpers
    # --------------------------------------------------------

    def width() -> int:
        """Return the current width capped at 112 columns."""
        return min(console.width, 112)

    def display(renderable) -> None:
        """Display a Rich component with surrounding spacing."""
        console.print()
        console.print(renderable, width=width())
        console.print()

    def visual(builder, *args) -> None:
        """Build and display a width-aware visual component."""
        display(builder(*args, width=width()))

    def show_home(path: Path) -> None:
        """Display the current disk state or its inspection error."""
        # Home screen inspection must not prevent diagnostics.
        try:
            fs = FileSystem.open(path)

            dashboard = build_filesystem_home(
                path,
                fs=fs,
                width=width(),
            )

        except (OSError, ValueError, TypeError) as error:
            dashboard = build_filesystem_home(
                path,
                error=error,
                width=width(),
            )

        display(dashboard)

    # Resolve the disk location once for the entire menu session.
    path = Path(disk_path).absolute()

    # --------------------------------------------------------
    # Operation dispatch tables
    # --------------------------------------------------------

    operations = {
        "1": _create_file,
        "2": _read_file,
        "3": _write_file,
        "4": _delete_file,
        "11": _format_disk,
    }

    reports = {
        "5": render_file_listing,
        "6": render_inode_table,
        "7": render_block_bitmap,
        "8": render_disk_map,
        "9": render_filesystem_statistics,
    }

    visual_reports = {
        "5": build_visual_file_listing,
        "6": build_visual_inode_table,
        "7": build_visual_block_bitmap,
        "8": build_visual_disk_map,
        "9": build_visual_filesystem_statistics,
    }

    # --------------------------------------------------------
    # Menu initialization and interaction loop
    # --------------------------------------------------------

    try:
        _initialize_disk(path, output_fn)

        while True:
            if console is None:
                _show_menu(path, output_fn)
            else:
                show_home(path)

            choice = _esinos_prompt(
                input_fn,
                output_fn,
                "filesystem",
                "Select an option: ",
            ).strip()

            if choice == "0":
                _esinos_feedback(
                    input_fn,
                    output_fn,
                    "info",
                    "Returning to main menu.",
                )
                return

            try:
                # --------------------------------------------
                # Independent consistency diagnostics
                # --------------------------------------------

                if choice == "10":
                    # Do not require FileSystem.open(): corrupted
                    # images must remain available for diagnosis.
                    report = check_filesystem(path)

                    if console is None:
                        output_fn(render_consistency_report(report))
                    else:
                        display(
                            build_visual_consistency_report(
                                report,
                                width=width(),
                            )
                        )

                # --------------------------------------------
                # File operations and disk administration
                # --------------------------------------------

                elif choice in operations:
                    fs = FileSystem.open(path)

                    operations[choice](
                        fs,
                        input_fn,
                        output_fn,
                        visual=visual if console is not None else None,
                    )

                # --------------------------------------------
                # File system inspection reports
                # --------------------------------------------

                elif choice in reports:
                    fs = FileSystem.open(path)

                    if console is not None and choice in visual_reports:
                        display(
                            visual_reports[choice](
                                fs,
                                width=width(),
                            )
                        )
                    else:
                        output_fn(reports[choice](fs))

                else:
                    _esinos_feedback(
                        input_fn,
                        output_fn,
                        "warning",
                        "Invalid option. Please try again.",
                    )

            # Recoverable operation failures keep the menu available.
            except (OSError, ValueError, TypeError) as error:
                if console is None:
                    _esinos_feedback(
                        input_fn,
                        output_fn,
                        "error",
                        f"Error: {error}",
                    )
                else:
                    visual(
                        build_operation_notice,
                        "OPERATION FAILED",
                        str(error),
                        "error",
                    )

    except (EOFError, KeyboardInterrupt):
        # Return safely to the main application on interruption.
        _esinos_feedback(
            input_fn,
            output_fn,
            "info",
            "\nReturning to main menu.",
        )
